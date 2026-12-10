# -*- coding: utf-8 -*-
"""Müzik ritim analizi (yalnızca numpy): BPM, vuruş ızgarası, ölçü başları, güçlü vuruşlar, enerji.

Yöntem (video-shotcraft'ın music-beat-sync yaklaşımından uyarlandı):
  1) spektral akı ile vuruş (onset) zarfı, ayrıca bas bandı (kick) zarfı
  2) otokorelasyonla tempo adayları (0.5x / 1x / 2x) → her biri için ızgara puanı
  3) en iyi ızgarayı gerçek vuruş tepelerine en küçük kareler ile oturt (tempo skaler değerine güvenme)
  4) ölçü başı: 4'lük döngüde bas enerjisi en yüksek faz
Tüm zamanlar saniye (float); kareye çevirme en son, render'da yapılır.
"""
import subprocess

import numpy as np

from .temel import ffmpeg

SR = 22050
HOP = 256


def ses_yukle(yol, sr=SR, bas=0.0, sure=None):
    args = [ffmpeg(), "-v", "error"]
    if bas:
        args += ["-ss", str(bas)]
    args += ["-i", yol]
    if sure:
        args += ["-t", str(sure)]
    args += ["-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    p = subprocess.run(args, capture_output=True)
    return np.frombuffer(p.stdout, np.float32).astype(np.float64)


def _stft_mag(y, n_fft=2048, hop=HOP):
    pad = n_fft // 2
    y = np.pad(y, (pad, pad))
    n = 1 + (len(y) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n)[:, None]
    win = np.hanning(n_fft)
    return np.abs(np.fft.rfft(y[idx] * win, axis=1))  # (kare, bin)


def zarflar(y, sr=SR):
    S = _stft_mag(y)
    L = np.log1p(100 * S)
    flux = np.maximum(0, np.diff(L, axis=0, prepend=L[:1]))
    frek = np.fft.rfftfreq(2048, 1 / sr)
    tum = flux.sum(axis=1)
    bas = flux[:, (frek >= 30) & (frek <= 160)].sum(axis=1)
    orta = flux[:, (frek >= 150) & (frek <= 3000)].sum(axis=1)
    tiz = flux[:, (frek >= 6000) & (frek <= 11000)].sum(axis=1)
    rms = np.sqrt((S ** 2).mean(axis=1))

    def norm(x):
        x = x - np.convolve(x, np.ones(16) / 16, mode="same")  # yerel ortalamayı çıkar
        x = np.maximum(x, 0)
        return x / (x.max() + 1e-9)

    return {"tum": norm(tum), "bas": norm(bas), "orta": norm(orta), "tiz": norm(tiz), "rms": rms,
            "dt": HOP / sr}


def _tempo_adaylari(env, dt, bpm_min=60, bpm_max=200):
    e = env - env.mean()
    ac = np.correlate(e, e, mode="full")[len(e) - 1:]
    ac /= ac[0] + 1e-9
    lag_min, lag_max = int(60 / bpm_max / dt), int(60 / bpm_min / dt) + 1
    lags = np.arange(lag_min, min(lag_max, len(ac) - 1))
    bpms = 60 / (lags * dt)
    agirlik = np.exp(-0.5 * (np.log2(bpms / 115) / 0.9) ** 2)  # ~115 BPM çevresini hafif tercih et
    skor = ac[lags] * agirlik
    sirali = lags[np.argsort(skor)[::-1]]
    adaylar = []
    for lag in sirali[:6]:
        # parabolik inceltme
        a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
        d = 0.5 * (a - c) / (a - 2 * b + c + 1e-12)
        adaylar.append(60 / ((lag + d) * dt))
    return adaylar


def _izgara_puani(env, dt, T, t0):
    n = int((len(env) * dt - t0) / T)
    if n < 4:
        return 0.0, 0.0
    idx = np.round((t0 + np.arange(n) * T) / dt).astype(int)
    idx = idx[idx < len(env)]
    isabet = env[idx]
    return float(isabet.mean()), float((isabet > 0.15).mean())


def _faz_bul(env, dt, T):
    adim = dt
    en_iyi, en_t0 = -1, 0.0
    for t0 in np.arange(0, T, adim):
        p, _ = _izgara_puani(env, dt, T, t0)
        if p > en_iyi:
            en_iyi, en_t0 = p, t0
    return en_t0, en_iyi


def _incelt(env, dt, T, t0, pencere=0.05):
    """Her ızgara vuruşunu ±pencere içindeki yerel tepeye eşle, doğruya oturt."""
    n = int((len(env) * dt - t0) / T)
    ii, tt = [], []
    w = int(pencere / dt)
    for i in range(n):
        c = int(round((t0 + i * T) / dt))
        a, b = max(0, c - w), min(len(env), c + w + 1)
        if b <= a:
            continue
        k = a + int(np.argmax(env[a:b]))
        if env[k] > 0.2:
            ii.append(i)
            tt.append(k * dt)
    if len(ii) < 6:
        return T, t0, None
    A = np.vstack([ii, np.ones(len(ii))]).T
    (T2, t02), *_ = np.linalg.lstsq(A, np.array(tt), rcond=None)
    art = np.array(tt) - (t02 + np.array(ii) * T2)
    return float(T2), float(t02), float(np.abs(art).mean() * 1000)


def analiz(yol, bas=0.0, sure=None):
    y = ses_yukle(yol, bas=bas, sure=sure)
    if len(y) < SR:
        raise RuntimeError("Müzik çok kısa ya da okunamadı: " + yol)
    z = zarflar(y)
    env = 0.6 * z["tum"] + 0.4 * z["bas"]
    dt = z["dt"]
    toplam = len(y) / SR

    adaylar = []
    for bpm in _tempo_adaylari(env, dt)[:3]:
        for k in (0.5, 1.0, 2.0):
            b = bpm * k
            if 60 <= b <= 200 and all(abs(b - a["bpm"]) > 1.5 for a in adaylar):
                T = 60 / b
                t0, _ = _faz_bul(env, dt, T)
                T, t0, hata = _incelt(env, dt, T, t0)
                p, kapsama = _izgara_puani(env, dt, T, t0)
                # bas vuruşlarının tam vuruşa düşme oranı (yarım/çift tempo ayrımı)
                pb, _ = _izgara_puani(z["bas"], dt, T, t0)
                adaylar.append({"bpm": round(60 / T, 2), "T": T, "t0": t0, "puan": p, "kapsama": kapsama,
                                "bas_puan": pb, "hata_ms": hata})
    if not adaylar:
        raise RuntimeError("Tempo bulunamadı")
    # puan: vuruş isabeti + bas isabeti; çok hızlı ızgaraları hafif cezalandır
    for a in adaylar:
        a["skor"] = a["puan"] + 0.5 * a["bas_puan"] - 0.0015 * max(0, a["bpm"] - 140)
    adaylar.sort(key=lambda a: a["skor"], reverse=True)
    sec = adaylar[0]
    T, t0 = sec["T"], sec["t0"]
    while t0 - T >= -0.02:
        t0 -= T
    t0 = max(t0, 0.0) if t0 > -0.02 else t0 + T
    n = int((toplam - t0) / T) + 1
    vuruslar = [round(t0 + i * T, 4) for i in range(n) if t0 + i * T < toplam]

    # ölçü başı (4/4): bas enerjisi en yüksek faz
    idx = np.clip(np.round(np.array(vuruslar) / dt).astype(int), 0, len(env) - 1)
    bas_v = z["bas"][idx] + 0.5 * z["tum"][idx]
    faz = int(np.argmax([bas_v[k::4].mean() if len(bas_v[k::4]) else 0 for k in range(4)]))
    olcu = [vuruslar[i] for i in range(faz, len(vuruslar), 4)]

    # vuruş başına enerji (RMS, 0..1)
    rms = z["rms"]
    en = []
    for i, t in enumerate(vuruslar):
        a = int(t / dt)
        b = int(min(toplam, t + T) / dt)
        en.append(float(rms[a:max(a + 1, b)].mean()))
    en = np.array(en)
    en = (en - en.min()) / (en.max() - en.min() + 1e-9)

    # güçlü vuruşlar: bas zarfının en yüksek tepeleri (tam vuruşa en yakın gerçek tepe)
    guclu = []
    w = int(0.06 / dt)
    for i, t in enumerate(vuruslar):
        c = int(round(t / dt))
        a, b = max(0, c - w), min(len(env), c + w + 1)
        if b <= a:
            continue
        k = a + int(np.argmax(env[a:b]))
        guclu.append({"t": round(k * dt, 4), "vurus": i, "s": round(float(z["bas"][k] * 0.6 + z["tum"][k] * 0.4), 3)})
    guclu.sort(key=lambda g: g["s"], reverse=True)

    # bölümler: enerjinin 8 vuruşluk kayan ortalamasına göre sakin/yoğun
    bolumler = []
    if len(en) >= 8:
        yum = np.convolve(en, np.ones(8) / 8, mode="same")
        esik = np.median(yum)
        durum, bas_i = None, 0
        for i, v in enumerate(yum):
            d = "yogun" if v >= esik else "sakin"
            if d != durum:
                if durum is not None:
                    bolumler.append({"tur": durum, "bas": vuruslar[bas_i], "son": vuruslar[i]})
                durum, bas_i = d, i
        bolumler.append({"tur": durum, "bas": vuruslar[bas_i], "son": round(toplam, 3)})

    # sessizlik sonu (müziğin gerçekten bittiği yer)
    esik = rms.max() * 0.02
    son_ses = float(np.nonzero(rms > esik)[0][-1] * dt) if (rms > esik).any() else toplam

    return {
        "dosya": yol, "sure": round(toplam, 3), "son_ses": round(son_ses, 3), "bpm": sec["bpm"],
        "T": round(T, 5), "t0": round(t0, 4), "hata_ms": sec["hata_ms"], "kapsama": round(sec["kapsama"], 3),
        "vuruslar": vuruslar, "olcu_baslari": olcu, "guclu": guclu[:24],
        "enerji": [round(float(x), 3) for x in en], "bolumler": bolumler,
        "adaylar": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in a.items()} for a in adaylar[:5]],
    }


def ozet(r):
    s = [f"BPM {r['bpm']}  ·  vuruş aralığı {r['T']*1000:.0f} ms  ·  ilk vuruş {r['t0']:.3f} sn  ·  "
         f"oturma hatası {r['hata_ms'] if r['hata_ms'] is not None else '?'} ms  ·  kapsama %{r['kapsama']*100:.0f}",
         f"süre {r['sure']} sn (ses {r['son_ses']} sn'de bitiyor)  ·  {len(r['vuruslar'])} vuruş, {len(r['olcu_baslari'])} ölçü",
         "en güçlü vuruşlar: " + ", ".join(f"{g['t']:.2f}s(#{g['vurus']})" for g in r["guclu"][:8]),
         "bölümler: " + "  ".join(f"{b['tur']} {b['bas']:.1f}-{b['son']:.1f}" for b in r["bolumler"])]
    return "\n".join(s)
