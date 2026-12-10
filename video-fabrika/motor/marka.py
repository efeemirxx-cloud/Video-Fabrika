# -*- coding: utf-8 -*-
"""Marka içe alma: bir web sitesi klasöründen / logodan / çekimlerden marka.json çıkarır.

    vf.py marka-al <kaynak> [<kaynak> ...] --hedef <müşteri klasörü> [--uzerine]

Kaynak türleri
  • web sitesi klasörü (index.html, *.css, config.js / *.json): CSS renk değişkenleri (--red, --primary…),
    font-family'ler, logo dosyası, telefon / adres / saat / instagram, sayfa başlıkları ve açıklamalar
    (anlatım tonunu Claude'un yazması için '_kaynak_metinler'e konur)
  • logo görüntüsü (png/webp/jpg/svg değil): k-ortalamalar ile baskın renkler
  • video / fotoğraf: kareler üzerinden k-ortalamalar ile baskın canlı renkler

Var olan dolu alanlar korunur (--uzerine ile ezilir). Çıkan değerler "_oneriler" altında da listelenir.
"""
import glob
import json
import os
import re
import shutil

import numpy as np
from PIL import Image

from .temel import hex_rgb, oku_json, yaz_json

GORUNTU = (".png", ".jpg", ".jpeg", ".webp")
VIDEO = (".mp4", ".mov", ".m4v", ".webm")

# CSS değişken adı → marka rengi rolü (ilk eşleşen kazanır)
ROL_KELIME = [
    ("ana", ("primary", "brand", "red", "main", "ana", "accent-1")),
    ("ikincil", ("secondary", "accent", "yellow", "gold", "ikincil", "highlight")),
    ("koyu", ("darker", "dark", "ink", "koyu", "black")),
    ("acik", ("paper", "cream", "light-bg", "off-white", "bg", "acik", "white")),
]


def _hex(s):
    s = s.strip().lower()
    if len(s) == 4:
        s = "#" + "".join(c * 2 for c in s[1:])
    return s[:7]


def _doygunluk(h):
    r, g, b = [x / 255 for x in hex_rgb(h)]
    mx, mn = max(r, g, b), min(r, g, b)
    return 0 if mx == 0 else (mx - mn) / mx, mx


def css_renkleri(metin):
    deg = {}
    for ad, h in re.findall(r"--([\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\b", metin):
        deg.setdefault(ad.lower(), _hex(h))
    return deg


def renk_rolleri(degiskenler):
    """CSS değişkenlerinden ana/ikincil/koyu/acik seç."""
    roller = {}
    for rol, kelimeler in ROL_KELIME:
        for k in kelimeler:
            adaylar = [(ad, h) for ad, h in degiskenler.items() if k in ad and h not in roller.values()]
            if rol == "ana":  # en doygun, '-dark/-light/-bg' olmayan
                adaylar = [a for a in adaylar if not re.search(r"(dark|light|bg|soft)", a[0])] or adaylar
            if rol == "koyu" and adaylar:
                adaylar.sort(key=lambda a: _doygunluk(a[1])[1])  # en koyu
                renkli = [a for a in adaylar if _doygunluk(a[1])[0] > 0.4]
                adaylar = renkli or adaylar
            if adaylar:
                roller[rol] = adaylar[0][1]
                break
    return roller


def baskin_renkler(pikseller, k=6, tur=12):
    """Basit k-ortalamalar (numpy). pikseller: (N,3) → [(hex, oran, doygunluk)] orana göre."""
    X = pikseller.astype(np.float32)
    if len(X) > 40000:
        X = X[np.random.default_rng(1).choice(len(X), 40000, replace=False)]
    rng = np.random.default_rng(7)
    C = X[rng.choice(len(X), k, replace=False)]
    for _ in range(tur):
        d = ((X[:, None, :] - C[None]) ** 2).sum(-1)
        e = d.argmin(1)
        for j in range(k):
            if (e == j).any():
                C[j] = X[e == j].mean(0)
    oran = np.bincount(e, minlength=k) / len(X)
    out = []
    for j in np.argsort(-oran):
        h = "#%02x%02x%02x" % tuple(int(v) for v in C[j])
        out.append((h, round(float(oran[j]), 3), round(_doygunluk(h)[0], 2)))
    return out


def goruntu_paleti(yol):
    im = Image.open(yol).convert("RGBA")
    im.thumbnail((300, 300))
    a = np.asarray(im)
    p = a[a[..., 3] > 200][:, :3]
    return baskin_renkler(p) if len(p) > 50 else []


def video_paleti(yol, n=12):
    from .medya import probe, video_ornekle
    b = probe(yol)
    kareler, _ = video_ornekle(b, max(0.5, b["sure"] / n), en=120)
    return baskin_renkler(kareler.reshape(-1, 3), k=8)


def _site_metni(klasor):
    out = {"basliklar": [], "aciklamalar": [], "h1": []}
    for h in sorted(glob.glob(os.path.join(klasor, "*.html")))[:12]:
        s = open(h, encoding="utf-8", errors="ignore").read()
        out["basliklar"] += re.findall(r"<title>([^<]+)", s)[:1]
        out["aciklamalar"] += re.findall(r'<meta name="description" content="([^"]+)', s)[:1]
        out["h1"] += [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<h1[^>]*>(.*?)</h1>", s, re.S)[:1]]
    return out


def _iletisim(metin):
    d = {}
    m = re.search(r"(0\s?5\d\d\s?\d{3}\s?\d{2}\s?\d{2})", metin)
    if m:
        d["telefon"] = re.sub(r"\s+", " ", m.group(1))
    m = re.search(r"instagram\.com/([\w.]+)", metin)
    if m:
        d["instagram"] = "@" + m.group(1).strip("/")
    m = re.search(r'full\s*:\s*"([^"]+)"', metin) or re.search(r'"streetAddress"\s*:\s*"([^"]+)"', metin)
    if m:
        d["adres"] = m.group(1)
    m = re.search(r"(Her gün[^\"<]{0,30}\d\d[:.]\d\d\s*[–-]\s*\d\d[:.]\d\d)", metin)
    if m:
        d["saatler"] = m.group(1).strip()
    m = re.search(r'domain\s*:\s*"(https?://[^"]+)"', metin) or re.search(r'<link rel="canonical" href="(https?://[^/"]+)', metin)
    if m:
        d["web"] = m.group(1)
    return d


def site_al(klasor):
    css = "\n".join(open(f, encoding="utf-8", errors="ignore").read() for f in glob.glob(os.path.join(klasor, "**", "*.css"), recursive=True)
                    if "node_modules" not in f)
    js = "\n".join(open(f, encoding="utf-8", errors="ignore").read() for f in
                   glob.glob(os.path.join(klasor, "*.js")) + glob.glob(os.path.join(klasor, "*.html"))[:6])
    deg = css_renkleri(css)
    fontlar = []
    for f in re.findall(r"font-family\s*:\s*([^;}{]+)", css):
        ilk = f.split(",")[0].strip().strip("'\"")
        if ilk and not ilk.startswith("var(") and ilk not in fontlar and "awesome" not in ilk.lower() and ilk != "inherit":
            fontlar.append(ilk)
    for v in re.findall(r"--font-[\w-]+\s*:\s*([^;]+)", css):
        ilk = v.split(",")[0].strip().strip("'\"")
        if ilk and ilk not in fontlar:
            fontlar.insert(0, ilk)
    logo = None
    for desen in ("**/logo.*", "**/*logo*.*"):
        adaylar = [p for p in glob.glob(os.path.join(klasor, desen), recursive=True) if p.lower().endswith(GORUNTU)]
        if adaylar:
            logo = sorted(adaylar, key=len)[0]
            break
    return {"css_renkleri": deg, "roller": renk_rolleri(deg), "fontlar": fontlar, "logo": logo,
            "iletisim": _iletisim(js), "metinler": _site_metni(klasor)}


def al(kaynaklar, hedef, uzerine=False):
    os.makedirs(hedef, exist_ok=True)
    yol = os.path.join(hedef, "marka.json")
    m = oku_json(yol) if os.path.exists(yol) else {}
    oneriler = {}

    def koy(alan, deger):
        if deger in (None, "", [], {}):
            return
        if uzerine or not m.get(alan):
            m[alan] = deger

    for k in kaynaklar:
        if os.path.isdir(k):
            s = site_al(k)
            oneriler["site"] = {"renkler": s["roller"], "tum_css_renkleri": s["css_renkleri"], "fontlar": s["fontlar"]}
            renk = dict(m.get("renkler") or {})
            for rol, h in s["roller"].items():
                if uzerine or not renk.get(rol):
                    renk[rol] = h
            m["renkler"] = renk
            m["web_renkleri"] = s["roller"]
            for alan, deger in s["iletisim"].items():
                koy(alan, deger)
            if s["logo"]:
                ad = os.path.splitext(os.path.basename(s["logo"]))[0] + ".png"
                hedef_logo = os.path.join(hedef, ad)
                Image.open(s["logo"]).convert("RGBA").save(hedef_logo)  # webp → png (her yerde açılsın)
                koy("logo", ad)
                oneriler["logo_paleti"] = goruntu_paleti(hedef_logo)
            if s["fontlar"]:
                oneriler["web_fontlari"] = s["fontlar"]
            m["_kaynak_metinler"] = s["metinler"]
        elif k.lower().endswith(GORUNTU):
            oneriler.setdefault("goruntu_paletleri", {})[os.path.basename(k)] = goruntu_paleti(k)
        elif k.lower().endswith(VIDEO):
            oneriler.setdefault("video_paletleri", {})[os.path.basename(k)] = video_paleti(k)
    m.setdefault("anlatim", {
        "ton": "", "hitap": "siz|sen", "kisilik": [], "ornek_cumleler": [], "yasak": [], "cta": "",
        "_not": "Claude doldurur: _kaynak_metinler + müşteriyle konuşmadan. Konseptler kanca/altyazı/kapanış metinlerini buna göre yazar."})
    m.setdefault("yazi", {})
    m["_oneriler"] = oneriler
    yaz_json(yol, m)
    return m, yol
