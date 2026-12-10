# -*- coding: utf-8 -*-
"""Grafik katmanları: yazılar, etiketler, alt bant, bilgi kartı, arka plan efekti, marka kartı, logo.

Her katman kurgu.json'daki bir sözlükten kurulur: {"tip": ..., "bas": sn, "son": sn, ...}.
ciz(im, t) → im  (im: PIL RGB tuval; t: çıktı zamanı, sn). Liste sırasıyla çizilir: önce arka plan efektleri.

Yeni katman eklemek: Katman'dan türet, ciz() yaz, KATMANLAR sözlüğüne ekle.
Tüm ölçüler 1080 piksel genişliğe göre yazılır; önizlemede otomatik ölçeklenir (self.k).
"""
import math
import re
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from . import yazi as Y
from .gecis import _leke_maske
from .temel import (aralik, coz_yol, ease_back, ease_in_out, ease_out, ease_out_expo, hex_rgb,
                    renk_coz, sinirla, tr_buyuk)


class Baglam:
    def __init__(self, W, H, fps, stil, marka, taban):
        self.W, self.H, self.fps = W, H, fps
        self.k = W / 1080.0
        self.stil = stil or {}
        self.marka = marka or {}
        self.taban = taban  # göreli yollar için

    def font_spec(self, rol, ek=None):
        spec = dict(self.stil.get("yazi", {}).get(rol) or self.stil.get("yazi", {}).get("govde") or {})
        # markanın kendi font tercihi stili ezer: marka.json → "yazi": {"baslik": {"aile": [...]}, "*": {...}}
        my = (self.marka or {}).get("yazi", {})
        for anahtar in ("*", rol):
            if my.get(anahtar):
                spec.update(my[anahtar])
        if ek:
            spec.update(ek)
        return spec

    def renk(self, deger, varsayilan="#ffffff"):
        return renk_coz(deger, self.marka, varsayilan)


class Katman:
    def __init__(self, d, ctx):
        self.d = d
        self.c = ctx
        self.k = ctx.k
        self.bas = float(d.get("bas", 0))
        self.son = float(d.get("son", self.bas + 2))

    def aktif(self, t):
        return self.bas <= t < self.son

    def giris_cikis(self, t, giris=0.35, cikis=0.25):
        """(giriş ilerlemesi 0..1, çıkış 0..1 [1=tam görünür])"""
        gi = aralik(t, self.bas, self.bas + giris) if giris > 0 else 1.0
        ci = 1 - aralik(t, self.son - cikis, self.son) if cikis > 0 else 1.0
        return gi, ci

    def ciz(self, im, t):
        return im


# ------------------------------------------------------------------ animasyonlu tek yazı
def _anim_durum(anim, t_ic, sure, ci):
    """Giriş animasyonu → (ölçek, dy, alfa)."""
    u = sinirla(t_ic / sure) if sure > 0 else 1.0
    if anim == "pop":
        s = 0.55 + 0.45 * ease_back(u, 2.2)
        return s, 0, min(1, u * 4) * ci
    if anim == "dusus":
        return 1.0, -70 * (1 - ease_out(u)), min(1, u * 3) * ci
    if anim == "kay":
        return 1.0, 50 * (1 - ease_out(u)), ease_out(u) * ci
    if anim == "zarif":
        return 1.06 - 0.06 * ease_out(u), 0, ease_in_out(u) * ci
    if anim == "zoom":
        return 1.0 + 0.6 * (1 - ease_out_expo(u)), 0, min(1, u * 3) * ci
    return 1.0, 0, ease_in_out(u) * ci  # fade


class Yazi(Katman):
    """{"tip":"yazi","metin":"...","konum":[0.5,0.3],"rol":"baslik","boyut":120,"anim":"pop",
        "anim_sure":0.35,"cikis":"fade","hiza":"orta","renk":null,"maks_en":0.86}"""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        self.spec = ctx.font_spec(d.get("rol", "baslik"), d.get("font"))
        self.boyut = d.get("boyut", self.spec.get("boyut", 110)) * self.k
        maks = d.get("maks_en", 0.86) * ctx.W
        metin = d.get("metin", "")
        self.satirlar = []
        for parca in metin.split("\n"):
            self.satirlar += Y.sar(parca, self.spec, self.boyut, maks)
        self.spritelar = [Y.sprite(s, dict(self.spec, buyuk=False), self.boyut, ctx.marka, d.get("renk")) for s in self.satirlar]

    def ciz(self, im, t):
        d = self.d
        anim = d.get("anim", "pop")
        sure = d.get("anim_sure", 0.35 if anim in ("pop", "zoom") else 0.5 if anim != "zarif" else 1.0)
        _, ci = self.giris_cikis(t, 0, d.get("cikis_sure", 0.25) if d.get("cikis", "fade") != "yok" else 0)
        cx, cy = d.get("konum", [0.5, 0.3])
        cx, cy = cx * self.c.W, cy * self.c.H
        sat_y = self.boyut * d.get("satir_araligi", 1.08)
        y0 = cy - sat_y * (len(self.spritelar) - 1) / 2
        hiza = d.get("hiza", "orta")
        gecikme = d.get("satir_gecikme", 0.12)
        for i, sp in enumerate(self.spritelar):
            t_ic = t - self.bas - i * gecikme
            if t_ic < 0:
                continue
            if anim in ("daktilo", "kelime"):
                self._parcali(im, i, t_ic, cx, y0 + i * sat_y, ci, hiza)
                continue
            s, dy, a = _anim_durum(anim, t_ic, sure, ci)
            Y.yapistir(im, sp, cx, y0 + i * sat_y + dy * self.k, s, a, hiza)
        return im

    def _parcali(self, im, i, t_ic, cx, cy, ci, hiza):
        metin = self.satirlar[i]
        hiz = self.d.get("hiz", 18 if self.d.get("anim") == "daktilo" else 4)  # karakter/sn ya da kelime/sn
        if self.d.get("anim") == "daktilo":
            n = int(t_ic * hiz)
            parca = metin[:n]
        else:
            k = metin.split()
            parca = " ".join(k[:int(t_ic * hiz) + 1])
        if not parca:
            return
        tam = self.spritelar[i]
        sp = Y.sprite(parca, dict(self.spec, buyuk=False), self.boyut, self.c.marka, self.d.get("renk"))
        # tam metnin genişliğine göre sol kenara sabitle (yazarken kayma olmasın)
        sol = cx - tam.width / 2 if hiza == "orta" else cx if hiza == "sol" else cx - tam.width
        Y.yapistir(im, sp, sol, cy, 1.0, ci, "sol")


# ------------------------------------------------------------------ yığın başlık (BİR / ŞEHİR / EFSANESİ)
def parilti_sprite(boy, renk=(255, 255, 255)):
    n = int(boy)
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = n / 2
    for (w, h) in ((n * 0.5, n * 0.035), (n * 0.035, n * 0.28)):
        d.ellipse([c - w, c - h, c + w, c + h], fill=renk + (255,))
    g = im.filter(ImageFilter.GaussianBlur(n * 0.03))
    d2 = ImageDraw.Draw(g)
    d2.ellipse([c - n * 0.05, c - n * 0.05, c + n * 0.05, c + n * 0.05], fill=renk + (255,))
    return Image.alpha_composite(g, im)


class YaziYigin(Katman):
    """Satırlar vuruşlarda tek tek patlayarak eklenir.
    {"tip":"yazi_yigin","satirlar":["BİR","ŞEHİR","EFSANESİ"],"zamanlar":[19.6,20.2,21.0],
     "konum":[0.5,0.32],"boyut":150,"rol":"baslik","parilti":true,"cikis_sure":0.2}"""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        self.spec = ctx.font_spec(d.get("rol", "baslik"), d.get("font"))
        self.boyut = d.get("boyut", self.spec.get("boyut", 150)) * self.k
        self.sp = [Y.sprite(s, self.spec, self.boyut, ctx.marka, d.get("renk")) for s in d.get("satirlar", [])]
        maks = d.get("maks_en", 0.9) * ctx.W  # taşan satır ekrana sığacak kadar küçülür
        self.sp = [Y.olcekli(sp, maks / sp.width) if sp.width > maks else sp for sp in self.sp]
        zs = d.get("zamanlar") or [self.bas + i * 0.5 for i in range(len(self.sp))]
        self.z = [float(z) for z in zs]
        self.parilti = parilti_sprite(self.boyut * 1.6, hex_rgb(ctx.renk(d.get("parilti_renk", "#ffffff")))) if d.get("parilti", True) else None

    def ciz(self, im, t):
        d = self.d
        _, ci = self.giris_cikis(t, 0, d.get("cikis_sure", 0.2))
        cx, cy = d.get("konum", [0.5, 0.32])
        cx, cy = cx * self.c.W, cy * self.c.H
        sat_y = self.boyut * d.get("satir_araligi", 0.98)
        for i, sp in enumerate(self.sp):
            t_ic = t - self.z[i]
            if t_ic < 0:
                continue
            u = sinirla(t_ic / d.get("anim_sure", 0.32))
            s0 = d.get("baslangic_olcek", 0.4)
            s = s0 + (1 - s0) * ease_back(u, d.get("geri_tepme", 2.6))
            a = min(1.0, u * 5) * ci
            y = cy + i * sat_y
            Y.yapistir(im, sp, cx, y, s, a)
            # yeni satıra parıltı (sağ kenarda, 0.45 sn)
            if self.parilti is not None and t_ic < 0.45:
                v = t_ic / 0.45
                ps = math.sin(math.pi * v) * 0.9
                px = cx + sp.width * 0.5 * (0.2 + 0.8 * v) * (1 if i % 2 == 0 else -1)
                Y.yapistir(im, self.parilti, px, y + sp.height * 0.05, max(0.05, ps), ps * ci)
        return im


# ------------------------------------------------------------------ etiket (ürün adı + fiyat)
def hap(metin_sp, dolgu_renk, yatay=36, dikey=18, yaricap=None):
    w, h = metin_sp.width + yatay * 2, metin_sp.height + dikey * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = h // 2 if yaricap is None else yaricap
    d.rounded_rectangle([0, 0, w - 1, h - 1], r, fill=dolgu_renk)
    im.paste(metin_sp, (yatay, dikey), metin_sp)
    return im


class Etiket(Katman):
    """{"tip":"etiket","metin":"Kuru Fasulye","ek":"120 ₺","konum":[0.5,0.78],"hiza":"orta"}"""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        k = self.k
        es = ctx.stil.get("etiket", {})
        spec = ctx.font_spec("etiket")
        boy = d.get("boyut", spec.get("boyut", 64)) * k
        sp = Y.sprite(d.get("metin", ""), spec, boy, ctx.marka, es.get("yazi_renk"))
        dolgu = hex_rgb(ctx.renk(d.get("dolgu", es.get("dolgu", "marka.ana")))) + (int(255 * es.get("opaklik", 1.0)),)
        self.ana = hap(sp, dolgu, int(34 * k), int(14 * k), int(es.get("yaricap", 999) * k) if es.get("yaricap") is not None else None)
        self.ek = None
        if d.get("ek"):
            spec2 = ctx.font_spec("etiket_ek") if ctx.stil.get("yazi", {}).get("etiket_ek") else spec
            sp2 = Y.sprite(d["ek"], spec2, boy * 0.9, ctx.marka, es.get("ek_yazi_renk", es.get("yazi_renk")))
            dolgu2 = hex_rgb(ctx.renk(es.get("ek_dolgu", "marka.ikincil"))) + (255,)
            self.ek = hap(sp2, dolgu2, int(28 * k), int(12 * k), int(es.get("yaricap", 999) * k) if es.get("yaricap") is not None else None)

    def ciz(self, im, t):
        d = self.d
        anim = self.c.stil.get("etiket", {}).get("anim", "pop")
        _, ci = self.giris_cikis(t, 0, 0.2)
        cx, cy = d.get("konum", [0.5, 0.78])
        cx, cy = cx * self.c.W, cy * self.c.H
        s, dy, a = _anim_durum(anim, t - self.bas, 0.4 if anim == "pop" else 0.6, ci)
        hiza = d.get("hiza", "orta")
        Y.yapistir(im, self.ana, cx, cy + dy * self.k, s, a, hiza)
        if self.ek is not None:
            s2, dy2, a2 = _anim_durum(anim, t - self.bas - 0.18, 0.4 if anim == "pop" else 0.6, ci)
            if t - self.bas >= 0.18:
                ex = cx if hiza == "orta" else cx + (self.ana.width * 0.5 if hiza == "sol" else -self.ana.width * 0.5)
                Y.yapistir(im, self.ek, ex + (self.ek.width * 0.25 if hiza == "orta" else 0), cy + self.ana.height * 0.95 + dy2 * self.k, s2, a2, hiza)
        return im


# ------------------------------------------------------------------ alt bant (lower third)
class AltBant(Katman):
    """{"tip":"alt_bant","baslik":"Örnek Lokanta","alt":"1987'den beri","konum":[0.08,0.8]}"""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        k = self.k
        self.sp1 = Y.sprite(d.get("baslik", ""), ctx.font_spec("alt_bant_baslik", {}) if ctx.stil.get("yazi", {}).get("alt_bant_baslik") else ctx.font_spec("govde"), d.get("boyut", 70) * k, ctx.marka)
        self.sp2 = Y.sprite(d.get("alt", ""), ctx.font_spec("kucuk"), d.get("boyut", 70) * 0.55 * k, ctx.marka) if d.get("alt") else None
        self.renk = hex_rgb(ctx.renk(ctx.stil.get("alt_bant", {}).get("cizgi", "marka.ana")))

    def ciz(self, im, t):
        d = self.d
        k = self.k
        x, y = d.get("konum", [0.08, 0.8])
        x, y = x * self.c.W, y * self.c.H
        _, ci = self.giris_cikis(t, 0, 0.3)
        t_ic = t - self.bas
        # çizgi: soldan büyür
        u = ease_out(t_ic / 0.45)
        cw = int((max(self.sp1.width, self.sp2.width if self.sp2 else 0) + 30 * k) * u)
        if cw > 2 and ci > 0:
            ov = Image.new("RGBA", (cw, max(2, int(8 * k))), self.renk + (int(255 * ci),))
            im.paste(ov, (int(x), int(y + self.sp1.height * 0.55)), ov)
        s, dy, a = _anim_durum("kay", t_ic - 0.15, 0.5, ci)
        if t_ic > 0.15:
            Y.yapistir(im, self.sp1, x, y + dy * k * 0.6, 1.0, a, "sol")
        if self.sp2 is not None and t_ic > 0.3:
            s, dy, a = _anim_durum("kay", t_ic - 0.3, 0.5, ci)
            Y.yapistir(im, self.sp2, x, y + self.sp1.height * 0.55 + self.sp2.height * 0.75 + dy * k * 0.6, 1.0, a, "sol")
        return im


# ------------------------------------------------------------------ bilgi kartı (adres / saat / telefon)
def ikon(tur, boy, renk):
    n = int(boy)
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = renk + (255,)
    w = max(2, n // 10)
    if tur == "konum":
        d.ellipse([n * .2, n * .05, n * .8, n * .65], fill=c)
        d.polygon([(n * .26, n * .45), (n * .74, n * .45), (n * .5, n * .95)], fill=c)
        d.ellipse([n * .38, n * .2, n * .62, n * .44], fill=(0, 0, 0, 0))
    elif tur == "saat":
        d.ellipse([n * .08, n * .08, n * .92, n * .92], outline=c, width=w)
        d.line([(n * .5, n * .5), (n * .5, n * .25)], fill=c, width=w)
        d.line([(n * .5, n * .5), (n * .7, n * .58)], fill=c, width=w)
    elif tur == "telefon":
        d.rounded_rectangle([n * .28, n * .05, n * .72, n * .95], n // 8, outline=c, width=w)
        d.line([(n * .42, n * .82), (n * .58, n * .82)], fill=c, width=w)
    elif tur == "instagram":
        d.rounded_rectangle([n * .08, n * .08, n * .92, n * .92], n // 4, outline=c, width=w)
        d.ellipse([n * .3, n * .3, n * .7, n * .7], outline=c, width=w)
        d.ellipse([n * .7, n * .18, n * .8, n * .28], fill=c)
    else:  # nokta
        d.ellipse([n * .3, n * .3, n * .7, n * .7], fill=c)
    return im


class Bilgi(Katman):
    """{"tip":"bilgi","satirlar":[["konum","Kadıköy, İstanbul"],["saat","11:00 – 22:00"]],"konum":[0.5,0.7]}
    Boş metinli satırlar atlanır. 'marka' anahtarlarıyla otomatik doldurulabilir: "marka_alanlari": true"""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        k = self.k
        sat = list(d.get("satirlar", []))
        if d.get("marka_alanlari"):
            m = ctx.marka
            for tur, alan in (("konum", "adres"), ("saat", "saatler"), ("telefon", "telefon"), ("instagram", "instagram")):
                if m.get(alan):
                    sat.append([tur, m[alan]])
        spec = ctx.font_spec("bilgi") if ctx.stil.get("yazi", {}).get("bilgi") else ctx.font_spec("govde")
        boy = d.get("boyut", 52) * k
        ir = hex_rgb(ctx.renk(ctx.stil.get("bilgi", {}).get("ikon", "marka.ana")))
        self.ogeler = []
        maks = d.get("maks_en", 0.8) * ctx.W - boy * 1.6
        for tur, metin in sat:
            if not metin:
                continue
            satirlar = [Y.sprite(x, dict(spec, buyuk=False), boy, ctx.marka) for x in Y.sar(metin, spec, boy, maks)]
            if len(satirlar) == 1:
                sp = satirlar[0]
            else:  # uzun metin (adres): satırlara böl, sola hizalı tek sprite
                aralik_y = int(satirlar[0].height * 0.78)
                sp = Image.new("RGBA", (max(x.width for x in satirlar), aralik_y * (len(satirlar) - 1) + satirlar[-1].height), (0, 0, 0, 0))
                for j, x in enumerate(satirlar):
                    sp.alpha_composite(x, (0, j * aralik_y))
            self.ogeler.append((ikon(tur, boy * 0.95, ir), sp))

    def ciz(self, im, t):
        if not self.ogeler:
            return im
        d = self.d
        k = self.k
        x, y = d.get("konum", [0.5, 0.72])
        x, y = x * self.c.W, y * self.c.H
        _, ci = self.giris_cikis(t, 0, 0.3)
        bosluk = min(sp.height for _, sp in self.ogeler) * 0.32
        yuks = [sp.height for _, sp in self.ogeler]
        toplam = sum(yuks) + bosluk * (len(yuks) - 1)
        genis = max(ik.width + 24 * k + sp.width for ik, sp in self.ogeler)
        sol = x - genis / 2 if d.get("hiza", "orta") == "orta" else x
        yb = y - toplam / 2
        for i, (ik, sp) in enumerate(self.ogeler):
            merkez = yb + sp.height / 2
            yb += sp.height + bosluk
            t_ic = t - self.bas - i * 0.15
            if t_ic < 0:
                continue
            _, dy, a = _anim_durum("kay", t_ic, 0.5, ci)
            yy = merkez + dy * k * 0.5
            Y.yapistir(im, ik, sol + ik.width / 2, yy, 1.0, a)
            Y.yapistir(im, sp, sol + ik.width + 24 * k, yy, 1.0, a, "sol")
        return im


# ------------------------------------------------------------------ arka plan efekti (bulanıklaştır + renklendir)
def bulaniklastir(arr, px):
    if px < 1:
        return arr
    h, w = arr.shape[:2]
    k = 4
    im = Image.fromarray(arr).resize((w // k, h // k), Image.BILINEAR).filter(ImageFilter.GaussianBlur(px / k))
    return np.asarray(im.resize((w, h), Image.BILINEAR))


class ArkaEfekt(Katman):
    """{"tip":"arka_efekt","bulanik":28,"renk":"marka.ana","opaklik":0.45,"karart":0.0,"gecis":0.6,
        "renk_gecikme":0.25,"renk_gecis":0.9}
    Bulanıklık 'gecis' sürede, renk boyaması 'renk_gecikme' sonra başlayıp 'renk_gecis' sürede dolar
    (referans: bulanıklık 0,7 sn, kırmızı boyama 0,25 sn sonra 0,9 sn'de)."""

    def ciz(self, im, t):
        d = self.d
        g = d.get("gecis", 0.5)
        a = ease_in_out(aralik(t, self.bas, self.bas + g))
        rb = self.bas + d.get("renk_gecikme", 0.0)
        ar = ease_in_out(aralik(t, rb, rb + d.get("renk_gecis", g)))
        if d.get("cikis", False):
            c_ = 1 - ease_in_out(aralik(t, self.son - g, self.son))
            a *= c_
            ar *= c_
        if a <= 0 and ar <= 0:
            return im
        arr = np.asarray(im)
        if d.get("bulanik") and a > 0:
            arr = bulaniklastir(arr, d["bulanik"] * self.k * a)
        f = arr.astype(np.float32)
        if d.get("karart"):
            f *= 1 - d["karart"] * a
        if d.get("renk") and ar > 0:
            c = np.array(hex_rgb(self.c.renk(d["renk"])), np.float32)
            o = d.get("opaklik", 0.4) * ar
            f = f * (1 - o) + c * o
        return Image.fromarray(f.clip(0, 255).astype(np.uint8))


class GolgeBant(Katman):
    """Yazının okunması için yumuşak kenarlı koyu bant (scrim).
    {"tip":"golge_bant","merkez":0.32,"yukseklik":0.3,"guc":0.55,"gecis":0.6}"""

    _onb = {}

    def ciz(self, im, t):
        d = self.d
        g = d.get("gecis", 0.6)
        a = ease_in_out(aralik(t, self.bas, self.bas + g)) * (1 - ease_in_out(aralik(t, self.son - g, self.son)))
        if a <= 0:
            return im
        H = self.c.H
        anahtar = (H, d.get("merkez", 0.32), d.get("yukseklik", 0.3))
        if anahtar not in self._onb:
            y = np.linspace(0, 1, H)
            m = np.exp(-0.5 * ((y - anahtar[1]) / (anahtar[2] / 2.4)) ** 2)
            self._onb[anahtar] = m[:, None, None].astype(np.float32)
        m = self._onb[anahtar] * d.get("guc", 0.55) * a
        arr = np.asarray(im).astype(np.float32) * (1 - m)
        return Image.fromarray(arr.astype(np.uint8))


class AltKarartma(Katman):
    """Altyazı arkası hafif siyah: ekranın altında doğrusal siyah degrade (CapCut'ta siyah görsel + 'Böl' maskesi, yumuşatma 1.0).
    Değerler markanın animasyon altyazısından (marka.json › animasyon_altyazi.alt_karartma) gelir; katmanda ezilebilir:
    {"tip":"alt_karartma","bas":0,"son":21.7,"bas_y":0.635,"alt_opaklik":0.85,"giris":0.5,"cikis":0.5}
    opaklık(y) = alt_opaklik · max(0, (y − bas_y) / (1 − bas_y))  (y: 0 üst, 1 alt)"""

    _onb = {}

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        a = ((ctx.marka or {}).get("animasyon_altyazi") or {}).get("alt_karartma") or {}
        self.bas_y = float(d.get("bas_y", a.get("bas_y", 0.6)))
        self.alt = float(d.get("alt_opaklik", a.get("alt_opaklik", 0.7)))
        self.giris = float(d.get("giris", a.get("giris_sn", 0.5)))
        self.cikis = float(d.get("cikis", a.get("cikis_sn", 0.5)))
        self.renk = np.array(hex_rgb(ctx.renk(d.get("renk", a.get("renk", "#000000")))), np.float32)

    def ciz(self, im, t):
        if not self.aktif(t):
            return im
        g = aralik(t, self.bas, self.bas + self.giris) if self.giris > 0 else 1.0
        c = 1 - aralik(t, self.son - self.cikis, self.son) if self.cikis > 0 else 1.0
        k = g * c
        if k <= 0:
            return im
        H = self.c.H
        anahtar = (H, self.bas_y, self.alt)
        if anahtar not in self._onb:
            y = np.linspace(0, 1, H)
            self._onb[anahtar] = (np.clip((y - self.bas_y) / max(1e-6, 1 - self.bas_y), 0, 1) * self.alt)[:, None, None].astype(np.float32)
        m = self._onb[anahtar] * k
        arr = np.asarray(im).astype(np.float32)
        return Image.fromarray((arr * (1 - m) + self.renk * m).clip(0, 255).astype(np.uint8))


# ------------------------------------------------------------------ marka kartı (kapanış)
class MarkaKarti(Katman):
    """Kapanış kartı. varyant:
       "kayan_bant": düz marka rengi + kayan '= MARKA ADI' bandı (sokak afişi)
       "merkez":     koyu zemin, ortada isim/logo zarifçe belirir, ince çizgi, slogan, iletişim
    {"tip":"marka_karti","bas":21.6,"son":24,"varyant":"kayan_bant","giris":"boya","giris_sure":0.6}"""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        k = self.k
        m = ctx.marka
        ks = ctx.stil.get("kapanis", {})
        self.v = d.get("varyant", ks.get("varyant", "kayan_bant"))
        self.zemin = hex_rgb(ctx.renk(d.get("zemin", ks.get("zemin", "marka.ana"))))
        self.giris = d.get("giris", ks.get("giris", "boya"))
        self.giris_sure = d.get("giris_sure", ks.get("giris_sure", 0.6))
        ad = d.get("metin", m.get("ad", ""))
        self.logo = None
        lp = d.get("logo")
        if not lp and m.get("logolar"):  # {"acik_zemin": ..., "koyu_zemin": ...} → kart zeminine göre
            parlak = sum(self.zemin) / 3 > 140
            lp = m["logolar"].get("acik_zemin" if parlak else "koyu_zemin")
        lp = lp or m.get("logo")
        if lp:
            lp = coz_yol(lp, m.get("_klasor", ctx.taban))
            if lp and os.path.exists(lp):
                lg = Image.open(lp).convert("RGBA")
                le = d.get("logo_en", ctx.stil.get("kapanis", {}).get("logo_en", 520))
                lg.thumbnail((int(le * k), int(le * k)))
                self.logo = lg
        if self.v == "kayan_bant":
            spec = ctx.font_spec("bant")
            boy = d.get("boyut", spec.get("boyut", 92)) * k
            isaret = Y.sprite(ks.get("isaret", "="), dict(spec, golge=None, agirlik=900), boy * ks.get("isaret_olcek", 1.0), m,
                              ks.get("isaret_renk", "marka.ikincil"))
            ib = isaret.getbbox()
            if ib:
                isaret = isaret.crop((ib[0], 0, ib[2], isaret.height))
            yaz = Y.sprite(ad, spec, boy, m, ks.get("yazi_renk"))
            bosluk = int(boy * 0.35)
            w = isaret.width + bosluk + yaz.width + bosluk * 2
            h = max(isaret.height, yaz.height)
            birim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            birim.paste(isaret, (0, (h - isaret.height) // 2), isaret)
            birim.paste(yaz, (isaret.width + bosluk, (h - yaz.height) // 2), yaz)
            self.birim = birim
        else:
            spec = ctx.font_spec("kapanis_baslik") if ctx.stil.get("yazi", {}).get("kapanis_baslik") else ctx.font_spec("baslik")
            self.ad_sp = [Y.sprite(s, spec, d.get("boyut", spec.get("boyut", 110)) * k, m) for s in
                          Y.sar(ad, spec, d.get("boyut", spec.get("boyut", 110)) * k, ctx.W * 0.84)]
            kucuk = ctx.font_spec("kapanis_kucuk") if ctx.stil.get("yazi", {}).get("kapanis_kucuk") else ctx.font_spec("kucuk")
            slogan = d.get("slogan", m.get("slogan"))
            self.slogan_sp = Y.sprite(slogan, kucuk, 40 * k, m) if slogan else None
            alt = d.get("alt", " · ".join(x for x in (m.get("instagram"), m.get("telefon")) if x))
            self.alt_sp = Y.sprite(alt, kucuk, 34 * k, m) if alt else None
            if self.alt_sp is not None and self.alt_sp.width > ctx.W * 0.86:
                self.alt_sp = Y.olcekli(self.alt_sp, ctx.W * 0.86 / self.alt_sp.width)
            if self.logo is not None and d.get("logo_ve_ad", ks.get("logo_ve_ad", False)) is False:
                self.ad_sp = []  # logo zaten markanın adını taşıyor
            self.cizgi = hex_rgb(ctx.renk(ks.get("cizgi", "marka.ikincil")))

    def ciz(self, im, t):
        W, H = self.c.W, self.c.H
        t_ic = t - self.bas
        zemin = Image.new("RGB", (W, H), self.zemin)
        kart = zemin.copy()
        if self.v == "kayan_bant":
            hiz = self.d.get("hiz", self.c.stil.get("kapanis", {}).get("hiz", 260)) * self.k
            satir = self.d.get("satir", 1)
            bw = self.birim.width
            if hiz == 0:  # sabit bant: tek '= MARKA' ortada (referans kapanış)
                bosluk = int(self.birim.height * 0.0)
                b = self.birim.crop(self.birim.getbbox() or (0, 0, bw, self.birim.height))
                Y.yapistir(kart, b, W / 2, H * self.d.get("y", 0.5) + bosluk, 1.0, 1.0)
            for r in range(satir if hiz else 0):
                yy = H / 2 + (r - (satir - 1) / 2) * self.birim.height * 1.6
                yon = 1 if r % 2 == 0 else -1
                ofs = (t_ic * hiz * yon) % bw
                x = -bw + ofs
                while x < W:
                    kart.paste(self.birim, (int(x), int(yy - self.birim.height / 2)), self.birim)
                    x += bw
            if self.logo is not None:
                Y.yapistir(kart, self.logo, W / 2, H * 0.3, 1.0, ease_out(t_ic / 0.5))
        else:
            u = t_ic
            y = H * (0.42 if self.logo is None else 0.5)
            if self.logo is not None:
                ly = H * (0.33 if self.ad_sp else 0.44)
                Y.yapistir(kart, self.logo, W / 2, ly, 1.04 - 0.04 * ease_out(u / 1.2), ease_in_out(u / 0.9))
                if not self.ad_sp:
                    y = ly + self.logo.height / 2 + 10 * self.k
            sat_y = self.ad_sp[0].height * 0.95 if self.ad_sp else 0
            for i, sp in enumerate(self.ad_sp):
                s, dy, a = _anim_durum("zarif", u - 0.15 - i * 0.12, 1.1, 1.0)
                if u > 0.15 + i * 0.12:
                    Y.yapistir(kart, sp, W / 2, y + (i - (len(self.ad_sp) - 1) / 2) * sat_y, s, a)
            yc = y + sat_y * len(self.ad_sp) / 2 + 40 * self.k
            cw = int(260 * self.k * ease_out((u - 0.6) / 0.8))
            if cw > 1:
                d = ImageDraw.Draw(kart)
                d.line([(W / 2 - cw / 2, yc), (W / 2 + cw / 2, yc)], fill=self.cizgi, width=max(1, int(3 * self.k)))
            if self.slogan_sp is not None and u > 0.8:
                Y.yapistir(kart, self.slogan_sp, W / 2, yc + 55 * self.k, 1.0, ease_in_out((u - 0.8) / 0.8))
            if self.alt_sp is not None and u > 1.1:
                Y.yapistir(kart, self.alt_sp, W / 2, H * 0.86, 1.0, ease_in_out((u - 1.1) / 0.8))
        # giriş geçişi
        g = self.giris_sure
        if t_ic < g and self.giris != "kesme":
            u = t_ic / g
            A = np.asarray(im)
            B = np.asarray(kart)
            if self.giris == "boya":
                ks = self.c.stil.get("kapanis", {})
                m = _leke_maske(W, H, ease_in_out(u) * 0.75 + u * 0.25, self.d.get("tohum", 3),
                                tuple(self.d.get("merkez", ks.get("merkez", (0.15, 0.08)))))[..., None]
                golge = ks.get("golge")
                X = A.astype(np.float32)
                if golge:
                    m2 = _leke_maske(W, H, min(1.0, (ease_in_out(u) * 0.75 + u * 0.25) * 1.08 + 0.03), self.d.get("tohum", 3) + 1,
                                     tuple(self.d.get("merkez", ks.get("merkez", (0.15, 0.08)))))[..., None]
                    X = X * (1 - m2) + np.array(hex_rgb(self.c.renk(golge)), np.float32) * m2
                return Image.fromarray((X * (1 - m) + B.astype(np.float32) * m).astype(np.uint8))
            a = ease_in_out(u)
            return Image.fromarray((A.astype(np.float32) * (1 - a) + B.astype(np.float32) * a).astype(np.uint8))
        return kart


# ------------------------------------------------------------------ logo
class Logo(Katman):
    """{"tip":"logo","dosya":"logo.png","konum":[0.5,0.12],"en":260,"anim":"fade"}"""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        yol = coz_yol(d.get("dosya") or ctx.marka.get("logo"), ctx.marka.get("_klasor", ctx.taban))
        self.im = None
        if yol and os.path.exists(yol):
            lg = Image.open(yol).convert("RGBA")
            lg.thumbnail((int(d.get("en", 260) * self.k), int(d.get("en", 260) * self.k)))
            self.im = lg

    def ciz(self, im, t):
        if self.im is None:
            return im
        _, ci = self.giris_cikis(t, 0, 0.3)
        s, dy, a = _anim_durum(self.d.get("anim", "fade"), t - self.bas, 0.5, ci)
        x, y = self.d.get("konum", [0.5, 0.12])
        Y.yapistir(im, self.im, x * self.c.W, y * self.c.H + dy * self.k, s, a)
        return im


# ------------------------------------------------------------------ altyazı (kelime grupları)
class Altyazi(Katman):
    """Altyazı. İki biçim:
      parça : {"tip":"altyazi","parcalar":[[0.2,1.1,"İzmir'in *köftesi*"], ...]}   (*yıldızlı* kelime vurgu rengi)
      kelime: {"tip":"altyazi","kelimeler":[[t0,t1,"İzmir"], ...], "grup":3}         (seslendirme zamanlarıyla;
              2-3 kelimelik gruplar, konuşulan kelime vurgu renginde — reels altyazısı)
    Ortak: "konum":[0.5,0.7], "maks_en":0.84, "vurgu_renk":"marka.ikincil", "boyut":72"""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        # "stil":"animasyon" → markanın CapCut'tan ölçülmüş animasyon altyazısı (marka.json › animasyon_altyazi) BİREBİR:
        # font, boyut, renk, sert gölge, konum, satır genişliği; kelime vurgusu ve giriş animasyonu yok (düz kesme).
        # Vurgu (markada tanımlıysa, ör. Şehir'de sarı #FFE600): *yıldızlı* kelime ya da 4. öğe true ile tüm satır:
        # [t0, t1, "*İzmir'de* ne yesek acaba ?"], [t0, t1, "Örnek lokanta mı ?", true].
        self.anim_spec = (ctx.marka or {}).get("animasyon_altyazi") if d.get("stil") == "animasyon" else None
        if d.get("stil") == "animasyon" and not self.anim_spec:
            raise ValueError("Bu markada animasyon_altyazi tanımı yok (marka.json) — kullanıcıya sor, tahmin etme.")
        if self.anim_spec:
            a = self.anim_spec
            self.spec = {"aile": list(a["aile"]), "renk": a.get("renk", "#ffffff"), "agirlik": 800,
                         "golge": [a["golge"]] if a.get("golge") else [], "kontur": a.get("kontur") or {}}
            self.boyut = d.get("boyut", a.get("boyut", 72)) * self.k
            self.vurgu = None
            self.satir_vurgu = a.get("vurgu_renk")
            # kelime sprite'larının dolgu payı satır genişliğine sayılmasın (CapCut yalnız yazının kendisini ölçer)
            _bir = Y.sprite("x", self.spec, self.boyut, ctx.marka)
            _gx = int((a.get("golge") or {}).get("ofset", [0, 0])[0] * self.boyut / 100)  # gölge kayması gerçek boşluktur
            self._pay = max(0, _bir.width - Y.font(self.spec, self.boyut, "x")[0].getlength("x") - _gx)
            # CapCut'ın line_max_width'i (0.82) kutu içini ölçer; ölçülen tek satırlar ~0.83–0.86 genişliğe çıkıyor
            self.maks = d.get("maks_en", a.get("maks_en", 0.82)) * ctx.W * 1.06
            d = dict(d)
            d.setdefault("konum", [0.5, a.get("konum_y", 0.79)])
            self.d = d
        else:
            self.spec = ctx.font_spec("altyazi") if ctx.stil.get("yazi", {}).get("altyazi") else ctx.font_spec("govde")
            self.boyut = d.get("boyut", self.spec.get("boyut", 72)) * self.k
            self.vurgu = d.get("vurgu_renk", ctx.stil.get("altyazi", {}).get("vurgu_renk", "marka.ikincil"))
            self.satir_vurgu = None
            self._pay = 0
            self.maks = d.get("maks_en", 0.84) * ctx.W
        self.gruplar = []  # [(t0, t1, [(kelime, vurgulu_mu, k0, k1)])]
        if d.get("kelimeler"):
            ks = d["kelimeler"]
            g = d.get("grup", 3)
            i = 0
            while i < len(ks):
                parca = ks[i:i + g]
                # cümle sonu noktalaması grubu erken bitirir
                for j, w in enumerate(parca):
                    if re.search(r"[.!?…]$", w[2]) and j < len(parca) - 1:
                        parca = parca[:j + 1]
                        break
                t1 = ks[i + len(parca)][0] if i + len(parca) < len(ks) else parca[-1][1] + 0.25
                self.gruplar.append((parca[0][0], max(t1, parca[-1][1]), [(w[2], None, w[0], w[1]) for w in parca]))
                i += len(parca)
        for p in d.get("parcalar", []):
            if not isinstance(p, list) or p[0] is None:
                raise ValueError("altyazı parçası zamansız — önce: python fabrika/fabrika.py altyazi-zamanla <kurgu.json> --yaz")
            t0, t1, metin = p[0], p[1], p[2]
            tum = bool(p[3]) if len(p) > 3 else False
            kel, yildiz = [], False
            for w in metin.split():  # *iki kelimelik vurgu* da olur; *Örnek Kasap*'den: ek beyaz, kelimeye yapışık
                ilk = True
                for j, parca in enumerate(w.split("*")):
                    if j:
                        yildiz = not yildiz
                    if parca:
                        kel.append((parca, tum or yildiz, None, None, not ilk))
                        ilk = False
            self.gruplar.append((t0, t1, kel))
        if self.gruplar:
            self.bas = min(g[0] for g in self.gruplar)
            self.son = max(g[1] for g in self.gruplar)
        self._bosluk = Y.font(self.spec, self.boyut, " ")[0].getlength(" ")

    def _satirlar(self, kel, t):
        """kelimeleri sprite'la, satırlara diz → [(satır_sprite_listesi, genişlik)]"""
        sps = []
        for oge in kel:
            w, vurgulu, k0, k1 = oge[:4]
            if self.anim_spec:
                sp = Y.sprite(w, self.spec, self.boyut, self.c.marka, self.satir_vurgu if vurgulu else None)
            else:
                aktif = vurgulu if k0 is None else (k0 - 0.02 <= t < (k1 if k1 is not None else 1e9))
                sp = Y.sprite(w, self.spec, self.boyut, self.c.marka, self.vurgu if aktif else None)
            if len(oge) > 4 and oge[4] and sps:  # aynı kelimenin devamı (vurgu rengi değişen ek): boşluksuz birleştir
                onceki = sps[-1]
                x2 = max(0, int(round(onceki.width - self._pay)))
                birlesik = Image.new("RGBA", (x2 + sp.width, max(onceki.height, sp.height)), (0, 0, 0, 0))
                birlesik.alpha_composite(onceki.convert("RGBA"), (0, (birlesik.height - onceki.height) // 2))
                birlesik.alpha_composite(sp.convert("RGBA"), (x2, (birlesik.height - sp.height) // 2))
                sps[-1] = birlesik
                continue
            sps.append(sp)
        satirlar, simdi, en = [], [], 0
        for sp in sps:
            ek = sp.width - self._pay + (self._bosluk if simdi else 0)
            if simdi and en + ek > self.maks:
                satirlar.append((simdi, en))
                simdi, en = [], 0
                ek = sp.width - self._pay
            simdi.append(sp)
            en += ek
        if simdi:
            satirlar.append((simdi, en))
        return satirlar

    def ciz(self, im, t):
        for t0, t1, kel in self.gruplar:
            if not (t0 <= t < t1):
                continue
            u = (t - t0) / 0.12
            s = 0.92 + 0.08 * ease_out(u)
            a = min(1.0, u * 2)
            if self.anim_spec:  # CapCut'taki gibi düz kesme
                s, a = 1.0, 1.0
            x, y = self.d.get("konum", [0.5, 0.7])
            satirlar = self._satirlar(kel, t)
            h = max(sp.height for sat, _ in satirlar for sp in sat)
            sat_y = (self.boyut * self.anim_spec.get("satir_adim", 1.0)) if self.anim_spec else h * 0.82 * s
            y0 = y * self.c.H - (len(satirlar) - 1) * sat_y / 2
            for r, (sat, en) in enumerate(satirlar):
                cx = x * self.c.W - en * s / 2
                for sp in sat:
                    Y.yapistir(im, sp, cx + (sp.width - self._pay) * s / 2, y0 + r * sat_y, s, a)
                    cx += (sp.width - self._pay + self._bosluk) * s
        return im


class RenkFlas(Katman):
    """Kesmede renkli flaş (CapCut 'Kırmızı Flaş' benzeri): kaynakta ek kare gerektirmez, iki klibin üstüne biner.
    {"tip":"renk_flas","bas":t-0.15,"son":t+0.15,"tepe":t,"renk":"marka.ana","guc":0.8}
    a(t) = guc·((t−bas)/(tepe−bas))³ yükselir, tepeden sonra guc·(1−(t−tepe)/(son−tepe))^1.6 söner; 'parlak' karışım
    (renk + ekran) ile beyaza değil renge doğru parlar."""

    def ciz(self, im, t):
        d = self.d
        tepe = d.get("tepe", (self.bas + self.son) / 2)
        if t < self.bas or t >= self.son:
            return im
        if d.get("egri"):
            # CapCut "Kırmızı Flaş" ön ayarı (0905'ten ölçüldü): renkle ÇARPMA (kırmızıda G,B söner, R kalır),
            # güç eğrisi [tepeye göre sn, 0–1] noktaları arasında doğrusal
            e = d["egri"]
            a = float(np.interp(t - tepe, [x[0] for x in e], [x[1] for x in e]))
            if a <= 0.002:
                return im
            f = np.asarray(im).astype(np.float32)
            c = np.array(hex_rgb(self.c.renk(d.get("carpma_rengi", d.get("renk", "marka.ana")))), np.float32)
            return Image.fromarray((f * (1 - a) + f * c / 255 * a).clip(0, 255).astype(np.uint8))
        if t < tepe:
            a = ((t - self.bas) / max(1e-6, tepe - self.bas)) ** 3
        else:
            a = (1 - (t - tepe) / max(1e-6, self.son - tepe)) ** 1.6
        a *= d.get("guc", 0.8)
        if a <= 0.002:
            return im
        f = np.asarray(im).astype(np.float32)
        c = np.array(hex_rgb(self.c.renk(d.get("renk", "marka.ana"))), np.float32)
        ekran = 255 - (255 - f) * (255 - c) / 255  # ekran (screen) karışımı: ışıklı renk
        renkli = f * 0.35 + c * 0.65
        hedef = ekran * 0.5 + renkli * 0.5
        return Image.fromarray((f * (1 - a) + hedef * a).clip(0, 255).astype(np.uint8))


KATMANLAR = {
    "renk_flas": RenkFlas,
    "yazi": Yazi, "yazi_yigin": YaziYigin, "etiket": Etiket, "alt_bant": AltBant, "bilgi": Bilgi,
    "arka_efekt": ArkaEfekt, "golge_bant": GolgeBant, "marka_karti": MarkaKarti, "logo": Logo, "altyazi": Altyazi,
    "alt_karartma": AltKarartma,
}


def kur(d, ctx):
    sinif = KATMANLAR.get(d.get("tip"))
    if sinif is None:
        raise ValueError(f"Bilinmeyen katman tipi: {d.get('tip')} (var olanlar: {', '.join(KATMANLAR)})")
    return sinif(d, ctx)
