# -*- coding: utf-8 -*-
"""Stok görüntü bulma / indirme (şehir tanıtımı, atmosfer, B-roll).

    vf.py stok "İzmir" --hedef <müşteri>/stok/izmir [--tur video|foto|hepsi] [--adet 12] [--kaynak commons,pexels,pixabay]
    vf.py indir <url> --hedef <klasör>            (yt-dlp; hakları kullanıcıya ait / izinli içerik için)

Kaynaklar
  • commons  : Wikimedia Commons — anahtar gerekmez. Lisanslar CC-BY / CC-BY-SA / PD: yazar ve lisans
               her dosyanın yanına ve klasördeki KAYNAKLAR.md'ye yazılır (kullanırken künye ver).
  • pexels   : ücretsiz API anahtarı → ortam değişkeni PEXELS_API_KEY   (https://www.pexels.com/api/)
  • pixabay  : ücretsiz API anahtarı → ortam değişkeni PIXABAY_API_KEY  (https://pixabay.com/api/docs/)
Pexels / Pixabay görüntüleri künyesiz ticari kullanıma açıktır (kendi lisans koşulları geçerli).
Dikey (9:16) ve yüksek çözünürlüklü sonuçlar önce gelir. İndirilenler 'analiz' ve 'cekim_havuzu' ile kullanılır.
"""
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request

UA = "video-fabrika/1.0 (stok gorsel arac; kisisel kullanim)"
COMMONS = "https://commons.wikimedia.org/w/api.php"


def _get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


def _json(url, headers=None):
    return json.loads(_get(url, headers).decode("utf-8"))


def _dosya_adi(s):
    s = re.sub(r"[^\w\-.]+", "_", s, flags=re.UNICODE).strip("_")
    return s[:90]


def _temizle(html):
    return re.sub(r"<[^>]+>", "", html or "").strip()


# ------------------------------------------------------------------ Wikimedia Commons
def commons_ara(sorgu, tur="hepsi", adet=12):
    """→ [{"kaynak":"commons","url","indir","ad","tur","en","boy","yazar","lisans","lisans_url","sayfa"}]"""
    filtre = {"video": " filetype:video", "foto": " filetype:bitmap"}.get(tur, "")
    p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": sorgu + filtre, "gsrnamespace": 6,
         "gsrlimit": min(50, adet * 3), "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
         "iiurlwidth": 1920}
    d = _json(COMMONS + "?" + urllib.parse.urlencode(p))
    out = []
    for sayfa in (d.get("query", {}).get("pages", {}) or {}).values():
        ii = (sayfa.get("imageinfo") or [{}])[0]
        mime = ii.get("mime", "")
        t = "video" if mime.startswith("video") else "foto" if mime.startswith("image") and "svg" not in mime else None
        if not t or (tur != "hepsi" and t != tur):
            continue
        em = ii.get("extmetadata", {})
        w, h = ii.get("width", 0), ii.get("height", 0)
        if t == "foto" and min(w, h) < 900:
            continue
        out.append({"kaynak": "commons", "ad": sayfa.get("title", "").replace("File:", ""), "tur": t,
                    "url": ii.get("descriptionurl"), "indir": ii.get("thumburl") if t == "foto" and w > 2600 else ii.get("url"),
                    "en": w, "boy": h, "yazar": _temizle(em.get("Artist", {}).get("value")),
                    "lisans": em.get("LicenseShortName", {}).get("value", ""),
                    "lisans_url": em.get("LicenseUrl", {}).get("value", ""),
                    "aciklama": _temizle(em.get("ImageDescription", {}).get("value"))[:160]})
    # dikey ve büyük olanlar önce; videolar önce
    out.sort(key=lambda r: (r["tur"] != "video", -(r["boy"] >= r["en"]), -(r["en"] * r["boy"])))
    return out[:adet]


# ------------------------------------------------------------------ Pexels / Pixabay (anahtar gerekir)
def _anahtar(env):
    """önce ortam değişkeni, sonra fabrika anahtar kaydı (panel › Ayarlar › Bağlantılar; Windows Kimlik Bilgisi Yöneticisi)"""
    if os.environ.get(env):
        return os.environ[env]
    try:
        import sys as _s
        _s.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "fabrika"))
        from anahtar import oku
        return oku({"PEXELS_API_KEY": "pexels", "PIXABAY_API_KEY": "pixabay"}[env])
    except Exception:
        return None


def pexels_ara(sorgu, tur="video", adet=12):
    k = _anahtar("PEXELS_API_KEY")
    if not k:
        return []
    out = []
    if tur in ("video", "hepsi"):
        d = _json("https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
            {"query": sorgu, "per_page": adet, "orientation": "portrait"}), {"Authorization": k})
        for v in d.get("videos", []):
            dosyalar = sorted([f for f in v.get("video_files", []) if f.get("width")], key=lambda f: -f["width"] * f["height"])
            uygun = [f for f in dosyalar if f["height"] <= 1920 * 1.1] or dosyalar
            if uygun:
                f = uygun[0]
                out.append({"kaynak": "pexels", "ad": f"pexels_{v['id']}.mp4", "tur": "video", "url": v.get("url"),
                            "indir": f["link"], "en": f["width"], "boy": f["height"], "yazar": v.get("user", {}).get("name", ""),
                            "lisans": "Pexels License", "lisans_url": "https://www.pexels.com/license/", "sure": v.get("duration")})
    if tur in ("foto", "hepsi"):
        d = _json("https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
            {"query": sorgu, "per_page": adet, "orientation": "portrait"}), {"Authorization": k})
        for p in d.get("photos", []):
            out.append({"kaynak": "pexels", "ad": f"pexels_{p['id']}.jpg", "tur": "foto", "url": p.get("url"),
                        "indir": p["src"].get("large2x") or p["src"]["original"], "en": p.get("width"), "boy": p.get("height"),
                        "yazar": p.get("photographer", ""), "lisans": "Pexels License", "lisans_url": "https://www.pexels.com/license/"})
    return out[:adet]


def pixabay_ara(sorgu, tur="video", adet=12):
    k = _anahtar("PIXABAY_API_KEY")
    if not k:
        return []
    out = []
    if tur in ("video", "hepsi"):
        d = _json("https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": k, "q": sorgu, "per_page": max(3, adet)}))
        for v in d.get("hits", []):
            f = v["videos"].get("large") or v["videos"].get("medium")
            if f and f.get("url"):
                out.append({"kaynak": "pixabay", "ad": f"pixabay_{v['id']}.mp4", "tur": "video", "url": v.get("pageURL"),
                            "indir": f["url"], "en": f.get("width"), "boy": f.get("height"), "yazar": v.get("user", ""),
                            "lisans": "Pixabay Content License", "lisans_url": "https://pixabay.com/service/license-summary/"})
    if tur in ("foto", "hepsi"):
        d = _json("https://pixabay.com/api/?" + urllib.parse.urlencode({"key": k, "q": sorgu, "per_page": max(3, adet),
                                                                     "orientation": "vertical", "image_type": "photo"}))
        for p in d.get("hits", []):
            out.append({"kaynak": "pixabay", "ad": f"pixabay_{p['id']}.jpg", "tur": "foto", "url": p.get("pageURL"),
                        "indir": p.get("largeImageURL"), "en": p.get("imageWidth"), "boy": p.get("imageHeight"),
                        "yazar": p.get("user", ""), "lisans": "Pixabay Content License",
                        "lisans_url": "https://pixabay.com/service/license-summary/"})
    return out[:adet]


ARAYICILAR = {"commons": commons_ara, "pexels": pexels_ara, "pixabay": pixabay_ara}


def ara(sorgu, tur="hepsi", adet=12, kaynaklar=("commons", "pexels", "pixabay")):
    out = []
    for k in kaynaklar:
        try:
            out += ARAYICILAR[k](sorgu, tur, adet)
        except Exception as e:  # bir kaynak çökerse diğerleri sürsün
            kod = getattr(e, "code", None)
            print(f"  ! {k}: {type(e).__name__}" + (f" ({kod})" if isinstance(kod, int) else ""), file=sys.stderr)
    return out


def indir(sonuclar, hedef):
    os.makedirs(hedef, exist_ok=True)
    kunye_yol = os.path.join(hedef, "KAYNAKLAR.md")
    yeni = []
    for r in sonuclar:
        ad = _dosya_adi(r["ad"])
        uzanti = os.path.splitext(urllib.parse.urlparse(r["indir"]).path)[1] or (".mp4" if r["tur"] == "video" else ".jpg")
        if not ad.lower().endswith(uzanti.lower()):
            ad = os.path.splitext(ad)[0] + uzanti
        yol = os.path.join(hedef, ad)
        if not os.path.exists(yol):
            with open(yol + ".part", "wb") as fh:
                fh.write(_get(r["indir"]))
            os.replace(yol + ".part", yol)
        r = dict(r, dosya=ad)
        with open(yol + ".lisans.json", "w", encoding="utf-8") as fh:
            json.dump(r, fh, ensure_ascii=False, indent=1)
        yeni.append(r)
    eski = open(kunye_yol, encoding="utf-8").read() if os.path.exists(kunye_yol) else "# Stok görüntü künyeleri\n\n"
    for r in yeni:
        satir = f"- **{r['dosya']}** — {r.get('yazar') or '?'} · {r.get('lisans')} · {r.get('url')}\n"
        if r["dosya"] not in eski:
            eski += satir
    open(kunye_yol, "w", encoding="utf-8").write(eski)
    return yeni


def video_mp4e(yol, en_uzun=1920):
    """webm/mkv → H.264 mp4 (render hızlı ve sorunsuz olsun)."""
    from .temel import ffmpeg
    if yol.lower().endswith(".mp4"):
        return yol
    cik = os.path.splitext(yol)[0] + ".mp4"
    if not os.path.exists(cik):
        subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", yol, "-vf",
                        f"scale='if(gt(iw,ih),min({en_uzun},iw),-2)':'if(gt(iw,ih),-2,min({en_uzun},ih))'",
                        "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-an", cik], check=True)
    return cik


def url_indir(url, hedef):
    """yt-dlp ile tek video (kullanıcının hakkı olan / izinli içerik)."""
    os.makedirs(hedef, exist_ok=True)
    cmd = [sys.executable, "-m", "yt_dlp", "-f", "bv*[height<=1920]+ba/b[height<=1920]/b", "--merge-output-format", "mp4",
           "-o", os.path.join(hedef, "%(title).60s_%(id)s.%(ext)s"), "--no-playlist", "--write-info-json", url]
    subprocess.run(cmd, check=True)
