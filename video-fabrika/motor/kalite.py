# -*- coding: utf-8 -*-
"""Kalite kontrol: donma/siyah kare, ses seviyesi (bölüm bölüm), kesme noktası kontrol sayfası."""
import os
import re
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from .medya import _font
from .temel import ffmpeg, zaman_str


def olc(video):
    q = subprocess.run([ffmpeg(), "-hide_banner", "-i", video, "-vf",
                        "freezedetect=n=0.002:d=0.4,blackdetect=d=0.1:pix_th=0.06",
                        "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    don = [(float(a), float(b)) for a, b in zip(re.findall(r"freeze_start: ([\d.]+)", q),
                                                re.findall(r"freeze_end: ([\d.]+)", q) + ["999"] * 50)]
    siyah = re.findall(r"black_start:([\d.]+)", q)
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", q)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", q)
    return {"donma": don, "siyah": [float(x) for x in siyah], "lufs": float(I[-1]) if I else None,
            "tepe_db": float(tp[-1]) if tp else None}


def kareler_al(video, zamanlar, en=216):
    out = []
    for t in zamanlar:
        p = subprocess.run([ffmpeg(), "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", video, "-frames:v", "1",
                            "-vf", f"scale={en}:-2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        raw = p.stdout
        h = len(raw) // (en * 3)
        out.append(Image.frombytes("RGB", (en, h), raw[:en * h * 3]) if h else Image.new("RGB", (en, int(en * 16 / 9))))
    return out


def sayfa(video, zamanlar, cikti, sutun=8, baslik=""):
    ims = kareler_al(video, zamanlar)
    w, h = ims[0].size
    ust = 30 if baslik else 0
    satir = (len(ims) + sutun - 1) // sutun
    S = Image.new("RGB", (sutun * w, ust + satir * (h + 20)), "#111")
    d = ImageDraw.Draw(S)
    f = _font(13)
    if baslik:
        d.text((6, 6), baslik, fill="#ffd400", font=_font(16))
    for i, (im, t) in enumerate(zip(ims, zamanlar)):
        x, y = (i % sutun) * w, ust + (i // sutun) * (h + 20)
        S.paste(im, (x, y))
        d.text((x + 4, y + h + 2), zaman_str(t), fill="#fff", font=f)
    S.save(cikti, quality=85)
    return cikti


def rapor(video, kurgu, klasor):
    m = olc(video)
    sure = kurgu.sure
    # her saniyeden bir kare + her kesmenin ±2 kare çevresi
    sayfa(video, [i + 0.5 for i in range(int(sure))], os.path.join(klasor, "qa_saniyeler.jpg"), baslik="her saniye")
    kesmeler = [k["bas"] for k in kurgu.klipler[1:]]
    zs = []
    for c in kesmeler:
        zs += [c - 2 / kurgu.fps, c + 1 / kurgu.fps]
    if zs:
        sayfa(video, zs, os.path.join(klasor, "qa_kesmeler.jpg"), sutun=8, baslik="kesme öncesi | sonrası (çiftler)")
    satirlar = [f"süre {sure:.2f} sn · loudness {m['lufs']} LUFS · gerçek tepe {m['tepe_db']} dBFS"]
    uzun_donma = [d for d in m["donma"] if d[1] - d[0] >= 0.4]
    # beklenen durağanlık: fotoğraf klipleri ve kapanış kartı
    sabit = [(L["bas"] - 0.05, L["son"] + 0.1) for L in kurgu.d.get("katmanlar", []) if L.get("tip") == "marka_karti"]
    from .medya import tur_bul
    sabit += [(k["bas"] - 0.05, k["son"] + 0.05) for k in kurgu.klipler if tur_bul(k["kaynak"]) == "foto"]
    hatali = [(a, b) for a, b in uzun_donma if not any(x <= a and min(b, sure) <= y for x, y in sabit)]
    satirlar.append("donma (>=0.4 sn): " + (", ".join(f"{a:.2f}-{min(b, sure):.2f}" for a, b in hatali) if hatali else "yok")
                    + (f" ({len(uzun_donma) - len(hatali)} beklenen: fotoğraf / kapanış kartı)" if len(uzun_donma) > len(hatali) else ""))
    # kasıtlı karanlıkları ayır: karartma geçişi penceresi ya da koyu zeminli kapanış kartı
    beklenen = []
    for k in kurgu.klipler:
        g = k["gecis"]
        if g.get("tip") == "karartma":
            beklenen.append((k["bas"] - g["sure"] / 2 - 0.05, k["bas"] + g["sure"] / 2 + 0.05))
    for L in kurgu.d.get("katmanlar", []):
        if L.get("tip") == "marka_karti":
            beklenen.append((L["bas"], L["son"] + 0.1))
    hata = [x for x in m["siyah"] if not any(a <= x <= b for a, b in beklenen)]
    kasit = len(m["siyah"]) - len(hata)
    satirlar.append("siyah kare: " + (", ".join(f"{x:.2f}" for x in hata) if hata else "yok")
                    + (f" ({kasit} kasıtlı karanlık: karartma geçişi / koyu kapanış)" if kasit else ""))
    return m, "\n".join(satirlar)
