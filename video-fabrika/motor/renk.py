# -*- coding: utf-8 -*-
"""Renk düzenleme (ffmpeg filtreleri, kaynak çözülürken uygulanır) + bitiş efektleri (numpy).

Yeni bir renk ayarı eklemek: RENKLER sözlüğüne ad → ffmpeg filtre dizesi ekle.
Filtre dizeleri her klibe kaynak çözülürken uygulanır (tek kodlama, hızlı).
"""
import os

import numpy as np

RENKLER = {
    "yok": "",
    # nötr, hafif kontrast + doygunluk
    "dogal": "eq=contrast=1.04:saturation=1.06",
    # yemek / esnaf: sıcak, canlı, iştah açıcı (kırmızı-turuncuyu öne çıkarır)
    "sicak": "colorbalance=rs=0.03:gs=0.0:bs=-0.04:rm=0.04:bm=-0.03:rh=0.02:bh=-0.02,"
             "vibrance=intensity=0.18,eq=contrast=1.07:saturation=1.08:gamma=0.98",
    # çok canlı, sosyal medya "pop"
    "canli": "vibrance=intensity=0.3,eq=contrast=1.1:saturation=1.15:brightness=0.01",
    # sinematik: gölgeler hafif camgöbeği, ışıklar turuncu, doygunluk düşük, siyahlar hafif açık
    "sinematik": "colorbalance=rs=-0.05:gs=0.0:bs=0.06:rh=0.06:gh=0.01:bh=-0.06,"
                 "curves=all='0/0.04 0.25/0.22 0.5/0.5 0.75/0.79 1/0.96',eq=saturation=0.86:contrast=1.03",
    # sıcak sinematik (altın saat)
    "altin": "colorbalance=rs=0.02:bs=-0.03:rm=0.05:bm=-0.05:rh=0.06:bh=-0.07,"
             "curves=all='0/0.03 0.5/0.52 1/0.97',eq=saturation=0.95:contrast=1.04",
    # soğuk / temiz (kasap vitrini, beyaz mekân)
    "temiz": "colorbalance=bs=0.02:bh=0.02,eq=contrast=1.06:saturation=1.04:brightness=0.015",
    "siyahbeyaz": "hue=s=0,eq=contrast=1.12",
    # koyu lüks (kasap / steakhouse / premium et): derin siyah, dolgun kırmızı, altın ışıklar
    "koyu_altin": "colorbalance=rs=0.015:bs=-0.02:rm=0.03:bm=-0.03:rh=0.05:gh=0.01:bh=-0.05,"
                  "curves=all='0/0 0.25/0.21 0.5/0.49 0.75/0.79 1/1',vibrance=intensity=0.14,eq=contrast=1.07:saturation=1.04",
    # ferah (klinik, beyaz mekân, sağlık): açık, temiz, hafif serin; ten tonunu bozmaz
    "ferah": "colorbalance=bs=0.012:bm=0.008:bh=0.01,curves=all='0/0.02 0.5/0.53 1/1',eq=contrast=1.02:saturation=1.02",
    # yumuşak film: siyahlar hafif kalkık, ılık parlak alanlar, hafif düşük doygunluk (zarif / premium)
    "yumusak": "colorbalance=rh=0.025:gh=0.008:bh=-0.02:bs=0.01,"
               "curves=all='0/0.025 0.5/0.51 1/0.975',eq=saturation=0.93:contrast=1.02",
}


LUT_KLASOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renkler")


def _lut(yol, guc=1.0):
    y = os.path.abspath(yol).replace("\\", "/").replace(":", r"\:")
    f = f"lut3d=file='{y}':interp=tetrahedral"
    if guc < 0.999:  # LUT'u kısmen uygula: orijinalle karıştır
        f = f"split[a][b];[b]{f}[c];[a][c]blend=all_expr='A*{1 - guc:.3f}+B*{guc:.3f}'"
    return f


def luts():
    return sorted(os.path.splitext(f)[0] for f in os.listdir(LUT_KLASOR) if f.endswith(".cube")) if os.path.isdir(LUT_KLASOR) else []


def filtre(ad_veya_dize):
    """Renk ayarı adı, renkler/<ad>.cube LUT'u ('ad' ya da 'ad@0.7' = %70 güç), .cube yolu ya da ham ffmpeg filtresi."""
    if not ad_veya_dize:
        return ""
    if ad_veya_dize in RENKLER:
        return RENKLER[ad_veya_dize]
    ad, _, guc = ad_veya_dize.partition("@")
    guc = float(guc) if guc else 1.0
    if os.path.exists(os.path.join(LUT_KLASOR, ad + ".cube")):
        return _lut(os.path.join(LUT_KLASOR, ad + ".cube"), guc)
    if ad.lower().endswith(".cube") and os.path.exists(ad):
        return _lut(ad, guc)
    return ad_veya_dize  # ham filtre


# ------------------------------------------------------------------ bitiş efektleri (kare üzerinde)
_vinyet_onbellek = {}
_gren_onbellek = {}


def vinyet(arr, guc):
    if guc <= 0:
        return arr
    h, w = arr.shape[:2]
    k = (w, h, round(guc, 3))
    if k not in _vinyet_onbellek:
        y, x = np.ogrid[:h, :w]
        d = np.sqrt(((x - w / 2) / (w / 2)) ** 2 * 0.8 + ((y - h / 2) / (h / 2)) ** 2)
        m = 1 - guc * np.clip((d - 0.55) / 0.9, 0, 1) ** 1.6
        _vinyet_onbellek[k] = m[..., None].astype(np.float32)
    return (arr.astype(np.float32) * _vinyet_onbellek[k]).astype(np.uint8)


def gren(arr, guc, kare_no):
    """Film greni: önceden üretilmiş 8 gürültü dokusu, kareye göre döner (deterministik)."""
    if guc <= 0:
        return arr
    h, w = arr.shape[:2]
    k = (w, h)
    if k not in _gren_onbellek:
        rng = np.random.RandomState(7)
        _gren_onbellek[k] = [(rng.standard_normal((h // 2, w // 2)).astype(np.float32)) for _ in range(8)]
    g = _gren_onbellek[k][kare_no % 8]
    g = np.repeat(np.repeat(g, 2, axis=0), 2, axis=1)[:h, :w]
    a = arr.astype(np.float32)
    lum = a.mean(axis=2, keepdims=True) / 255.0
    amp = guc * 255 * 0.06 * (1 - np.abs(lum - 0.5) * 1.2)  # orta tonlarda daha belirgin
    return np.clip(a + g[..., None] * amp, 0, 255).astype(np.uint8)


def sinema_bandi(arr, oran):
    """Üst-alt siyah bant (oran: kapatılan yükseklik oranı, ör. 0.08)."""
    if oran <= 0:
        return arr
    h = arr.shape[0]
    b = int(h * oran / 2)
    arr = arr.copy()
    arr[:b] = 0
    arr[h - b:] = 0
    return arr
