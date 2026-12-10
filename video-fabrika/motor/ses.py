# -*- coding: utf-8 -*-
"""Ses miksajı: müzik + seslendirme (+ otomatik kısma) + çekimlerin doğal sesi + SFX → mix.wav,
ardından iki geçişli loudnorm ile -14 LUFS / -1 dBTP mastering ve görüntüyle birleştirme.

Kurgu alanları:
  "muzik": {"dosya": "müzik.mp3", "giris": 0.0, "db": 0, "giris_fade": 0.0, "bitis_fade": 1.2}
  "seslendirme": {"dosya": "ses.wav", "bas": 0.0, "db": 0, "kisma_db": -12}
             ya da cümle cümle: {"parcalar": [{"dosya": "a.mp3", "bas": 0.4}, ...], "db": 0, "kisma_db": -12}
             parça kırpma (CapCut gibi): {"dosya", "bas", "giris": dosyadaki başlangıç, "sure": ekranda süre, "hiz": 1.05}
  klip içinde "ses": -8          → çekimin kendi sesi, bu dB'de (hızlı/yavaş klipte perde korunarak atempo ile; CapCut gibi)
  "sfx": [{"t": 3.0, "tur": "whoosh", "db": -10}, {"t": 5, "dosya": "kapı.wav", "db": -6}]
Kurallar (browser-use/video-use'tan): her ses parçasının iki ucuna 30 ms fade (çıt sesi olmasın);
efektin vuruş noktası görüntüdeki olay karesine oturur; müzik sonda kısılarak biter, kesilmez.
"""
import json
import math
import os
import re
import subprocess
import wave

import numpy as np

from . import sentez
from .temel import calistir, coz_yol, ffmpeg

SR = 48000


def db(x):
    return 10 ** (x / 20)


RNNOISE = os.path.expanduser("~/.videofabrika/modeller/rnnoise/sh.rnnn")


def _temizle_suzgeci():
    """Konuşma gürültü temizleme (RNNoise, ffmpeg arnndn) — model yoksa hafif FFT süzgeci."""
    if os.path.exists(RNNOISE):
        m = RNNOISE.replace("\\", "/").replace(":", "\\:")
        return [f"arnndn=m='{m}'", "highpass=f=70"]
    return ["afftdn=nf=-25", "highpass=f=70"]


def hiz_dogrula(hiz):
    if isinstance(hiz, bool) or not isinstance(hiz, (int, float)) or not math.isfinite(hiz) or hiz <= 0:
        raise ValueError("hiz pozitif ve sonlu bir sayı olmalı")
    return hiz


def seslendirme_parcalari(v):
    """Parçaya özgü kazanç ile seslendirme katmanının kazancını birleştir."""
    if not v:
        return
    ust_db = v.get("db", 0)
    if v.get("parcalar"):
        for parca in v["parcalar"]:
            yield parca, ust_db + parca.get("db", 0)
    elif v.get("dosya"):
        yield v, ust_db


def coz(yol, bas=0.0, sure=None, hiz=1.0, temizle=False):
    hiz = hiz_dogrula(hiz)
    args = [ffmpeg(), "-v", "error"]
    if bas > 0:
        args += ["-ss", f"{bas:.4f}"]
    args += ["-i", yol]
    if sure:
        args += ["-t", f"{sure:.4f}"]
    af = _temizle_suzgeci() if temizle else []
    if abs(hiz - 1) > 1e-3:
        h = hiz
        while h > 2.0:
            af.append("atempo=2.0")
            h /= 2
        while h < 0.5:
            af.append("atempo=0.5")
            h /= 0.5
        af.append(f"atempo={h:.5f}")
    if af:
        args += ["-af", ",".join(af)]
    args += ["-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    p = subprocess.run(args, capture_output=True)
    a = np.frombuffer(p.stdout, "<f4")
    a = a[:len(a) // 2 * 2].reshape(-1, 2).T.astype(np.float64)
    return np.nan_to_num(a)


def fade(X, fin, fout):
    n = X.shape[1]
    a, b = min(n, int(fin * SR)), min(n, int(fout * SR))
    if a > 0:
        X[:, :a] *= np.linspace(0, 1, a) ** 1.5
    if b > 0:
        X[:, n - b:] *= np.linspace(1, 0, b) ** 1.5
    return X


def koy(buf, sig, t, kazanc=1.0):
    i = int(round(t * SR))
    n = buf.shape[1]
    if i >= n or i + sig.shape[1] <= 0:
        return
    a = max(0, -i)
    b = min(sig.shape[1], n - i)
    buf[:, i + a:i + b] += sig[:, a:b] * kazanc


def wav_yaz(yol, X):
    pcm = (np.clip(X.T, -1, 1) * 32767).astype("<i2")
    with wave.open(yol, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def zarf(x, pencere=0.08):
    """Seslendirme kısma zarfı (0..1)."""
    m = np.abs(x).mean(axis=0)
    if not m.size:
        return m
    k = min(m.size, max(1, int(pencere * SR)))
    e = np.convolve(m, np.ones(k) / k, mode="same")
    esik = max(e.max() * 0.08, 1e-4)
    g = (e > esik).astype(np.float64)
    # atak 60 ms, bırakma 350 ms
    k2 = min(m.size, int(0.35 * SR))
    g = np.convolve(g, np.ones(k2) / k2, mode="same")
    return np.clip(g * 3, 0, 1)


def miks(kurgu, cikti_wav, taban):
    """kurgu: Kurgu nesnesi (kompozit.Kurgu). Görüntü süresine eşit stereo mix yazar."""
    d = kurgu.d
    sure = kurgu.sure
    n = int(round(sure * SR))
    buf = np.zeros((2, n))
    rapor = []

    # müzik
    m = d.get("muzik")
    muzik = None
    if m and m.get("dosya"):
        yol = coz_yol(m["dosya"], taban)
        muzik = coz(yol, m.get("giris", 0.0), sure + 0.1)[:, :n]
        if muzik.shape[1] < n:
            rapor.append(f"UYARI: müzik videodan kısa ({muzik.shape[1]/SR:.1f} sn < {sure:.1f} sn)")
        muzik = fade(muzik, m.get("giris_fade", 0.0), 0)
        bf = m.get("bitis_fade", 1.0)
        if bf > 0:
            e = min(n, muzik.shape[1])
            k = min(e, int(bf * SR))
            muzik[:, e - k:e] *= np.linspace(1, 0, k) ** 1.5
        muzik *= db(m.get("db", 0))
    elif m and m.get("uret"):
        # yedek: kodla üretilen müzik yatağı (gerçek müzik yoksa)
        u = m["uret"]
        muzik = sentez.render_music(u.get("stil", "happy"), u.get("bpm", 120), sure + 0.5, u.get("tohum", 1)).astype(np.float64)[:, :n]
        muzik = fade(muzik, 0.05, m.get("bitis_fade", 1.0)) * db(m.get("db", -6))
        rapor.append("müzik: kodla üretilen yedek yatak (" + u.get("stil", "happy") + ")")

    # seslendirme
    v = d.get("seslendirme")
    ses_v = None
    parcalar = list(seslendirme_parcalari(v))
    if parcalar:
        tmp = np.zeros((2, n))
        for pc, kazanc_db in parcalar:
            x = coz(coz_yol(pc["dosya"], taban), pc.get("giris", 0.0), pc.get("sure"), pc.get("hiz", 1.0))
            x = fade(x, 0.01, 0.03) * db(kazanc_db)
            koy(tmp, x, pc.get("bas", 0.0))
        ses_v = tmp
        rapor.append(f"seslendirme: {len(parcalar)} parça")
        if muzik is not None:
            g = zarf(ses_v)[:muzik.shape[1]]
            muzik *= (1 - g * (1 - db(v.get("kisma_db", -12))))[None, :]
    if muzik is not None:
        buf[:, :muzik.shape[1]] += muzik
    if ses_v is not None:
        buf += ses_v

    # çekimlerin doğal sesi
    for k in kurgu.klipler:
        if k.get("ses") is None:
            continue
        b = kurgu.bilgi(k["kaynak"])
        if b["tur"] != "video" or not b.get("ses"):
            continue
        uz = k["son"] - k["bas"]
        x = coz(k["kaynak"], k["giris"], uz, k["hiz"], temizle=bool(k.get("ses_temizle")))
        x = fade(x[:, :round(uz * SR)], 0.03, 0.03) * db(k["ses"])
        koy(buf, x, k["bas"])

    # SFX
    for s in d.get("sfx", []):
        if s.get("dosya"):
            x = coz(coz_yol(s["dosya"], taban))
            vurus = s.get("vurus", 0.0)
            x = fade(x, 0.005, 0.03)
        else:
            tur = s.get("tur", "whoosh")
            if tur not in sentez.SFX_FUNCS:
                rapor.append(f"UYARI: bilinmeyen sfx '{tur}'")
                continue
            x, an = sentez.get_sfx(tur)
            vurus = an / SR
        koy(buf, x * 0.5, s["t"] - vurus, db(s.get("db", -10)))

    # yumuşak sınırlama (tepe koruması; asıl seviye mastering'de)
    tepe = np.abs(buf).max()
    if tepe > 0.98:
        buf = np.tanh(buf / tepe * 1.2) / np.tanh(1.2) * 0.98
    wav_yaz(cikti_wav, buf)
    return rapor


def master_ve_birlestir(video, wav, cikti, lufs=-14.0):
    """İki geçişli loudnorm (doğrusal kazanç) + AAC + faststart."""
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", wav, "-af", f"loudnorm=I={lufs}:TP=-1:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    s = r.stderr
    try:
        mm = json.loads(s[s.rfind("{"):s.rfind("}") + 1])
        af = (f"loudnorm=I={lufs}:TP=-1:LRA=11:measured_I={mm['input_i']}:measured_TP={mm['input_tp']}:"
              f"measured_LRA={mm['input_lra']}:measured_thresh={mm['input_thresh']}:offset={mm['target_offset']}:linear=true")
        if float(mm["input_i"]) < -60:
            af = "anull"
    except Exception:
        af = f"loudnorm=I={lufs}:TP=-1"
    calistir([ffmpeg(), "-v", "error", "-y", "-i", video, "-i", wav, "-map", "0:v", "-map", "1:a", "-af", af,
              "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart"]
             + _renk_etiketi(video) + [cikti])


def _renk_etiketi(video):
    """Parçalar 'concat -c copy' ile birleşince bt709 renk etiketi (primaries/transfer) düşüyor; telefonlar rengi yanlış
    yorumlamasın diye H.264 bit akışına yeniden yazılır (kalite kapısı › dışa aktarım)."""
    try:
        r = subprocess.run([ffmpeg(), "-hide_banner", "-i", video], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if re.search(r"Video: h264", r.stderr):
            return ["-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1"]
    except Exception:
        pass
    return []
