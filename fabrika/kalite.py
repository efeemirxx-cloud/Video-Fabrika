# -*- coding: utf-8 -*-
"""Kalite kapısı: teslimden önce her çıktıyı (video, PDF, görsel, metin) markanın hafızasına göre denetler.

    python fabrika/kalite.py <dosya|klasör> [--marka ornekklinik] [--format 1080x1920] [--json] [--kaydet]

Bulgu seviyeleri: HATA (teslim edilmez), UYARI (bakıp karar ver), BİLGİ. Çıkış kodu: HATA varsa 1.
Kontroller (ayrıntı ve elle bakılacaklar: fabrika/skills/kalite/SKILL.md):
- metin: yapay zekâ kalıpları, tekrar, Baş Harfleri Büyük Başlık, uzun tire, ünlem/emoji yığını, bozuk Türkçe harf,
  sektör mevzuatı (sağlık: fiyat/kampanya/üstünlük/sonuç vaadi/önce-sonra), markaya ait olmayan telefon/web/Instagram.
- video: çözünürlük, fps, süre, ses akışı, -14 LUFS / tepe ≤ -1 dBTP, siyah ve donmuş kare; yanında kurgu.json varsa
  ekrandaki bütün yazılar metin kontrolünden geçer.
- pdf: sayfa ölçüsü, taşma payı (bleed), gömülü fontlar ve markanın fontları dışında font, 300 dpi altı görsel, metin.
- görsel: ölçü, renk derinliği, profil ızgarası (4:5 → 3:4), marka rengi kayması.
- ek (kalite_ek.py): animasyon altyazısı CapCut birebir (marka.json › animasyon_altyazi), Reels güvenli alan, profil ızgarası,
  Türkçe harf kapsamı, kontrast, marka rengi kayması, bulanık/titrek kare, seslendirme ↔ metin, yazım + marka adı.
  VF_KALITE_HIZLI=1 → kare analizi atlanır. Revizyon: kalite.py --karsilastir önceki.mp4 yeni.mp4
"""
import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hafiza as H
from guvenlik import cli_utf8, json_yaz
import kalite_ek as KE  # noqa: E402  (animasyon altyazısı, güvenli alan, Türkçe harf, kontrast, renk, bulanık/titrek, seslendirme, yazım)

SEVIYE = {"HATA": 0, "UYARI": 1, "BİLGİ": 2}

# Türkçe yapay zekâ kalıpları: tek başına yasak değil, birikince metni sıradanlaştırır (UYARI)
KALIPLAR = [
    "hayalinizdeki", "bir sonraki seviyeye", "eşsiz deneyim", "unutulmaz deneyim", "eşsiz lezzet", "lezzet şöleni",
    "lezzet yolculuğu", "damaklarda", "damak tadınıza", "kalbinizi", "keşfetmeye hazır", "hazır mısınız", "büyülü",
    "mükemmel uyum", "vazgeçilmez", "benzersiz", "harika bir deneyim", "en güzel anlar", "tutkuyla", "özenle hazırlanan",
    "her lokmada", "ayrıcalıklı", "dünya standartlarında", "son teknoloji", "modern ve konforlu", "uzman kadromuz",
    "kaliteli hizmet", "müşteri memnuniyeti", "siz değerlisiniz", "serüven", "sihirli", "ruhunuzu", "sizi bekliyor",
    "kapılarımızı", "fark yaratan", "bir tık", "deneyimleyin", "ayrıcalığını yaşayın", "yeniden tanımlıyor",
    "hayatınıza dokun", "gülüşünüz için", "hayallerinizdeki gülüş", "işte tam da bu yüzden", "unutmayın ki",
    "sonuç olarak", "kısacası", "günümüzde", "hızla değişen dünyada",
]
# Sağlık kuruluşu tanıtımı (Türkiye): HATA. Kaynak: ornekklinik/hafiza/kurallar.md › Mevzuat ve sektör
SAGLIK = [
    (r"\bfiyat", "fiyat"), (r"₺|\b\d+[.,]?\d*\s*(tl|lira)\b", "fiyat"), (r"\bkampanya", "kampanya"),
    (r"\bindirim", "indirim"), (r"\bücretsiz\b|\bbedava\b", "ücretsiz/ bedava"), (r"%\s*\d+|\d+\s*%", "yüzde (indirim/oran)"),
    (r"\ben iyi(si)?\b", "üstünlük: en iyi"), (r"\btek adres\b|\btek klinik\b|\btek merkez\b", "üstünlük: tek"),
    (r"\blider\b", "üstünlük: lider"), (r"\b(1|bir) numara", "üstünlük: 1 numara"), (r"\bgaranti", "sonuç vaadi: garanti"),
    (r"\bkesin (sonuç|çözüm)", "sonuç vaadi: kesin"), (r"\bağrısız\b|\bacısız\b", "sonuç vaadi: ağrısız"),
    (r"\bmucize", "sonuç vaadi: mucize"), (r"\böncesi\s*(ve\s*)?sonrası\b|\bönce\s*/\s*sonra\b", "önce-sonra"),
    (r"\b%?100\s*(başarı|memnuniyet)", "sonuç vaadi: %100"), (r"\bhemen arayın\b|\bson (gün|fırsat)\b", "ticari çağrı"),
]
SAGLIK_SEKTOR = re.compile(r"klinik|diş|sağlık|hastane|poliklinik|doktor|hekim|estetik", re.I)
HAFIF = {"ve", "ile", "bir", "bu", "da", "de", "için", "çok", "en", "her", "mi", "mı", "ne", "o", "ki", "gibi", "daha", "sizin",
         "biz", "siz", "ama", "veya", "ya", "kadar", "olan", "olarak"}


def kucuk(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def ffmpeg_yol(ad="ffmpeg"):
    sys.path.insert(0, os.path.join(KOK, "video-fabrika"))
    try:
        from motor.temel import ffmpeg, ffprobe
        return ffmpeg() if ad == "ffmpeg" else ffprobe()
    except Exception:
        return ad


def marka_oku(ad):
    if not ad:
        return None
    try:
        klasor = H.marka_klasoru(ad)
        yol = H.marka_yolu(klasor, "marka.json")
        with open(yol, encoding="utf-8") as f:
            d = json.load(f)
    except (H.HafizaHatasi, OSError, ValueError) as e:
        raise ValueError(f"kalite denetimi için marka okunamadı: {ad}") from e
    if not isinstance(d, dict):
        raise ValueError(f"geçersiz marka kaydı: {ad}")
    d["_ad"] = os.path.basename(klasor)
    d["_klasor"] = klasor
    return d


def marka_tahmin(yol):
    """Dosya bir marka klasörünün altındaysa o marka."""
    p = os.path.abspath(yol)
    for ad in os.listdir(KOK):
        k = os.path.join(KOK, ad)
        if os.path.exists(os.path.join(k, "marka.json")) and p.lower().startswith(k.lower() + os.sep):
            return ad
    return None


def marka_fontlari(m):
    """İzinli font aileleri (marka.json › yazi; boşsa stilin fontu serbest → None)."""
    aileler = set()
    for rol, v in (m or {}).get("yazi", {}).items():
        if isinstance(v, dict):
            for a in v.get("aile", []):
                aileler.add(re.sub(r"[^a-z]", "", kucuk(a.split()[0])))
    return aileler or None


# ------------------------------------------------------------------ metin
def metin_denetle(metin, m=None, nerede="metin"):
    b = []
    if not metin.strip():
        return b
    k = kucuk(metin)

    def ekle(sev, kontrol, mesaj):
        b.append({"seviye": sev, "kontrol": kontrol, "mesaj": mesaj, "nerede": nerede})

    bulunan = [x for x in KALIPLAR if x in k]
    if bulunan:
        ekle("UYARI" if len(bulunan) < 3 else "HATA", "yapay zekâ kalıbı",
             f"{len(bulunan)} kalıp: " + ", ".join(f"«{x}»" for x in bulunan[:8]) + " → somut bilgiyle yeniden yaz")
    if "—" in metin:
        ekle("UYARI", "uzun tire", f"{metin.count('—')} uzun tire (—): Türkçede yapay durur; virgül, iki nokta ya da nokta kullan")
    if metin.count("!") > 2:
        ekle("UYARI", "ünlem", f"{metin.count('!')} ünlem işareti")
    emoji = [c for c in metin if unicodedata.category(c) == "So"]
    if len(emoji) > 3:
        ekle("UYARI", "emoji", f"{len(emoji)} emoji/simge")
    if "i̇" in metin or "İ".lower() in metin:
        ekle("HATA", "Türkçe harf", "bozuk 'i̇' (noktalı i birleşik karakter): büyük/küçük harf çevirisi hatalı")
    for satir in metin.splitlines():
        kel = [w for w in re.findall(r"[^\W\d_]+", satir) if len(w) > 2]
        if len(kel) >= 4 and all(w[0].isupper() and not w.isupper() for w in kel):
            ekle("UYARI", "başlık biçimi", f"Her Kelimesi Büyük: «{satir.strip()[:60]}» → Türkçede yalnız ilk harf büyük")
    kelime = [w for w in re.findall(r"[^\W\d_]+", k) if len(w) > 3 and w not in HAFIF]
    if len(kelime) >= 12:
        from collections import Counter
        tekrar = [(w, n) for w, n in Counter(kelime).most_common(5) if n >= max(3, len(kelime) // 12)]
        if tekrar:
            ekle("UYARI", "tekrar", ", ".join(f"«{w}» ×{n}" for w, n in tekrar))
    if m:
        if SAGLIK_SEKTOR.search(m.get("sektor", "")):
            for desen, ad in SAGLIK:
                for x in re.finditer(desen, k):
                    ekle("HATA", "mevzuat (sağlık)", f"{ad}: «{metin[max(0, x.start() - 20):x.end() + 20].strip()}»")
        kal = m.get("kalite", {}) if isinstance(m.get("kalite"), dict) else {}
        for x in kal.get("yasak", []):
            if kucuk(x) in k:
                ekle("HATA", "marka yasağı", f"«{x}»")
        # iletişim: metindeki telefon/web/instagram markanınki mi?
        izinli = {re.sub(r"\D", "", str(m.get(a, "")))[-10:] for a in ("telefon", "cep", "whatsapp") if m.get(a)}
        for tel in re.findall(r"(?:\+?90[\s\-]?)?0?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}", metin):
            if re.sub(r"\D", "", tel)[-10:] not in izinli:
                ekle("HATA", "iletişim", f"markada kayıtlı olmayan telefon: {tel.strip()}")
        ig = kucuk(str(m.get("instagram", ""))).strip("@/ ").split("/")[-1]
        for h in re.findall(r"@([\w.]{3,})", metin):
            if ig and kucuk(h) != ig and "." not in h[-4:]:
                ekle("UYARI", "iletişim", f"@{h} markanın Instagram'ı ({ig}) değil")
        web = re.sub(r"^https?://(www\.)?", "", kucuk(str(m.get("web", "")))).strip("/")
        for w in re.findall(r"\b(?:www\.)?([a-z0-9\-]+\.(?:com|com\.tr|net|org|tr))\b", k):
            if web and w not in web:
                ekle("UYARI", "iletişim", f"web adresi {w} markanınki ({web}) değil")
    b += KE.yazim_denetle(metin, m, nerede)
    return b


# ------------------------------------------------------------------ video
def _ffprobe(yol):
    r = subprocess.run([ffmpeg_yol("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", yol],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return json.loads(r.stdout or "{}")


def video_denetle(yol, m=None, beklenen=(1080, 1920)):
    b = []

    def ekle(sev, kontrol, mesaj):
        b.append({"seviye": sev, "kontrol": kontrol, "mesaj": mesaj, "nerede": os.path.basename(yol)})

    p = _ffprobe(yol)
    v = next((s for s in p.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in p.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v:
        ekle("HATA", "dosya", "görüntü akışı yok / dosya bozuk")
        return b
    w, h = int(v["width"]), int(v["height"])
    sure = float(p.get("format", {}).get("duration", 0))
    sayi, _, bolen = v.get("avg_frame_rate", "0/1").partition("/")
    fps = float(sayi) / max(1.0, float(bolen or 1))
    ekle("BİLGİ", "biçim", f"{w}×{h}, {fps:.2f} fps, {sure:.2f} sn, {v.get('codec_name')}"
         + (f", ses {a.get('codec_name')} {a.get('sample_rate')} Hz" if a else ", SES YOK"))
    if beklenen and (w, h) != tuple(beklenen):
        ekle("HATA" if w * h < beklenen[0] * beklenen[1] else "UYARI", "çözünürlük", f"{w}×{h}, beklenen {beklenen[0]}×{beklenen[1]}")
    if fps < 23.9:
        ekle("HATA", "fps", f"{fps:.2f} fps")
    if v.get("pix_fmt") not in ("yuv420p", "yuvj420p"):
        ekle("UYARI", "uyumluluk", f"piksel biçimi {v.get('pix_fmt')} (Instagram için yuv420p)")
    if not a:
        ekle("UYARI", "ses", "ses akışı yok")
    # ses yüksekliği + siyah + donma (tek geçiş)
    filt = "blackdetect=d=0.25:pix_th=0.06,freezedetect=n=0.002:d=0.6"
    kom = [ffmpeg_yol(), "-hide_banner", "-nostats", "-i", yol, "-vf", filt]
    if a:
        kom += ["-af", "loudnorm=I=-14:TP=-1:print_format=json"]
    kom += ["-f", "null", "-"]
    r = subprocess.run(kom, capture_output=True, text=True, encoding="utf-8", errors="replace")
    e = r.stderr
    if a:
        js = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", e, re.S)
        if js:
            L = json.loads(js.group(0))
            i_, tp = float(L["input_i"]), float(L["input_tp"])
            sev = "BİLGİ" if abs(i_ + 14) <= 1 else ("UYARI" if abs(i_ + 14) <= 2.5 else "HATA")
            ekle(sev, "ses yüksekliği", f"{i_:.1f} LUFS (hedef -14 ±1), tepe {tp:.1f} dBTP")
            if tp > -0.9:
                ekle("UYARI", "ses tepe", f"tepe {tp:.1f} dBTP (≤ -1 olmalı)")
            if i_ < -40:
                ekle("HATA", "ses", "ses neredeyse sessiz")
    siyah = [(float(x), float(y)) for x, y in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", e)]
    for s0, s1 in siyah:
        son_mu = s1 >= sure - 0.05
        ekle("UYARI" if son_mu else "HATA", "siyah kare", f"{s0:.2f}–{s1:.2f} sn siyah" + (" (bitişte: kararma ise normal)" if son_mu else ""))
    donma = re.findall(r"freeze_start: ([\d.]+)[\s\S]*?freeze_duration: ([\d.]+)", e)
    for s0, d in donma:
        ekle("UYARI", "donmuş kare", f"{float(s0):.2f} sn'den {float(d):.2f} sn hareketsiz (bilinçli durağan görsel mi?)")
    # ekrandaki yazılar: video-fabrika çıktısıysa kurgu.json
    kd = KE.kurgu_bul(yol)
    if kd:
        yazi = []
        def topla(x):
            if isinstance(x, dict):
                for kk, vv in x.items():
                    if kk in ("metin", "yazi", "satirlar", "baslik", "alt", "ust", "etiket", "kelimeler") and isinstance(vv, (str, list)):
                        yazi.extend([vv] if isinstance(vv, str) else [s for s in vv if isinstance(s, str)])
                    else:
                        topla(vv)
            elif isinstance(x, list):
                for vv in x:
                    topla(vv)

        topla(kd.get("katmanlar", []))
        for k in kd.get("katmanlar", []):
            yazi.extend(KE._metinler(k))
        b += metin_denetle("\n".join(dict.fromkeys(yazi)).replace("*", ""), m, "ekran yazıları (kurgu.json)")
    if not os.environ.get("VF_KALITE_HIZLI"):
        b += KE.video_ek(yol, m, (w, h), ses_var=bool(a))
    return b


# ------------------------------------------------------------------ pdf
def pdf_denetle(yol, m=None):
    import warnings
    warnings.filterwarnings("ignore")
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    b = []
    ad = os.path.basename(yol)

    def ekle(sev, kontrol, mesaj):
        b.append({"seviye": sev, "kontrol": kontrol, "mesaj": mesaj, "nerede": ad})

    doc = fitz.open(yol)
    mm = 25.4 / 72
    izinli = marka_fontlari(m)
    fontlar, metin = {}, []
    for i, s in enumerate(doc):
        mb, tb = s.mediabox, s.trimbox
        if i == 0:
            ekle("BİLGİ", "sayfa", f"{len(doc)} sayfa, {mb.width * mm:.1f}×{mb.height * mm:.1f} mm"
                 + (f", kesim {tb.width * mm:.1f}×{tb.height * mm:.1f} mm" if tb != mb else ""))
        baski = tb != mb
        if baski and min(tb.x0 - mb.x0, tb.y0 - mb.y0) * mm < 2.9:
            ekle("UYARI", "taşma payı", f"s{i + 1}: kesim payı {min(tb.x0 - mb.x0, tb.y0 - mb.y0) * mm:.1f} mm (≥ 3 mm)")
        for f in s.get_fonts(full=True):
            ad_ = re.sub(r"^[A-Z]{6}\+", "", f[3])
            fontlar.setdefault(ad_, f[1] != "n/a")
        for im in s.get_images(full=True):
            for r in s.get_image_rects(im[0]):
                if r.width > 5:
                    dpi = im[2] / (r.width / 72)
                    if dpi < (300 if baski else 150) * 0.95:
                        ekle("UYARI" if dpi >= 200 else "HATA", "görsel çözünürlüğü", f"s{i + 1}: {dpi:.0f} dpi görsel ({im[2]}×{im[3]} px)")
        metin.append(s.get_text())
    for f, gomulu in fontlar.items():
        if not gomulu:
            ekle("HATA", "font", f"{f} gömülü değil")
        aile = re.sub(r"[^a-z]", "", kucuk(re.split(r"[-,+ ]", f)[0]))
        if izinli and aile and not any(aile.startswith(x) or x.startswith(aile) for x in izinli):
            ekle("HATA", "font", f"{f} markanın fontu değil (izinli: {', '.join(sorted(izinli))})")
    ekle("BİLGİ", "fontlar", ", ".join(sorted(fontlar)) or "font yok (metin dönüştürülmüş olabilir)")
    b += metin_denetle("\n".join(metin), m, ad + " metni")
    return b


def gorsel_denetle(yol, m=None):
    from PIL import Image
    im = Image.open(yol)
    b = [{"seviye": "BİLGİ", "kontrol": "biçim", "mesaj": f"{im.width}×{im.height}, {im.mode}", "nerede": os.path.basename(yol)}]
    if min(im.size) < 1080:
        b.append({"seviye": "UYARI", "kontrol": "çözünürlük", "mesaj": f"kısa kenar {min(im.size)} px (sosyal medya için ≥ 1080)",
                  "nerede": os.path.basename(yol)})
    b += KE.gorsel_ek(yol, m)
    return b


# ------------------------------------------------------------------ giriş
DESTEKLI = {".mp4", ".mov", ".m4v", ".webm", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".txt", ".md", ".srt"}


def denetle(yol, marka=None, beklenen=(1080, 1920)):
    if not os.path.isfile(yol):
        raise ValueError(f"denetlenecek dosya yok: {yol}")
    if os.path.splitext(yol)[1].lower() not in DESTEKLI:
        raise ValueError(f"desteklenmeyen kalite denetimi biçimi: {yol}")
    m = marka_oku(marka or marka_tahmin(yol))
    uz = os.path.splitext(yol)[1].lower()
    if uz in (".mp4", ".mov", ".m4v", ".webm"):
        b = video_denetle(yol, m, beklenen)
        g = os.path.splitext(yol)[0] + ".gonderi.md"
        if os.path.exists(g):  # yanında Instagram gönderi metni varsa o da teslimin parçası
            import gonderi as G
            b += G.denetle(g, (m or {}).get("_ad"))
        return b
    if uz == ".pdf":
        return pdf_denetle(yol, m)
    if uz in (".png", ".jpg", ".jpeg", ".webp"):
        return gorsel_denetle(yol, m)
    if yol.lower().endswith(".gonderi.md"):
        import gonderi as G
        return G.denetle(yol, (m or {}).get("_ad"))
    if uz in (".txt", ".md", ".srt"):
        with open(yol, encoding="utf-8") as f:
            return metin_denetle(f.read(), m, os.path.basename(yol))
    return []


def ozet(bulgular):
    sayi = {s: sum(1 for x in bulgular if x["seviye"] == s) for s in SEVIYE}
    durum = "GEÇMEDİ" if sayi["HATA"] else ("BAK" if sayi["UYARI"] else "GEÇTİ")
    return durum, sayi


def main():
    cli_utf8()
    p = argparse.ArgumentParser(description="Video Fabrika kalite kapısı")
    p.add_argument("yol", nargs="+", help="dosya ya da klasör; '-' → standart girişten metin")
    p.add_argument("--marka")
    p.add_argument("--format", default="1080x1920", help="beklenen video ölçüsü ('yok' → denetleme)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--kaydet", action="store_true", help="<dosya>.kalite.json yaz (panel okur)")
    p.add_argument("--karsilastir", action="store_true", help="iki video: önceki ve yeni sürümü yan yana kareler + yazı farkı")
    a = p.parse_args()
    if a.karsilastir:
        if len(a.yol) != 2:
            sys.exit("--karsilastir iki dosya ister: önceki.mp4 yeni.mp4")
        jpg, fark = KE.karsilastir(a.yol[0], a.yol[1])
        print(json.dumps({"pano": jpg, **fark}, ensure_ascii=False, indent=1) if a.json else
              f"karşılaştırma panosu: {jpg}\nsüre: {fark['sure'][0]} → {fark['sure'][1]} sn\n" +
              ("ekran yazıları karşılaştırılamadı" if not fark["yazi_karsilastirildi"] else
               "ekran yazısı farkı:\n  " + "\n  ".join(fark["yazi_farki"]) if fark["yazi_farki"] else "ekran yazıları aynı"))
        return
    try:
        if a.marka:
            marka_oku(a.marka)
        beklenen = None if a.format == "yok" else tuple(int(x) for x in a.format.lower().split("x"))
        if beklenen and (len(beklenen) != 2 or min(beklenen) <= 0):
            raise ValueError("--format örneği: 1080x1920")
        sonuc = {}
        for y in a.yol:
            if y == "-":
                sonuc["metin"] = metin_denetle(sys.stdin.read(), marka_oku(a.marka))
                continue
            klasor = os.path.isdir(y)
            dosyalar = [os.path.join(r, f) for r, _, fs in os.walk(y) for f in fs] if klasor else [y]
            denetlenen = 0
            for d in dosyalar:
                if klasor and (os.path.splitext(d)[1].lower() not in DESTEKLI or
                               os.path.basename(d).startswith(("_", ".")) or
                               os.sep + "onbellek" in d or ".vf_onbellek" in d or ".karsilastirma." in d):
                    continue
                bl = denetle(d, a.marka, beklenen)
                denetlenen += 1
                sonuc[d] = sorted(bl, key=lambda x: SEVIYE[x["seviye"]])
                if a.kaydet:
                    json_yaz(d + ".kalite.json", {"durum": ozet(bl)[0], "bulgular": bl})
            if not denetlenen:
                raise ValueError(f"denetlenecek desteklenen dosya yok: {y}")
    except ValueError as e:
        p.error(str(e))
    tum = [x for v in sonuc.values() for x in v]
    if a.json:
        print(json.dumps({"durum": ozet(tum)[0], "dosyalar": sonuc}, ensure_ascii=False, indent=1))
    else:
        for d, bl in sonuc.items():
            durum, sayi = ozet(bl)
            print(f"\n{durum:8} {d}  ({sayi['HATA']} hata, {sayi['UYARI']} uyarı)")
            for x in bl:
                print(f"  {x['seviye']:6} {x['kontrol']}: {x['mesaj']}" + (f"  [{x['nerede']}]" if x['nerede'] not in d else ""))
        print(f"\nSONUÇ: {ozet(tum)[0]}")
    sys.exit(1 if any(x["seviye"] == "HATA" for x in tum) else 0)


if __name__ == "__main__":
    main()
