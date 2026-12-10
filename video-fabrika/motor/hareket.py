# -*- coding: utf-8 -*-
"""Kamera hareketleri: her klip için zamanla değişen (ölçek, odak x, odak y).

Bir hareket fonksiyonu u (klip içi 0..1 konum; geçiş taşmalarında <0 veya >1 olabilir),
t (klip içi saniye) ve parametreleri alır, (olcek>=1, dx, dy) döndürür.
dx, dy: odak noktasının kaydırılması (tuval oranı cinsinden, ±).

Yeni hareket eklemek: fonksiyonu yaz, HAREKETLER sözlüğüne ekle. Stil/konsept adıyla çağırır.
"""
import math

from .temel import ease_in_out, ease_out, ease_out_expo, ease_back, gurultu1, sinirla


def sabit(u, t, p):
    return 1.0 + p.get("guc", 0.0), 0.0, 0.0


def itme(u, t, p):            # yavaşça içeri (push-in)
    g = p.get("guc", 0.08)
    return 1.0 + g * ease_in_out(u) if p.get("egri") == "girciks" else 1.0 + g * sinirla(u) ** 0.9, 0.0, 0.0


def cekme(u, t, p):           # yavaşça dışarı (pull-out)
    g = p.get("guc", 0.08)
    return 1.0 + g * (1 - sinirla(u) ** 0.9), 0.0, 0.0


def _kaydir(yon):
    def f(u, t, p):
        g = p.get("guc", 0.1)
        s = 1.0 + g
        v = (sinirla(u) - 0.5) * g * 0.9
        dx, dy = {"sol": (-v, 0), "sag": (v, 0), "yukari": (0, -v), "asagi": (0, v)}[yon]
        return s, dx, dy
    return f


def vurgu(u, t, p):           # girişte hızlı yakınlaşma darbesi, sonra yavaş itme (kanca / vuruş)
    g = p.get("guc", 0.12)
    d = p.get("darbe", 0.25)          # darbe süresi (sn)
    a = ease_out_expo(t / d) if d > 0 else 1.0
    return 1.0 + g * (1 - a) + 0.04 * sinirla(u), 0.0, 0.0


def nefes(u, t, p):           # durağan ama canlı: çok hafif süzülme
    g = p.get("guc", 0.03)
    return 1.0 + g + g * 0.5 * math.sin(t * 0.9), g * 0.25 * math.sin(t * 0.6), g * 0.2 * math.cos(t * 0.5)


def el_kamerasi(u, t, p):     # yumuşak el kamerası titreşimi (sinematik)
    g = p.get("guc", 0.015)
    tohum = p.get("tohum", 1)
    return 1.0 + g * 2.5, g * gurultu1(t * 0.7, tohum), g * gurultu1(t * 0.7, tohum + 9)


def zoom_giris(u, t, p):      # büyükten oturma (pop-in)
    g = p.get("guc", 0.18)
    d = p.get("darbe", 0.4)
    return 1.0 + g * (1 - ease_back(t / d, 1.2)) if t < d else 1.0, 0.0, 0.0


HAREKETLER = {
    "sabit": sabit, "itme": itme, "cekme": cekme, "vurgu": vurgu, "nefes": nefes,
    "el": el_kamerasi, "zoom_giris": zoom_giris,
    "kaydir_sol": _kaydir("sol"), "kaydir_sag": _kaydir("sag"),
    "kaydir_yukari": _kaydir("yukari"), "kaydir_asagi": _kaydir("asagi"),
}


def hesapla(hareket, u, t):
    """hareket: {"tip": ad, ...parametreler} → (olcek, dx, dy)"""
    if not hareket:
        return 1.0, 0.0, 0.0
    if isinstance(hareket, str):
        hareket = {"tip": hareket}
    f = HAREKETLER.get(hareket.get("tip", "sabit"), sabit)
    s, dx, dy = f(u, t, hareket)
    return max(1.0, s), dx, dy


def maks_olcek(hareket):
    """Kaynağı çözerken ne kadar pay bırakılacağı (önizleme yerine güvenli üst sınır)."""
    if not hareket:
        return 1.0
    if isinstance(hareket, str):
        hareket = {"tip": hareket}
    g = hareket.get("guc", 0.1)
    return 1.0 + abs(g) * 1.3 + 0.06
