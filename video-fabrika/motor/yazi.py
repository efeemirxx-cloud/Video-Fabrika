# -*- coding: utf-8 -*-
"""Yazı: font bulma ve metin 'sprite'ları (RGBA görüntü) üretme.

Font tanımı (stil dosyasında):
  {"aile": ["Montserrat-BlackItalic.ttf", "Nunito.ttf"], "agirlik": 900, "italik": 0.18,
   "renk": "#fff", "golge": {"renk": "marka.ana", "ofset": [6, 8], "yayilma": 0},
   "kontur": {"renk": "#000", "kalinlik": 0}, "aralik": 0.0, "buyuk": true}
Aile listesi sırayla aranır: önce fontlar/katalog.json'daki takma adlar ("Bozon Black Italic"),
sonra video-fabrika/fontlar (alt klasörler dahil) ve sistem font klasörlerindeki dosya adları.
Metnin harflerini (ş, ğ, İ, ı...) içermeyen font atlanır, listedeki sıradaki denenir.
Değişken fontlarda 'agirlik' wght eksenine uygulanır. 'golge' tek sözlük ya da liste olabilir.
"""
import json
import glob
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .temel import KOK, hex_rgb, renk_coz, tr_buyuk

_DIZINLER = [os.path.join(KOK, "fontlar")]
if sys.platform == "win32":
    _DIZINLER += [os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"),
                  os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
elif sys.platform == "darwin":
    _DIZINLER += ["/Library/Fonts", "/System/Library/Fonts", os.path.expanduser("~/Library/Fonts")]
else:
    _DIZINLER += ["/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts")]

_yol_onbellek = {}
_cmap_onbellek = {}
_katalog = None


def katalog():
    """fontlar/katalog.json → {takma ad (küçük harf): dosya adı}"""
    global _katalog
    if _katalog is None:
        _katalog = {}
        yol = os.path.join(KOK, "fontlar", "katalog.json")
        if os.path.exists(yol):
            with open(yol, encoding="utf-8") as fh:
                for f in json.load(fh).get("fontlar", []):
                    _katalog[f["ad"].lower()] = f["dosya"]
    return _katalog


def _freetype_harfler(yol):
    """fontTools'un okuyamadığı dosyalar (brotli'siz woff2) için: FreeType ile harf yoklaması.
    Eksik harf .notdef glifi olarak çizilir → o glifle karşılaştırılır."""
    try:
        f = ImageFont.truetype(yol, 40)
    except Exception:
        return None
    def iz(ch):
        m = f.getmask(ch)
        return (m.size, bytes(m))
    yok = iz("􏿽")
    return lambda ch: iz(ch) != yok


def kapsar(yol, metin):
    """Font dosyası metindeki tüm harfleri içeriyor mu? (boşluklar hariç)"""
    if not metin:
        return True
    if yol not in _cmap_onbellek:
        try:
            if yol.lower().endswith(".woff2"):
                import brotli  # noqa: F401  (yoksa FreeType yoklamasına düş)
            from fontTools.ttLib import TTFont
            _cmap_onbellek[yol] = set((TTFont(yol, fontNumber=0, lazy=True).getBestCmap() or {}).keys())
        except Exception:
            yokla = _freetype_harfler(yol)
            _cmap_onbellek[yol] = {"yokla": yokla, "bilinen": {}} if yokla else None
    cm = _cmap_onbellek[yol]
    if cm is None:
        return True
    if isinstance(cm, set):
        return all(ord(c) in cm for c in set(metin) if not c.isspace())
    b = cm["bilinen"]
    for c in set(metin):
        if c.isspace():
            continue
        if c not in b:
            b[c] = cm["yokla"](c)
        if not b[c]:
            return False
    return True


class Karma:
    """Aynı yazı tipinin alt küme dosyaları (ör. site fontu: latin + latin-ext woff2) tek font gibi.
    Her harf, onu içeren ilk dosyayla çizilir. ImageFont'un kullanılan arayüzü: getmetrics, getlength, getmask."""

    def __init__(self, fontlar, yollar):
        self.fontlar, self.yollar = fontlar, yollar

    def secici(self, ch):
        for f, y in zip(self.fontlar, self.yollar):
            if ch.isspace() or kapsar(y, ch):
                return f
        return self.fontlar[0]

    def parcalar(self, metin):
        out = []
        for ch in metin:
            f = self.secici(ch)
            if out and out[-1][0] is f:
                out[-1][1] += ch
            else:
                out.append([f, ch])
        return out

    def getmetrics(self):
        m = [f.getmetrics() for f in self.fontlar]
        return max(a for a, _ in m), max(d for _, d in m)

    def getlength(self, metin):
        return sum(f.getlength(p) for f, p in self.parcalar(metin))

    def getbbox(self, metin):
        return (0, 0, int(self.getlength(metin)), sum(self.getmetrics()))


_font_onbellek = {}
_sprite_onbellek = {}


def font_yolu(ad):
    if ad in _yol_onbellek:
        return _yol_onbellek[ad]
    yol = None
    ad = katalog().get(ad.lower(), ad)
    if isinstance(ad, list):  # alt küme dosyaları → ilk dosya (tam liste için _dosyalar)
        ad = ad[0]
    if os.path.isabs(ad) and os.path.exists(ad):
        yol = ad
    else:
        for d in _DIZINLER:
            if not d or not os.path.isdir(d):
                continue
            for aday in glob.glob(os.path.join(d, "**", "*"), recursive=True):
                if os.path.basename(aday).lower() == ad.lower():
                    yol = aday
                    break
            if yol:
                break
    _yol_onbellek[ad] = yol
    return yol


def _dosyalar(ad):
    """Aile adı → dosya yolu listesi. Katalogda 'dosya' liste olabilir (alt küme dosyaları → Karma font)."""
    d = katalog().get(ad.lower(), ad)
    if isinstance(d, list):
        yollar = [font_yolu(x) for x in d]
        return yollar if all(yollar) else None
    y = font_yolu(ad)
    return [y] if y else None


def _agirlik_uygula(f, agirlik):
    try:
        eksen = f.get_variation_axes()
        if eksen:
            degerler = []
            for e in eksen:
                ad_ = e.get("name", b"")
                ad_ = ad_.decode("latin-1", "ignore") if isinstance(ad_, bytes) else str(ad_)
                if ad_.lower().startswith("weight") or len(eksen) == 1:
                    degerler.append(max(e["minimum"], min(e["maximum"], agirlik)))
                else:
                    degerler.append(e.get("default", e["minimum"]))
            f.set_variation_by_axes(degerler)
    except Exception:
        pass
    return f


def font(spec, boyut, metin=None):
    """spec: font tanımı (sözlük) → (ImageFont ya da Karma, sahte_italik_gerekli_mi).
    metin verilirse onun harflerini kapsamayan aileler atlanır (Karma'da dosyaların birleşimi sayılır)."""
    aileler = spec.get("aile", ["Nunito.ttf"])
    if isinstance(aileler, str):
        aileler = [aileler]
    agirlik = spec.get("agirlik", 700)
    yollar = None
    for ad in aileler + ["Nunito.ttf", "arial.ttf"]:
        ys = _dosyalar(ad)
        if not ys:
            continue
        if len(ys) == 1:
            ok = kapsar(ys[0], metin)
        else:
            ok = all(any(c.isspace() or kapsar(y, c) for y in ys) for c in set(metin or ""))
        if ok:
            yollar = ys
            break
    anahtar = (tuple(yollar or ()), int(boyut), agirlik)
    if anahtar in _font_onbellek:
        return _font_onbellek[anahtar]
    if not yollar:
        f = ImageFont.load_default()
        _font_onbellek[anahtar] = (f, False)
        return _font_onbellek[anahtar]
    fl = [_agirlik_uygula(ImageFont.truetype(y, int(boyut)), agirlik) for y in yollar]
    f = fl[0] if len(fl) == 1 else Karma(fl, yollar)
    dosya = os.path.basename(yollar[0]).lower()
    gercek_italik = any(k in dosya for k in ("italic", "oblique")) or dosya.endswith(("i.ttf", "bi.ttf", "z.ttf"))
    _font_onbellek[anahtar] = (f, not gercek_italik)
    return _font_onbellek[anahtar]


def _yaz(d, x, y, metin, f, renk, aralik_px, kontur=0, kontur_renk=None):
    if isinstance(f, Karma):
        if aralik_px == 0:
            for ff, p in f.parcalar(metin):
                d.text((x, y), p, font=ff, fill=renk, stroke_width=kontur, stroke_fill=kontur_renk)
                x += ff.getlength(p)
            return
        for ch in metin:
            ff = f.secici(ch)
            d.text((x, y), ch, font=ff, fill=renk, stroke_width=kontur, stroke_fill=kontur_renk)
            x += ff.getlength(ch) + aralik_px
        return
    if aralik_px == 0:
        d.text((x, y), metin, font=f, fill=renk, stroke_width=kontur, stroke_fill=kontur_renk)
        return
    for ch in metin:
        d.text((x, y), ch, font=f, fill=renk, stroke_width=kontur, stroke_fill=kontur_renk)
        x += f.getlength(ch) + aralik_px


def _genislik(metin, f, aralik_px):
    if aralik_px == 0:
        return f.getlength(metin)
    return sum(f.getlength(c) for c in metin) + aralik_px * max(0, len(metin) - 1)


def sprite(metin, spec, boyut, marka=None, renk=None):
    """Tek satır metni RGBA görüntüye çiz. Gölge, kontur, sahte italik, harf aralığı uygulanır."""
    if spec.get("buyuk"):
        metin = tr_buyuk(metin)
    anahtar = (metin, repr(sorted(spec.items())), int(boyut), repr(marka and marka.get("renkler")), renk)
    if anahtar in _sprite_onbellek:
        return _sprite_onbellek[anahtar]
    f, sahte_italik = font(spec, boyut, metin)
    aralik_px = spec.get("aralik", 0.0) * boyut
    asc, desc = f.getmetrics()
    kontur = spec.get("kontur") or {}
    kk = int(kontur.get("kalinlik", 0) * boyut / 100)
    golgeler = spec.get("golge") or []
    if isinstance(golgeler, dict):
        golgeler = [golgeler]
    golgeler = [g for g in golgeler if g.get("renk")]
    ofs = [(int(g.get("ofset", [0, 0])[0] * boyut / 100), int(g.get("ofset", [0, 0])[1] * boyut / 100),
            int(g.get("yayilma", 0) * boyut / 100)) for g in golgeler] or [(0, 0, 0)]
    sol, ust = max(0, -min(o[0] for o in ofs)), max(0, -min(o[1] for o in ofs))
    sag, alt = max(0, max(o[0] for o in ofs)), max(0, max(o[1] for o in ofs))
    yay = max(o[2] for o in ofs)
    pay = kk + yay * 2 + 4
    w = int(_genislik(metin, f, aralik_px)) + pay * 2 + sol + sag
    h = asc + desc + pay * 2 + ust + alt
    italik = spec.get("italik", 0.0) if sahte_italik else 0.0
    ek = int(abs(italik) * h) + 2
    im = Image.new("RGBA", (w + ek, h), (0, 0, 0, 0))
    ox, oy = pay + sol, pay + ust
    for golge, (gx, gy, gyay) in reversed(list(zip(golgeler, ofs))):  # en uzak gölge en altta
        gr = hex_rgb(renk_coz(golge["renk"], marka, "#000000"))
        ga = int(255 * golge.get("opaklik", 1.0))
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))
        _yaz(ImageDraw.Draw(g), ox + gx, oy + gy, metin, f, gr + (ga,), aralik_px, kk, gr + (ga,))
        if gyay:
            g = g.filter(ImageFilter.GaussianBlur(gyay))
        im = Image.alpha_composite(im, g)
    if spec.get("parilti"):  # metnin etrafında yumuşak hale
        pr = hex_rgb(renk_coz(spec["parilti"].get("renk", "#ffffff"), marka))
        p = Image.new("RGBA", im.size, (0, 0, 0, 0))
        _yaz(ImageDraw.Draw(p), ox, oy, metin, f, pr + (int(255 * spec["parilti"].get("opaklik", 0.5)),), aralik_px, kk + 2, pr + (120,))
        p = p.filter(ImageFilter.GaussianBlur(max(2, boyut * spec["parilti"].get("yaricap", 0.08))))
        im = Image.alpha_composite(p, im)
    rk = hex_rgb(renk_coz(renk or spec.get("renk", "#ffffff"), marka))
    kr = hex_rgb(renk_coz(kontur.get("renk", "#000000"), marka))
    d = ImageDraw.Draw(im)
    _yaz(d, ox, oy, metin, f, rk + (255,), aralik_px, kk, kr + (255,) if kk else None)
    if italik:
        k = italik
        im = im.transform(im.size, Image.AFFINE, (1, k, -k * h, 0, 1, 0), resample=Image.BICUBIC)
    bbox = im.getbbox()
    if bbox:
        im = im.crop((max(0, bbox[0] - 2), 0, min(im.width, bbox[2] + 2), im.height))
    # taban çizgisi bilgisi: görüntünün üstünden yazı üst hizasına mesafe
    im.info["ust"] = oy
    im.info["yazi_yuk"] = asc + desc
    _sprite_onbellek[anahtar] = im
    return im


def olcekli(sp, s):
    if abs(s - 1) < 0.01:
        return sp
    w, h = max(1, int(sp.width * s)), max(1, int(sp.height * s))
    return sp.resize((w, h), Image.BICUBIC if s > 1 else Image.LANCZOS)


def opak(sp, a):
    """Sprite saydamlığını a (0..1) ile çarp."""
    if a >= 0.999:
        return sp
    if a <= 0.001:
        return None
    sp = sp.copy()
    al = sp.getchannel("A").point(lambda v: int(v * a))
    sp.putalpha(al)
    return sp


def yapistir(im, sp, merkez_x, merkez_y, olcek=1.0, a=1.0, hiza="orta"):
    """Sprite'ı tuvale (PIL RGB/RGBA) yerleştir. merkez: piksel."""
    if sp is None:
        return
    sp = olcekli(sp, olcek)
    sp = opak(sp, a)
    if sp is None:
        return
    if hiza == "sol":
        x = int(merkez_x)
    elif hiza == "sag":
        x = int(merkez_x - sp.width)
    else:
        x = int(merkez_x - sp.width / 2)
    y = int(merkez_y - sp.height / 2)
    im.paste(sp, (x, y), sp)


def sar(metin, spec, boyut, maks_en):
    """Metni maks_en pikselde satırlara böl."""
    f, _ = font(spec, boyut, tr_buyuk(metin) if spec.get("buyuk") else metin)
    aralik_px = spec.get("aralik", 0.0) * boyut
    if spec.get("buyuk"):
        metin = tr_buyuk(metin)
    satirlar, simdiki = [], ""
    for kelime in metin.split():
        deneme = (simdiki + " " + kelime).strip()
        if _genislik(deneme, f, aralik_px) <= maks_en or not simdiki:
            simdiki = deneme
        else:
            satirlar.append(simdiki)
            simdiki = kelime
    if simdiki:
        satirlar.append(simdiki)
    return satirlar
