# -*- coding: utf-8 -*-
"""Çekim (shot) analizi ve ritim-çekim hizalama.

1) cekimler(yol): videoyu tek tek çekimlere böler (scdet, kare hassasiyetinde) ve her çekim için
   10 Hz'de keskinlik / hareket / parlaklık eğrileri çıkarır. Sonuç kaynağın yanındaki
   .vf_onbellek/ klasörüne yazılır (dosya değişmedikçe yeniden hesaplanmaz).

2) sigdir(...): elle verilen bir giriş noktasını, klip kaynaktaki sahne kesmesini geçmeyecek
   şekilde çekimin içine kaydırır.

3) hizala(...): KESME OPTİMİZASYONU — zaman çizgisini yarım-vuruş ızgarasında dilimlere ayırıp
   her dilime bir çekim ve çekim içinde bir pencere atar. Dinamik programlama ile çözülür.

   Izgara noktaları  g_0=0 < g_1=t0 < g_2=t0+u < ...   (u = birim × T, T = vuruş süresi)
   Durum             F[i][m] = g_i anına kadar doldurulmuş, son kullanılan çekim m iken en iyi puan
   Geçiş             F[i+k][m'] = max  F[i][m] + P(i+k, m', k)          (m' > m: kaynak sırası korunur)
   Dilim puanı       P = w_v·(V(g_{i+k}) − V̄) + w_k·Q(m', k)·(d/d*) − w_s·((d − d*)/d*)² − c − w_a·(atlanan grup) − w_t·[aynı grup]
     (d = k·u dilim süresi; V̄ = 0,6 ortalama vuruş gücü → kesme SAYISI değil kesmenin vuruşa İSABETİ ödüllenir;
      Q süreyle ağırlıklı → uzun iyi çekim kısa iki çekimden değerli; c = kesme başına sabit maliyet)
     V(t)  : t'deki kesmenin vuruş gücü = ölçü başı 1, vuruş 0.7, yarım vuruş 0.35 (+ müzikteki vurgu)
     Q(m,k): çekim m içindeki k·u uzunluğunda EN İYİ pencerenin kalitesi
             = 0.55·keskinlik(10. yüzdelik, normalize) + 0.25·h/(h+h₀) (canlılık) + 0.20·pozlama
     d*    : hedef dilim süresi (stilin temposu)
     grup  : kesintisiz tek çekim (uzun ham çekim parca_sn'de bölünse de parçaları tek grup). w_a: atlanan her grup
             (baş ve son dahil) → videonun tüm çekimlere yayılması; w_t: aynı grubu art arda kullanma → çeşitlilik
   Sınır: k·u·hız ≤ çekim_uzunluğu − 2·kenar_payı  →  hiçbir klip kaynakta kesme geçemez.
   (≤ %12 taşan pencere, klibi o oranda yavaşlatarak sığdırılır; küçük bir ceza alır.)
   Sonuç geri izlenir (backtrack); her dilim için (çekim, pencere girişi, süre) döner.
   Karmaşıklık O(N·M²·K) — 40 ızgara × 30 çekim × 6 uzunluk ≈ 0,2 M adım (anında).
"""
import hashlib
import os
import re
import subprocess

import numpy as np

from .medya import HDR_FILTRE, probe
from .temel import ffmpeg, oku_json, yaz_json

SURUM = 3  # 3: ilgi eğrisi (özne/renk zenginliği)
ORNEK_HZ = 10.0


def _onbellek_yolu(yol):
    d = os.path.join(os.path.dirname(os.path.abspath(yol)), ".vf_onbellek")
    os.makedirs(d, exist_ok=True)
    ad = re.sub(r"[^\w\-]+", "_", os.path.basename(yol))
    return os.path.join(d, ad + ".cekim.json")


def _imza(yol):
    st = os.stat(yol)
    return hashlib.md5(f"{SURUM}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()


def _kesmeler(yol, hdr, esik):
    vf = "scale=240:-2,scdet=threshold=%g:sc_pass=0" % esik
    if hdr:
        vf = HDR_FILTRE + "," + vf
    p = subprocess.run([ffmpeg(), "-hide_banner", "-i", yol, "-vf", vf, "-an", "-f", "null", "-"], capture_output=True)
    q = p.stderr.decode("utf-8", "replace")
    return [(float(t), float(s)) for s, t in re.findall(r"lavfi\.scd\.score: ([\d.]+), lavfi\.scd\.time: ([\d.]+)", q)]


def _egriler(b):
    w, h = b["en"], b["boy"]
    tw = 96 if w <= h else 160
    th = int(round(tw * h / w / 2)) * 2
    vf = f"fps={ORNEK_HZ},scale={tw}:{th}:flags=area"
    if b.get("hdr"):
        vf = HDR_FILTRE + "," + vf
    p = subprocess.run([ffmpeg(), "-v", "error", "-i", b["dosya"], "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    n = len(p.stdout) // (tw * th * 3)
    K = np.frombuffer(p.stdout[:n * tw * th * 3], np.uint8).reshape(n, th, tw, 3).astype(np.float32)
    g = K.mean(axis=3)
    lap = -4 * g[:, 1:-1, 1:-1] + g[:, :-2, 1:-1] + g[:, 2:, 1:-1] + g[:, 1:-1, :-2] + g[:, 1:-1, 2:]
    kes = lap.reshape(n, -1).var(axis=1)
    hrk = np.concatenate([[0.0], np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))]) if n else np.zeros(0)
    par = g.mean(axis=(1, 2))
    renk = K.mean(axis=(1, 2))
    # İLGİ: kadraj merkezindeki renk zenginliği (Hasler–Süsstrunk renklilik), özne var mı?
    #   rg = R−G, yb = (R+G)/2 − B ;  M = √(σ_rg² + σ_yb²) + 0,3·√(μ_rg² + μ_yb²)
    # Yemek/ürün yüksek, boş gri mermer masa / duvar / zemin düşük. Dosya içinde göreli: ilgi = min(1, M / M_p90).
    # Pencere puanında 10. yüzdelik kullanılır → yemekten boş masaya kayan pencere (kuyruğu boş) cezalanır.
    y0, y1, x0, x1 = int(th * 0.25), int(th * 0.8), int(tw * 0.2), int(tw * 0.8)
    C = K[:, y0:y1, x0:x1, :]
    rg = C[..., 0] - C[..., 1]
    yb = 0.5 * (C[..., 0] + C[..., 1]) - C[..., 2]
    M = np.sqrt(rg.reshape(n, -1).var(1) + yb.reshape(n, -1).var(1)) + 0.3 * np.sqrt(
        rg.reshape(n, -1).mean(1) ** 2 + yb.reshape(n, -1).mean(1) ** 2) if n else np.zeros(0)
    ilgi = np.clip(M / max(float(np.percentile(M, 90)) if n else 1.0, 1e-6), 0, 1) if n else np.zeros(0)
    return kes, hrk, par, renk, ilgi


def cekimler(yol, esik=8.0, en_kisa=0.15):
    """→ {"sure","fps","kesmeler":[t..], "cekimler":[{"bas","son","sure","keskinlik","hareket","parlaklik","renk"}], "egri":{...}}"""
    on = _onbellek_yolu(yol)
    imza = _imza(yol)
    if os.path.exists(on):
        d = oku_json(on)
        if d.get("imza") == imza and d.get("esik") == esik:
            return d
    b = probe(yol)
    if b["tur"] != "video":
        raise ValueError("çekim analizi yalnız video için: " + yol)
    ham = _kesmeler(b["dosya"], b.get("hdr"), esik)
    kes = []
    for t, s in ham:
        if t < en_kisa or t > b["sure"] - en_kisa:
            continue
        if kes and t - kes[-1] < en_kisa:
            continue
        kes.append(round(t, 4))
    kk, hh, pp, rr, ii = _egriler(b)
    sinir = [0.0] + kes + [b["sure"]]
    liste = []
    ref_kes = float(np.percentile(kk, 90)) if len(kk) else 1.0
    for a, z in zip(sinir[:-1], sinir[1:]):
        i0, i1 = int(np.ceil(a * ORNEK_HZ)), int(np.floor(z * ORNEK_HZ))
        sl = slice(i0, max(i0 + 1, i1))
        liste.append({"bas": round(a, 4), "son": round(z, 4), "sure": round(z - a, 4),
                      "keskinlik": round(float(np.mean(kk[sl]) / max(ref_kes, 1e-6)), 3) if len(kk) else 0,
                      "hareket": round(float(np.mean(hh[sl])), 2) if len(hh) else 0,
                      "parlaklik": round(float(np.mean(pp[sl])), 1) if len(pp) else 0,
                      "renk": [round(float(x), 1) for x in (rr[sl].mean(axis=0) if len(rr) else [0, 0, 0])]})
    d = {"imza": imza, "esik": esik, "dosya": yol, "sure": b["sure"], "fps": b["fps"], "kesmeler": kes,
         "cekimler": liste, "egri": {"hz": ORNEK_HZ, "keskinlik": [round(float(x) / max(ref_kes, 1e-6), 3) for x in kk],
                                      "hareket": [round(float(x), 2) for x in hh], "parlaklik": [round(float(x), 1) for x in pp],
                                      "ilgi": [round(float(x), 3) for x in ii]}}
    yaz_json(on, d)
    return d


def cekim_bul(analiz, t):
    for i, c in enumerate(analiz["cekimler"]):
        if c["bas"] - 1e-3 <= t < c["son"]:
            return i, c
    return len(analiz["cekimler"]) - 1, analiz["cekimler"][-1]


def kenar_payi(analiz):
    """Sahne sınırından uzak durma payı: 1 kare (kesme karesindeki karışık/bulanık kareyi atlar)."""
    return 1.0 / max(analiz.get("fps") or 30, 1)


ESNEME = 1.12  # pencere sahneye en çok %12 taşıyorsa klip o kadar yavaşlatılır (göz fark etmez)


def sigdir(analiz, giris, sure_src):
    """giris'i, [giris, giris+sure_src] kaynakta tek çekim içinde kalacak şekilde kaydır.
    → (yeni_giris, sigiyor_mu, cekim_kapasitesi)"""
    pay = kenar_payi(analiz)
    _, c = cekim_bul(analiz, giris)
    a, z = c["bas"] + pay, c["son"] - pay
    kap = max(0.0, z - a)
    if sure_src <= kap:
        return round(min(max(giris, a), z - sure_src), 4), True, kap
    return round(a, 4), False, kap


def kesme_gecen(analiz, giris, sure_src):
    """Kaynak aralığının içinden geçen sahne kesmeleri."""
    pay = kenar_payi(analiz) * 0.5
    return [k for k in analiz["kesmeler"] if giris + pay < k < giris + sure_src - pay]


# ------------------------------------------------------------------ pencere kalitesi
def pencere_kalite(analiz, cekim, uzunluk, hiz=1.0):
    """Çekim içindeki `uzunluk` (çıktı sn) pencereleri arasından en iyisi → (puan, giris)."""
    e = analiz["egri"]
    hz = e["hz"]
    pay = kenar_payi(analiz)
    a, z = cekim["bas"] + pay, cekim["son"] - pay
    L = uzunluk * hiz
    esne = 1.0
    if L > z - a + 1e-6:
        if L > (z - a) * ESNEME:
            return None, None, None
        esne = (z - a) / L
        L = z - a
    kes, hrk, par = np.array(e["keskinlik"]), np.array(e["hareket"]), np.array(e["parlaklik"])
    ilg = np.array(e["ilgi"]) if e.get("ilgi") else None
    adim = 1.0 / hz
    en_iyi, en_g = -1e9, a
    g = a
    while g + L <= z + 1e-6:
        i0, i1 = int(round(g * hz)), max(int(round(g * hz)) + 1, int(round((g + L) * hz)))
        i1 = min(i1, len(kes))
        if i0 >= i1:
            break
        k = float(np.percentile(kes[i0:i1], 10))
        h = float(np.mean(hrk[i0:i1]))
        p = float(np.mean(par[i0:i1]))
        poz = 1.0 - min(1.0, abs(p - 120.0) / 110.0)
        if ilg is not None and len(ilg) >= i1:
            ig = float(np.percentile(ilg[i0:i1], 10))  # pencerenin en "boş" anı
            puan = 0.45 * min(1.2, k) + 0.20 * h / (h + 4.0) + 0.15 * poz + 0.35 * ig
        else:
            puan = 0.55 * min(1.2, k) + 0.25 * h / (h + 4.0) + 0.20 * poz
        if puan > en_iyi + 1e-9:
            en_iyi, en_g = puan, g
        g += adim
    return en_iyi - 0.15 * (1 - esne) / (1 - 1 / ESNEME), round(en_g, 4), esne


# ------------------------------------------------------------------ ritim-çekim hizalama (DP)
def hizala(havuz, izgara, hedef_sure, uzunluklar, w_v=1.0, w_k=1.0, w_s=2.0, w_a=0.2, w_t=0.3, w_r=0.12, w_p=0.08, c=0.25,
           v_ort=0.6):
    """havuz: [{"kaynak", "analiz", "cekim", "hiz"}] (kaynak sırasına göre)
    izgara: artan zamanlar listesi [g_0=baş, ..., g_N=bitiş] ve her biri için vuruş gücü → [(t, V)]
    hedef_sure: d* (sn) · uzunluklar: izin verilen dilim uzunlukları (ızgara adımı sayısı) ör. [1,2,3]
    Durum F[i, m, kp]: g_i'ye kadar dolu, son çekim m, son dilim uzunluğu kp (w_r: aynı uzunluğu art arda tekrar cezası →
    0,3 / 0,6 / 0,9 sn karışık, canlı ritim). m2 üzerinden numpy ile vektörlenmiştir.
    w_p: ölçek dili — katalog anlarından gelen plan ölçeği (genis/orta/yakin/detay) art arda aynıysa ceza; kurgu
    geniş → orta → yakın arasında gidip gelir (profesyonel kurgunun temel kuralı: aynı ölçekte kesme "atlama" gibi durur).
    → [{"havuz_i","bas","son","giris","hiz"}]  ya da None (çözüm yoksa)"""
    N, M = len(izgara) - 1, len(havuz)
    if M == 0 or N <= 0:
        return None
    t = [g[0] for g in izgara]
    V = [g[1] for g in izgara]
    K = list(uzunluklar)
    nk = len(K)
    NEG = -1e18
    # çekim grupları: aynı dosyanın aynı kesintisiz çekiminden bölünmüş parçalar tek grup (kok = bölünmeden önceki başlangıç)
    grup, onceki = [], None
    for h in havuz:
        a = (h.get("yol", h.get("kaynak")), h["cekim"].get("kok", h["cekim"]["bas"]))
        grup.append((grup[-1] + (a != onceki)) if grup else 0)
        onceki = a
    grup = np.array(grup)
    G_son = int(grup[-1])
    bonus = np.array([float(h.get("bonus", 0.0)) for h in havuz])
    _pl = {"genis": 0, "orta": 1, "yakin": 2, "detay": 2}
    plan = np.array([_pl.get((h.get("an") or {}).get("plan"), -1) for h in havuz])

    Qc = {}  # pencere süresi → (q[M], giris[M], esne[M]); sığmayan pencere q = nan

    def Qd(d):
        an = round(d, 4)
        if an not in Qc:
            q, g, e = np.full(M, np.nan), np.zeros(M), np.ones(M)
            for m, h in enumerate(havuz):
                r = pencere_kalite(h["analiz"], h["cekim"], d, h.get("hiz", 1.0))
                if r[0] is not None:
                    q[m], g[m], e[m] = r
            Qc[an] = (q, g, e)
        return Qc[an]

    F = np.full((N + 1, M + 1, nk + 1), NEG)  # m = 0 → "henüz çekim yok"; kp = nk → "önceki dilim yok"
    Bi = np.zeros((N + 1, M + 1, nk + 1), np.int32)
    Bm = np.zeros((N + 1, M + 1, nk + 1), np.int32)
    Bk = np.zeros((N + 1, M + 1, nk + 1), np.int32)
    F[0, 0, nk] = 0.0
    for i in range(N):
        canli = np.where(F[i].max(axis=1) > NEG / 2)[0]
        if not len(canli):
            continue
        for ki, k in enumerate(K):
            j = i + k
            if j > N:
                continue
            d = t[j] - t[i]
            q, _, _ = Qd(d)
            q = q + bonus  # katalog kalitesi / seri üretimde önceden kullanılmış parça cezası
            taban = w_v * (V[j] - v_ort) + w_k * q * (d / hedef_sure) - w_s * ((d - hedef_sure) / hedef_sure) ** 2 - c
            for m in canli:
                row = F[i, m].copy()
                row[ki] -= w_r  # aynı uzunluk art arda
                kp = int(np.argmax(row))
                f = row[kp]
                if f <= NEG / 2 or m >= M:
                    continue
                g2 = grup[m:]
                if m > 0:
                    g1 = grup[m - 1]
                    atla = w_a * np.maximum(0, g2 - g1 - 1) + w_t * (g2 == g1)
                    if plan[m - 1] >= 0:
                        atla = atla + w_p * (plan[m:] == plan[m - 1])
                else:
                    atla = w_a * g2
                p = f + taban[m:] - atla
                p = np.where(np.isnan(p), NEG, p)
                cur = F[j, m + 1:, ki]
                iyi = p > cur
                if iyi.any():
                    cur[iyi] = p[iyi]
                    Bi[j, m + 1:, ki][iyi] = i
                    Bm[j, m + 1:, ki][iyi] = m
                    Bk[j, m + 1:, ki][iyi] = kp
    son = F[N, 1:, :nk] - w_a * (G_son - grup)[:, None]
    m_son, k_son = np.unravel_index(int(np.argmax(son)), son.shape)
    if son[m_son, k_son] <= NEG / 2:
        return None
    sonuc, j, m, kk = [], N, int(m_son) + 1, int(k_son)
    while j > 0:
        i, m_once, kp = int(Bi[j, m, kk]), int(Bm[j, m, kk]), int(Bk[j, m, kk])
        _, g, e = Qd(t[j] - t[i])
        sonuc.append({"havuz_i": m - 1, "bas": t[i], "son": t[j], "giris": round(float(g[m - 1]), 4),
                      "hiz": round(havuz[m - 1].get("hiz", 1.0) * float(e[m - 1]), 4)})
        j, m, kk = i, m_once, kp
    return list(reversed(sonuc))
