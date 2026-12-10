# -*- coding: utf-8 -*-
"""Motor kimliği: siyah-beyaz işaret (statik + animasyonlu), uygulama simgesi, yatay logo, ana sayfa için gritty çark zemini.

    python kimlik/uret.py [--ad AD] [--png]

İşaret: dolu siyah çark (kolların arası boş) + eşleşen küçük çark; göbekte turkuaz oynat, küçük çarkta yeşil ışık.
Zemin: gri tonlarında, pürüzlü kenarlı, grenli, lekeli metal çarklar (ayrı PNG'ler; panel CSS ile döndürür) + gren dokusu.
Kullanıcının istediği "Steins;Gate'teki gibi gritty" havadan esinlenir; hiçbir öğe oradan alınmadı (geometri burada hesaplanır).
Yazı: Instrument Sans SemiCondensed Bold (SIL OFL) → yol; font gerekmez. Dosya adları ürün adından bağımsızdır.
"""
import json
import math
import os
import re
import subprocess
import sys

KOK = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.join(os.path.dirname(KOK), "panel", "ui", "kimlik")
FONT = os.environ.get("VF_LOGO_FONT", os.path.join(KOK, "InstrumentSans_SemiCondensed-Bold.ttf"))  # SIL OFL; Google Fonts
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

SIYAH = "#111111"
BEYAZ = "#FFFFFF"
TURKUAZ = "#0FA3A0"
YESIL = "#22B455"


# ------------------------------------------------------------------ geometri
def _p(cx, cy, r, a):
    return cx + r * math.cos(a), cy + r * math.sin(a)


def disli_hat(cx, cy, r, dis, h, uc=0.36, kok=0.58):
    """Dişli dış hattı (kapalı alt yol). r: hatve yarıçapı, h: diş yüksekliği."""
    ro, rr = r + h / 2, r - h / 2
    adim = 2 * math.pi / dis
    pts = []
    for i in range(dis):
        a = -math.pi / 2 + i * adim
        for da, rad in ((-kok / 2, rr), (-uc / 2, ro), (uc / 2, ro), (kok / 2, rr)):
            pts.append(_p(cx, cy, rad, a + da * adim))
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z", ro, rr


def daire_yol(cx, cy, r):
    return f"M{cx + r:.1f},{cy:.1f} A{r:.1f},{r:.1f} 0 1,0 {cx - r:.1f},{cy:.1f} A{r:.1f},{r:.1f} 0 1,0 {cx + r:.1f},{cy:.1f} Z"


def pencereler(cx, cy, r0, r1, n, kol, faz=0.0, kavis=0.0):
    """Kollar arasındaki boşluklar (halka dilimleri). kol: kol genişliği (radyan değil, piksel)."""
    d = []
    for i in range(n):
        a0 = faz - math.pi / 2 + 2 * math.pi * i / n
        a1 = a0 + 2 * math.pi / n
        g0, g1 = kol / (2 * r0), kol / (2 * r1)   # kol yarı genişliği açısal
        b0, b1 = a0 + g0, a1 - g0                  # iç yay
        c0, c1 = a0 + g1 + kavis, a1 - g1 + kavis  # dış yay (kavis: kıvrık kol)
        if b1 <= b0 or c1 <= c0:
            continue
        x0, y0 = _p(cx, cy, r0, b0)
        x1, y1 = _p(cx, cy, r1, c0)
        x2, y2 = _p(cx, cy, r1, c1)
        x3, y3 = _p(cx, cy, r0, b1)
        bk = 1 if (c1 - c0) > math.pi else 0
        kk = 1 if (b1 - b0) > math.pi else 0
        d.append(f"M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f} A{r1:.1f},{r1:.1f} 0 {bk},1 {x2:.1f},{y2:.1f} "
                 f"L{x3:.1f},{y3:.1f} A{r0:.1f},{r0:.1f} 0 {kk},0 {x0:.1f},{y0:.1f} Z")
    return " ".join(d)


def cark_yol(cx, cy, r, dis, h, kol_n, kol_w, gobek, mil, kavis=0.0, jant=None):
    """Dolu çark: dış hat + kolların arası boşluk + mil deliği (evenodd)."""
    hat, ro, rr = disli_hat(cx, cy, r, dis, h)
    jant = jant or max(rr * 0.16, 8)
    pen = pencereler(cx, cy, gobek, rr - jant, kol_n, kol_w, kavis=kavis) if kol_n else ""
    return f"{hat} {pen} {daire_yol(cx, cy, mil)}", ro, rr


def don(icerik, cx, cy, sure, yon=1, tik=0):
    """SMIL dönüş; tik>0 ise adımlı döner."""
    if tik:
        der = 360 / tik
        vals = ";".join(f"{yon * der * i:.3f} {cx:.1f} {cy:.1f}" for i in range(tik + 1))
        kt = ";".join(f"{i / tik:.4f}" for i in range(tik + 1))
        ks = ";".join(["0.6 0 0.2 1"] * tik)
        a = (f'<animateTransform attributeName="transform" type="rotate" dur="{sure}s" repeatCount="indefinite" '
             f'calcMode="spline" values="{vals}" keyTimes="{kt}" keySplines="{ks}"/>')
    else:
        a = (f'<animateTransform attributeName="transform" type="rotate" dur="{sure}s" repeatCount="indefinite" '
             f'from="0 {cx:.1f} {cy:.1f}" to="{yon * 360} {cx:.1f} {cy:.1f}"/>')
    return f"<g>{icerik}{a}</g>"


# ------------------------------------------------------------------ işaret (siyah-beyaz)
def isaret_govde(animasyon=False, renk=SIYAH, gobek_ic=BEYAZ):
    CX, CY = 232, 280
    R1, N1, H1 = 160, 16, 36
    d1, ro1, rr1 = cark_yol(CX, CY, R1, N1, H1, 5, 24, 98, 0.01, jant=24)
    ana = f'<path d="{d1}" fill="{renk}" fill-rule="evenodd"/>'
    R2, N2, H2 = 70, 7, 32
    a = math.radians(-40)
    c2x, c2y = CX + (R1 + R2 + 16) * math.cos(a), CY + (R1 + R2 + 16) * math.sin(a)
    d2, _, rr2 = cark_yol(c2x, c2y, R2, N2, H2, 3, 16, 22, 0.01, jant=14)
    kucuk = f'<path d="{d2}" fill="{renk}" fill-rule="evenodd"/>'
    # göbek: beyaz halka içinde turkuaz oynat; küçük çarkın göbeğinde yeşil ışık
    gob = (f'<circle cx="{CX}" cy="{CY}" r="76" fill="{gobek_ic}"/>'
           f'<circle cx="{CX}" cy="{CY}" r="76" fill="none" stroke="{renk}" stroke-width="10"/>')
    h = 62
    x0 = CX - h * 0.36
    tri = f"M{x0:.1f},{CY - h * 0.56:.1f} L{x0 + h:.1f},{CY:.1f} L{x0:.1f},{CY + h * 0.56:.1f} Z"
    oyn = f'<path d="{tri}" fill="{TURKUAZ}" stroke="{TURKUAZ}" stroke-width="12" stroke-linejoin="round"/>'
    isik = f'<circle cx="{c2x:.1f}" cy="{c2y:.1f}" r="13" fill="{YESIL}"/>'
    if animasyon:
        sure = 16.0  # ana çark saniyede bir diş tik'ler; küçük çark ters yönde, dişle orantılı
        ana = don(ana, CX, CY, sure, 1, tik=N1)
        kucuk = don(kucuk, c2x, c2y, sure * N2 / N1, -1, tik=N2)
        isik = isik.replace("/>", '><animate attributeName="opacity" values="1;.25;1" dur="2s" repeatCount="indefinite"/></circle>')
    return kucuk + ana + gob + oyn + isik


def isaret(animasyon=False, zemin=False, ters=False):
    renk, ic = (BEYAZ, SIYAH) if ters else (SIYAH, BEYAZ)
    g = isaret_govde(animasyon, renk, ic)
    bg = ""
    if zemin:  # uygulama simgesi: beyaz yuvarlatılmış kare, ince kenar
        bg = (f'<rect width="512" height="512" rx="112" fill="{SIYAH if ters else BEYAZ}"/>'
              f'<rect x="2" y="2" width="508" height="508" rx="110" fill="none" stroke="#000" stroke-opacity=".10" stroke-width="3"/>')
        g = f'<g transform="translate(256 256) scale(0.78) translate(-256 -256)">{g}</g>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">{bg}{g}</svg>'


# ------------------------------------------------------------------ yazı + yatay logo
def yazi_yollari(metin, boy, aralik=0.16):
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    f = TTFont(FONT)
    gs, cmap, upm = f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm
    o = boy / upm
    x, out = 0.0, []
    for ch in metin:
        g = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        gs[g].draw(TransformPen(pen, (o, 0, 0, -o, x, 0)))
        out.append(pen.getCommands())
        x += gs[g].width * o + boy * aralik
    return out, x - boy * aralik


def logo(ad, ters=False):
    boy = 116
    yollar, gen = yazi_yollari(ad.upper(), boy)
    renk = BEYAZ if ters else SIYAH
    sol, taban = 500, 300
    W = int(sol + gen + 50)
    g = isaret_govde(False, renk, SIYAH if ters else BEYAZ)
    harfler = "".join(f'<path d="{d}"/>' for d in yollar)
    alt = f'<rect x="{sol}" y="{taban + 30}" width="64" height="7" rx="3.5" fill="{TURKUAZ}"/>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 512" width="{W}" height="512">'
            f'<g transform="translate(36 10) scale(0.92)">{g}</g>'
            f'<g transform="translate({sol} {taban})" fill="{renk}">{harfler}</g>{alt}</svg>')


# ------------------------------------------------------------------ gritty çark zemini
FILTRE = """<filter id="grit" x="-5%" y="-5%" width="110%" height="110%" color-interpolation-filters="sRGB">
  <feTurbulence type="fractalNoise" baseFrequency="0.03" numOctaves="2" seed="{s}" result="t1"/>
  <feDisplacementMap in="SourceGraphic" in2="t1" scale="{kaba}" xChannelSelector="R" yChannelSelector="G" result="kaba"/>
  <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="{s2}" result="t2"/>
  <feColorMatrix in="t2" type="matrix" values="0 0 0 0 .72  0 0 0 0 .72  0 0 0 0 .72  1.1 0 0 0 -.3" result="gren"/>
  <feTurbulence type="turbulence" baseFrequency="0.006 0.05" numOctaves="3" seed="{s3}" result="t3"/>
  <feColorMatrix in="t3" type="matrix" values="0 0 0 0 .92  0 0 0 0 .92  0 0 0 0 .92  0 0 0 -1.3 .5" result="cizik"/>
  <feTurbulence type="fractalNoise" baseFrequency="0.012" numOctaves="4" seed="{s4}" result="t4"/>
  <feColorMatrix in="t4" type="matrix" values="0 0 0 0 .38  0 0 0 0 .38  0 0 0 0 .38  0 0 0 2.2 -1.05" result="leke"/>
  <feBlend in="gren" in2="kaba" mode="multiply" result="b1"/>
  <feBlend in="leke" in2="b1" mode="multiply" result="b2"/>
  <feComposite in="cizik" in2="b2" operator="over" result="b3"/>
  <feComposite in="b3" in2="kaba" operator="in"/>
</filter>"""


def gritty_cark(dis, ton, tohum, kol=5, kavis=0.0):
    """Tek çark SVG'si (kendi tuvalinde, merkezde). Döner: (svg, tuval boyu, hatve yarıçapı)."""
    MOD = 26.0
    r = MOD * dis / (2 * math.pi)
    h = MOD * 0.62
    boy = int(2 * (r + h) + 24)
    c = boy / 2
    d, ro, rr = cark_yol(c, c, r, dis, h, kol, max(r * 0.15, 18), max(r * 0.27, 30), max(r * 0.06, 9),
                         kavis=kavis, jant=max(rr_j(r), 24))
    acik, koyu = ton
    bevel = (f'<circle cx="{c}" cy="{c}" r="{rr - max(rr_j(r), 24) / 2:.1f}" fill="none" stroke="#000" stroke-opacity=".22" stroke-width="3"/>'
             f'<circle cx="{c}" cy="{c}" r="{max(r * 0.27, 30) - 8:.1f}" fill="none" stroke="#fff" stroke-opacity=".22" stroke-width="3"/>')
    civata = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{max(r * 0.018, 3.5):.1f}" fill="#000" fill-opacity=".45"/>'
                     for x, y in (_p(c, c, max(r * 0.27, 30) * 0.62, -math.pi / 2 + 2 * math.pi * i / 6) for i in range(6)))
    f = FILTRE.format(s=tohum, s2=tohum + 7, s3=tohum + 13, s4=tohum + 21, kaba=max(3, r * 0.012))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {boy} {boy}" width="{boy}" height="{boy}"><defs>'
           f'<radialGradient id="m" cx=".38" cy=".32" r=".8"><stop offset="0" stop-color="{acik}"/><stop offset="1" stop-color="{koyu}"/></radialGradient>'
           f'<clipPath id="k"><path d="{d}" clip-rule="evenodd"/></clipPath>{f}</defs>'
           f'<g filter="url(#grit)"><path d="{d}" fill="url(#m)" fill-rule="evenodd"/>'
           f'<g clip-path="url(#k)">{bevel}{civata}</g></g></svg>')
    return svg, boy, r


def rr_j(r):
    return r * 0.2


def gren_svg(boy=320):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {boy} {boy}" width="{boy}" height="{boy}">'
            f'<filter id="g"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="3" stitchTiles="stitch"/>'
            f'<feColorMatrix values="0 0 0 0 .45  0 0 0 0 .45  0 0 0 0 .45  0 0 0 1.4 -.55"/></filter>'
            f'<rect width="100%" height="100%" filter="url(#g)"/></svg>')


def zemin_uret():
    """Çarkları üretir, PNG'ye çevirir, sahne yerleşimini (eşleşen dişler, dişle ters orantılı hız) yazar."""
    hedef = os.path.join(PANEL, "zemin")
    os.makedirs(hedef, exist_ok=True)
    MOD = 26.0
    # (ad, diş, (açık, koyu) gri, tohum, kol, kavis)
    liste = [("c1", 64, ("#BDBDB9", "#6E6E6B"), 3, 6, 0.0),
             ("c2", 28, ("#CFCFCB", "#858581"), 11, 5, 0.0),
             ("c3", 40, ("#A9A9A5", "#5C5C59"), 19, 4, 0.0),
             ("c4", 18, ("#C4C4C0", "#7A7A77"), 29, 3, 0.0),
             ("c5", 22, ("#B0B0AC", "#666663"), 37, 4, 0.0)]
    r = {}
    for ad, dis, ton, tohum, kol, kavis in liste:
        svg, boy, rad = gritty_cark(dis, ton, tohum, kol, kavis)
        r[ad] = (dis, rad, boy)
        yol = os.path.join(hedef, ad + ".svg")
        open(yol, "w", encoding="utf-8").write(svg)
        _png(yol, os.path.join(hedef, ad + ".png"), boy, boy)
        os.remove(yol)
    g = os.path.join(hedef, "gren.svg")
    open(g, "w", encoding="utf-8").write(gren_svg())
    _png(g, os.path.join(hedef, "gren.png"), 320, 320)
    os.remove(g)
    # yerleşim: sahne 1000×1000 birim; c1 merkezde-sağda, diğerleri hatve yarıçapı toplamı + boşlukla eşleşir
    def yan(a, b, aci):
        (xa, ya), ra, rb = konum[a], r[a][1], r[b][1]
        t = math.radians(aci)
        return xa + (ra + rb + 2) * math.cos(t), ya + (ra + rb + 2) * math.sin(t)
    konum = {"c1": (560.0, 520.0)}
    konum["c2"] = yan("c1", "c2", -50)
    konum["c3"] = yan("c1", "c3", 150)
    konum["c4"] = yan("c2", "c4", -110)
    konum["c5"] = yan("c1", "c5", 62)
    yon = {"c1": 1, "c2": -1, "c3": -1, "c4": 1, "c5": -1}
    TUR = 160.0  # c1'in tam tur süresi (sn): ağır, ağır
    sahne = []
    for ad, (dis, rad, boy) in r.items():
        x, y = konum[ad]
        sahne.append({"ad": ad, "x": round(x - boy / 2, 1), "y": round(y - boy / 2, 1), "boy": boy,
                      "sure": round(TUR * dis / r["c1"][0], 2), "yon": yon[ad]})
    with open(os.path.join(hedef, "sahne.js"), "w", encoding="utf-8") as f:
        f.write("// kimlik/uret.py üretir: ana sayfa çark zemini (1000 birimlik sahne; boy px = birim)\n"
                f"window.CARK_SAHNE = {json.dumps(sahne, ensure_ascii=False)};\n")
    return sahne


def _png(svg_yol, png_yol, w, h, zemin="transparent"):
    html = png_yol + ".html"
    with open(html, "w", encoding="utf-8") as f:
        f.write(f'<html><body style="margin:0;background:{zemin}"><img src="{os.path.basename(svg_yol)}" '
                f'style="width:{w}px;height:{h}px;display:block"></body></html>')
    import shutil
    yan = os.path.join(os.path.dirname(png_yol), os.path.basename(svg_yol))
    if os.path.abspath(yan) != os.path.abspath(svg_yol):
        shutil.copy(svg_yol, yan)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--default-background-color=00000000",
                    f"--window-size={w},{h}", f"--screenshot={png_yol}", "file:///" + html.replace("\\", "/")],
                   capture_output=True, timeout=120)
    os.remove(html)
    if os.path.abspath(yan) != os.path.abspath(svg_yol):
        os.remove(yan)


def yaz(ad, icerik):
    with open(os.path.join(KOK, ad), "w", encoding="utf-8") as f:
        f.write(icerik)


def main():
    ad = sys.argv[sys.argv.index("--ad") + 1] if "--ad" in sys.argv else "MARKA"
    yaz("isaret.svg", isaret())
    yaz("isaret-animasyon.svg", isaret(animasyon=True))
    yaz("isaret-ters.svg", isaret(ters=True))
    yaz("simge.svg", isaret(zemin=True))
    yaz("simge-animasyon.svg", isaret(animasyon=True, zemin=True))
    yaz("logo.svg", logo(ad))
    yaz("logo-ters.svg", logo(ad, ters=True))
    os.makedirs(PANEL, exist_ok=True)
    for f in ("isaret.svg", "isaret-animasyon.svg", "simge.svg"):
        with open(os.path.join(KOK, f), encoding="utf-8") as a, open(os.path.join(PANEL, f), "w", encoding="utf-8") as b:
            b.write(a.read())
    if "--zemin" in sys.argv:
        zemin_uret()
    if "--png" in sys.argv:
        os.makedirs(os.path.join(KOK, "png"), exist_ok=True)
        _png(os.path.join(KOK, "simge.svg"), os.path.join(KOK, "png", "simge.png"), 1024, 1024)
        _png(os.path.join(KOK, "isaret.svg"), os.path.join(KOK, "png", "isaret.png"), 1024, 1024)
        for a, z in (("logo", "#FFFFFF"), ("logo-ters", "#111111")):
            w = int(re.search(r'viewBox="0 0 (\d+)', open(os.path.join(KOK, a + ".svg"), encoding="utf-8").read()).group(1))
            _png(os.path.join(KOK, a + ".svg"), os.path.join(KOK, "png", a + ".png"), w, 512, z)
    print("ok", ad)


if __name__ == "__main__":
    main()
