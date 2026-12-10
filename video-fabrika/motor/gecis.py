# -*- coding: utf-8 -*-
"""Geçişler. Bir geçiş, giden (A) ve gelen (B) kareyi ve pencere içindeki konumu u (0..1;
kesme anı u=0.5) alır, birleştirilmiş kareyi döndürür. Kareler numpy uint8 (H, W, 3).

Yeni geçiş eklemek: fonksiyon yaz, GECISLER sözlüğüne ekle. Varsayılan süresini SURELER'e yaz.
"""
import math

import numpy as np
from PIL import Image

from .temel import ease_in, ease_in_out, ease_out, ease_out_expo, hex_rgb, sinirla


def _karistir(A, B, a):
    if a <= 0:
        return A
    if a >= 1:
        return B
    return (A.astype(np.float32) * (1 - a) + B.astype(np.float32) * a).astype(np.uint8)


def _renk_karistir(X, renk, a):
    if a <= 0:
        return X
    c = np.array(renk, np.float32)
    return (X.astype(np.float32) * (1 - a) + c * a).clip(0, 255).astype(np.uint8)


def _yon_bulanik(X, r, eksen=1):
    """Yönlü hareket bulanıklığı (küçültülmüş kopyada kutu filtresi)."""
    r = int(r)
    if r < 2:
        return X
    h, w = X.shape[:2]
    k = 4
    small = np.asarray(Image.fromarray(X).resize((w // k, h // k), Image.BILINEAR)).astype(np.float32)
    rr = max(1, r // k)
    pad = [(0, 0)] * 3
    pad[eksen] = (rr, rr)
    p = np.pad(small, pad, mode="edge")
    c = np.cumsum(p, axis=eksen, dtype=np.float32)
    if eksen == 1:
        c = np.concatenate([np.zeros_like(c[:, :1]), c], axis=1)
        out = (c[:, 2 * rr + 1:] - c[:, :-2 * rr - 1]) / (2 * rr + 1)
    else:
        c = np.concatenate([np.zeros_like(c[:1]), c], axis=0)
        out = (c[2 * rr + 1:] - c[:-2 * rr - 1]) / (2 * rr + 1)
    big = np.asarray(Image.fromarray(out.clip(0, 255).astype(np.uint8)).resize((w, h), Image.BILINEAR))
    # keskin kopyayla az karıştır: kenarlar tamamen erimesin
    return _karistir(X, big, min(1.0, r / 40))


def _olcekle(X, s):
    """Merkezden ölçekle (s>1 yakınlaş)."""
    if abs(s - 1) < 1e-3:
        return X
    h, w = X.shape[:2]
    if s > 1:
        bw, bh = w / s, h / s
        box = ((w - bw) / 2, (h - bh) / 2, (w + bw) / 2, (h + bh) / 2)
        return np.asarray(Image.fromarray(X).resize((w, h), Image.BILINEAR, box=box))
    im = Image.fromarray(X).resize((max(1, int(w * s)), max(1, int(h * s))), Image.BILINEAR)
    out = Image.new("RGB", (w, h))
    out.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    return np.asarray(out)


def _zoom_bulanik(X, s, guc):
    """Ucuz radyal bulanıklık: farklı ölçekli 3 kopyanın ortalaması."""
    if guc < 0.01:
        return _olcekle(X, s)
    a = _olcekle(X, s).astype(np.float32)
    b = _olcekle(X, s * (1 + guc * 0.06)).astype(np.float32)
    c = _olcekle(X, s * (1 + guc * 0.12)).astype(np.float32)
    return ((a + b + c) / 3).astype(np.uint8)


# ------------------------------------------------------------------ geçişler
def kesme(A, B, u, p):
    return A if u < 0.5 else B


def cakisma(A, B, u, p):
    return _karistir(A, B, ease_in_out(u))


def flas(A, B, u, p):
    renk = hex_rgb(p.get("renk", "#ffffff"))
    X = A if u < 0.5 else B
    a = (u / 0.5) ** 3 if u < 0.5 else (1 - (u - 0.5) / 0.5) ** 1.6
    return _renk_karistir(X, renk, a * p.get("guc", 0.85))


def karartma(A, B, u, p):
    renk = hex_rgb(p.get("renk", "#000000"))
    X = A if u < 0.5 else B
    a = ease_in_out(u / 0.5) if u < 0.5 else 1 - ease_in_out((u - 0.5) / 0.5)
    return _renk_karistir(X, renk, a)


def zoom_vurus(A, B, u, p):
    """A hızla içeri dalar, B büyükten oturur (vuruşta enerji)."""
    g = p.get("guc", 0.3)
    if u < 0.5:
        v = ease_in(u / 0.5)
        X = _zoom_bulanik(A, 1 + g * v, v)
        return _renk_karistir(X, (255, 255, 255), 0.25 * v ** 2)
    v = (u - 0.5) / 0.5
    s = 1 + g * (1 - ease_out_expo(v))
    X = _zoom_bulanik(B, s, 1 - v)
    return _renk_karistir(X, (255, 255, 255), 0.25 * (1 - v) ** 3)


def _kaydir(yon):
    def f(A, B, u, p):
        h, w = A.shape[:2]
        e = ease_in_out(u)
        hiz = 6 * e * (1 - e)  # 0..1.5 (türev şekli)
        yatay = yon in ("sol", "sag")
        boy = w if yatay else h
        isaret = -1 if yon in ("sol", "yukari") else 1
        ofs = int(e * boy) * isaret
        out = np.empty_like(A)
        if yatay:
            if isaret < 0:
                k = -ofs
                out[:, :w - k] = A[:, k:]
                out[:, w - k:] = B[:, :k]
            else:
                k = ofs
                out[:, k:] = A[:, :w - k]
                out[:, :k] = B[:, w - k:]
        else:
            if isaret < 0:
                k = -ofs
                out[:h - k] = A[k:]
                out[h - k:] = B[:k]
            else:
                k = ofs
                out[k:] = A[:h - k]
                out[:k] = B[h - k:]
        return _yon_bulanik(out, hiz * p.get("bulanik", 70), 1 if yatay else 0)
    return f


def isik(A, B, u, p):
    """Işık sızması: sıcak parlama tepe noktasında çapraz geçiş (sinematik)."""
    h, w = A.shape[:2]
    X = _karistir(A, B, ease_in_out(u)).astype(np.float32)
    a = math.sin(math.pi * sinirla(u)) ** 1.5 * p.get("guc", 0.8)
    renk = np.array(hex_rgb(p.get("renk", "#ffb45a")), np.float32)
    y, x = np.ogrid[:h:4, :w:4]
    cx = w * (0.2 + 0.6 * u)
    m = np.exp(-(((x * 1.0 - cx) / (w * 0.6)) ** 2 + ((y - h * 0.3) / (h * 0.7)) ** 2))
    m = np.repeat(np.repeat(m, 4, axis=0), 4, axis=1)[:h, :w, None]
    X = X + (renk * m * a)            # eklemeli (screen benzeri)
    return X.clip(0, 255).astype(np.uint8)


def silme(A, B, u, p):
    """Yumuşak kenarlı silme (yön: sol/sag/yukari/asagi)."""
    h, w = A.shape[:2]
    e = ease_in_out(u)
    yon = p.get("yon", "sol")
    yum = p.get("yumusak", 0.08)
    if yon in ("sol", "sag"):
        x = np.linspace(0, 1, w)[None, :]
        if yon == "sol":
            x = 1 - x
    else:
        x = np.linspace(0, 1, h)[:, None]
        if yon == "yukari":
            x = 1 - x
    m = np.clip((e * (1 + yum) - x) / yum, 0, 1)[..., None]
    return (A * (1 - m) + B * m).astype(np.uint8)


def _leke_maske(w, h, ilerleme, tohum=3, merkez=(0.15, 0.1)):
    """Düzensiz kenarlı büyüyen boya lekesi maskesi (0..1)."""
    k = 4
    sw, sh = w // k, h // k
    y, x = np.mgrid[0:sh, 0:sw].astype(np.float32)
    cx, cy = merkez[0] * sw, merkez[1] * sh
    dx, dy = x - cx, y - cy
    r = np.sqrt(dx * dx + dy * dy)
    a = np.arctan2(dy, dx)
    rng = np.random.RandomState(tohum)
    kenar = np.zeros_like(a)
    for i in range(1, 7):
        kenar += rng.uniform(0.02, 0.09) / i ** 0.5 * np.sin(a * (i + 2) + rng.uniform(0, 6.28))
    rmax = math.hypot(max(cx, sw - cx), max(cy, sh - cy)) * 1.25
    R = ilerleme * rmax * (1 + kenar)
    m = np.clip((R - r) / 6.0, 0, 1)
    m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)).astype(np.float32) / 255
    return m


def boya(A, B, u, p):
    """B, köşeden büyüyen düzensiz boya lekesinin içinden açılır (marka renklerine geçiş)."""
    h, w = A.shape[:2]
    e = ease_in(u) * 0.35 + ease_in_out(u) * 0.65
    m = _leke_maske(w, h, e, p.get("tohum", 3), tuple(p.get("merkez", (0.12, 0.08))))[..., None]
    golge = p.get("golge")
    X = A.astype(np.float32)
    if golge:
        m2 = _leke_maske(w, h, min(1.0, e * 1.06 + 0.02), p.get("tohum", 3) + 1, tuple(p.get("merkez", (0.12, 0.08))))[..., None]
        X = X * (1 - m2) + np.array(hex_rgb(golge), np.float32) * m2
    return (X * (1 - m) + B.astype(np.float32) * m).astype(np.uint8)


GECISLER = {
    "kesme": kesme, "cakisma": cakisma, "flas": flas, "karartma": karartma, "zoom_vurus": zoom_vurus,
    "kaydir_sol": _kaydir("sol"), "kaydir_sag": _kaydir("sag"), "kaydir_yukari": _kaydir("yukari"),
    "kaydir_asagi": _kaydir("asagi"), "isik": isik, "silme": silme, "boya": boya,
}

# varsayılan süreler (sn)
SURELER = {"kesme": 0.0, "cakisma": 0.5, "flas": 0.2, "karartma": 0.6, "zoom_vurus": 0.3, "kaydir_sol": 0.3,
           "kaydir_sag": 0.3, "kaydir_yukari": 0.3, "kaydir_asagi": 0.3, "isik": 0.8, "silme": 0.5, "boya": 0.7}


def normalize(g):
    """'flas' ya da {"tip":..., "sure":...} → sözlük (süre doldurulmuş)."""
    if not g:
        return {"tip": "kesme", "sure": 0.0}
    if isinstance(g, str):
        g = {"tip": g}
    g = dict(g)
    g.setdefault("sure", SURELER.get(g.get("tip"), 0.3))
    if g.get("tip") == "kesme":
        g["sure"] = 0.0
    return g


def uygula(g, A, B, u):
    return GECISLER.get(g.get("tip"), kesme)(A, B, u, g)
