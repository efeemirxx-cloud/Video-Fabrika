# -*- coding: utf-8 -*-
"""Kalite kapısının ek kontrolleri (fabrika/kalite.py çağırır; tek başına da kullanılır).

- animasyon altyazısı: markanın CapCut'tan ölçülmüş özelliği (marka.json › animasyon_altyazi) birebir mi
  (font, boyut, renk, gölge, konum, altta siyah degrade, vurgu kuralı, parça süresi, satır uzunluğu, fps)
- Reels güvenli alan: yazılar Instagram/TikTok'un alt açıklama ve sağ düğme alanında mı
- profil ızgarası: 9:16 kapağı ve 4:5 gönderi ızgarada 3:4 kırpılınca yazı kesiliyor mu
- Türkçe harf: kullanılan fontta ı İ ğ Ğ ş Ş ç Ç ö Ö ü Ü (ve metindeki her harf) var mı (yoksa motor yedek fonta düşer)
- kontrast: yazının arkasındaki zemin yazıyı okutuyor mu (kare örneklenir)
- marka rengi kayması: kapanış kartında / görselde markanın rengine YAKIN ama aynı olmayan baskın renk
- bulanık ve titrek kare
- seslendirme: konuşma yazıya dökülür, metinle karşılaştırılır (yanlış kelime, eksik isim → HATA)
  (faster-whisper kuruluysa yerelde; değilse ElevenLabs anahtarı varsa ElevenLabs Speech-to-Text; ikisi de yoksa atlanır)
- yazım: sık yapılan Türkçe yazım hataları, marka adının yanlış/Türkçe harfsiz yazılışı
- revizyon karşılaştırma: iki sürümün yan yana kareleri + ekran yazısı farkı (karsilastir())
"""
import difflib
import json
import os
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
import re
import subprocess
import sys

import numpy as np

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VF = os.path.join(KOK, "video-fabrika")
TR_HARFLER = "ıİğĞşŞçÇöÖüÜ"
YAZI_TIPLERI = ("yazi", "yazi_yigin", "etiket", "altyazi", "bilgi", "alt_bant")


def _ff(ad="ffmpeg"):
    try:
        from kalite import ffmpeg_yol
        return ffmpeg_yol(ad)
    except Exception:
        return ad


def kucuk(s):
    return (s or "").replace("I", "ı").replace("İ", "i").lower()


def _katlama(s):
    return kucuk(s).translate(str.maketrans("ıiğşçöüâî", "iigscouai"))


# ------------------------------------------------------------------ kurgu.json yardımcıları
def kurgu_bul(yol, *, eskiye_izin=True):
    """Çıktının kurgu anlık görüntüsü, varsa güvenilir eski biçim."""
    anlik = os.fspath(yol) + ".kurgu.json"
    if os.path.isfile(anlik):
        with open(anlik, encoding="utf-8") as f:
            kd = json.load(f)
        if kd.get("_vf_cikti_imzasi"):
            st = os.stat(yol)
            if kd["_vf_cikti_imzasi"] != [st.st_size, st.st_mtime_ns]:
                return None
        return kd
    if not eskiye_izin or not os.path.isfile(yol):
        return None
    zaman = os.path.getmtime(yol)
    for aday in (os.path.join(os.path.dirname(yol), "..", "kurgu.json"), os.path.join(os.path.dirname(yol), "kurgu.json")):
        if os.path.isfile(aday) and os.path.getmtime(aday) <= zaman:
            with open(aday, encoding="utf-8") as f:
                return json.load(f)
    return None


def _metinler(k):
    """katmanın ekranda yazan metinleri (yıldız işaretleri temizlenmiş)"""
    out = []
    for a in ("metin", "baslik", "alt", "ust", "ek"):
        if isinstance(k.get(a), str):
            out.append(k[a])
    for s in k.get("satirlar", []) or []:
        if isinstance(s, str):
            out.append(s)
    for p in k.get("parcalar", []) or []:
        if isinstance(p, str):
            out.append(p)
        elif isinstance(p, list) and len(p) >= 3:
            out.append(p[2])
    if k.get("kelimeler"):
        out.append(" ".join(w[2] for w in k["kelimeler"]))
    return [re.sub(r"\*", "", x) for x in out if x]


def _yazi_katmanlari(kd, m=None):
    """yazı katmanları; animasyon altyazısında konum/boyut/genişlik markanın özelliğinden doldurulur"""
    out = []
    sp = (m or {}).get("animasyon_altyazi") or {}
    for k in (kd or {}).get("katmanlar", []):
        if k.get("tip") not in YAZI_TIPLERI:
            continue
        if k.get("tip") == "altyazi":
            k = dict(k)
            if k.get("stil") == "animasyon" and sp:
                k.setdefault("konum", [0.5, sp.get("konum_y", 0.79)])
                k.setdefault("boyut", sp.get("boyut", 72))
                k.setdefault("maks_en", sp.get("maks_en", 0.82))
            k.setdefault("konum", [0.5, 0.7])
        out.append(k)
    return out


def animasyon_mu(kd, yol=""):
    if not kd:
        return False
    if kd.get("tur") == "animasyon" or "animasyon" in str(kd.get("konsept", "")):
        return True
    if any(k.get("tip") == "altyazi" and k.get("stil") == "animasyon" for k in kd.get("katmanlar", [])):
        return True
    return os.sep + "animasyon" in os.path.abspath(yol).lower()


# ------------------------------------------------------------------ kare okuma
def _olcu(yol):
    r = subprocess.run([_ff("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", yol], capture_output=True, text=True)
    d = json.loads(r.stdout or "{}")
    s = (d.get("streams") or [{}])[0]
    return int(s.get("width", 0)), int(s.get("height", 0)), float(d.get("format", {}).get("duration", 0) or 0)


def kare(yol, t, en=540):
    """t saniyedeki kare → RGB numpy (genişlik en)"""
    w, h, _ = _olcu(yol)
    boy = int(round(h * en / max(1, w) / 2) * 2)
    r = subprocess.run([_ff(), "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", yol, "-frames:v", "1",
                        "-vf", f"scale={en}:{boy}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if len(r.stdout) < en * boy * 3:
        return None
    return np.frombuffer(r.stdout[:en * boy * 3], np.uint8).reshape(boy, en, 3)


def _akis(yol, fps, en, gri=True):
    """bütün videoyu tek geçişte küçük karelere oku → (N,H,W) dizisi"""
    w, h, _ = _olcu(yol)
    boy = int(round(h * en / max(1, w) / 2) * 2)
    r = subprocess.run([_ff(), "-v", "error", "-i", yol, "-vf", f"fps={fps},scale={en}:{boy}", "-f", "rawvideo",
                        "-pix_fmt", "gray" if gri else "rgb24", "-"], capture_output=True)
    n = len(r.stdout) // (en * boy * (1 if gri else 3))
    a = np.frombuffer(r.stdout[:n * en * boy * (1 if gri else 3)], np.uint8)
    return a.reshape((n, boy, en) if gri else (n, boy, en, 3))


def _lum(rgb):
    c = np.asarray(rgb, np.float32) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _lab(rgb):
    c = np.asarray(rgb, np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


# ------------------------------------------------------------------ 1. animasyon altyazısı (CapCut birebir)
def animasyon_altyazi_denetle(kd, m, yol="", ad="kurgu.json"):
    b = []

    def ekle(sev, mesaj):
        b.append({"seviye": sev, "kontrol": "animasyon altyazısı", "mesaj": mesaj, "nerede": ad})

    if not animasyon_mu(kd, yol):
        return b
    sp = (m or {}).get("animasyon_altyazi")
    if not sp:
        ekle("UYARI", "markada animasyon_altyazi tanımı yok (marka.json): altyazı stilini kullanıcıya sor")
        return b
    kat = kd.get("katmanlar", [])
    alt = [k for k in kat if k.get("tip") == "altyazi"]
    if not alt:
        ekle("HATA", "animasyonda altyazı yok: markanın bütün animasyonları konuşma altyazılı (stil.md › Animasyon)")
        return b
    for k in alt:
        if k.get("stil") != "animasyon":
            ekle("HATA", "altyazı katmanı \"stil\":\"animasyon\" değil: CapCut'taki font/gölge/konum yerine stilin altyazısı çıkar")
        for anahtar in ("aile", "renk", "golge", "kontur", "vurgu_renk"):
            if anahtar in k:
                ekle("HATA", f"altyazı katmanı '{anahtar}' ile markanın animasyon altyazısını eziyor (birebir kalmalı)")
        if "boyut" in k:
            lo, hi = sp.get("boyut_aralik", [sp["boyut"] * 0.95, sp["boyut"] * 1.05])
            if not (lo - 0.5 <= float(k["boyut"]) <= hi + 0.5):
                ekle("HATA", f"altyazı boyutu {k['boyut']} px, markada {lo:g}–{hi:g} px")
        if k.get("konum") and abs(float(k["konum"][1]) - sp.get("konum_y", 0.79)) > 0.025:
            ekle("UYARI", f"altyazı yüksekliği %{float(k['konum'][1]) * 100:.0f}, markada %{sp.get('konum_y', 0.79) * 100:.0f}")
        if k.get("kelimeler"):
            ekle("HATA", "kelime kelime vurgulu altyazı: markanın animasyonlarında parça altyazı (düz kesme) var")
    parcalar = [p for k in alt for p in k.get("parcalar", [])]
    kisa, uzun, satir_uzun, noktali, buyuk, coklu_vurgu, yasak_vurgu = 0, 0, [], 0, 0, [], 0
    lo, hi = sp.get("parca_sn", [0.4, 3.2])
    sinir = sp.get("satir_karakter_maks", 30) * sp.get("satir_maks", 2) + 4
    for p in parcalar:
        sure, metin = p[1] - p[0], p[2]
        kisa += sure < lo - 0.05
        uzun += sure > hi + 0.05
        duz = metin.replace("*", "")
        if len(duz) > sinir:
            satir_uzun.append(duz[:40])
        noktali += duz.rstrip().endswith(".")
        buyuk += duz.isupper() and len(duz) > 4
        if "*" in metin:
            if not sp.get("vurgu_renk"):
                yasak_vurgu += 1
            elif metin.count("*") > 2 * sp.get("vurgu_obek_maks", 1):
                coklu_vurgu.append(duz[:40])
    if kisa or uzun:
        ekle("UYARI", f"{kisa} parça {lo:g} sn'den kısa, {uzun} parça {hi:g} sn'den uzun (markada {lo:g}–{hi:g} sn, ort. {sp.get('parca_ort_sn', '?')})")
    if satir_uzun:
        ekle("UYARI", f"{len(satir_uzun)} parça {sinir} karakterden uzun (en çok {sp.get('satir_maks', 2)} satır): «{satir_uzun[0]}…»")
    if noktali:
        ekle("UYARI", f"{noktali} parça noktayla bitiyor (markanın altyazılarında nokta yok)")
    if buyuk:
        ekle("UYARI", f"{buyuk} parça TAMAMEN BÜYÜK harf (markada küçük harfle cümle düzeni)")
    if yasak_vurgu:
        ekle("HATA", f"{yasak_vurgu} parçada *vurgu* var ama bu markanın animasyon altyazısında renkli vurgu yok")
    if coklu_vurgu:
        ekle("UYARI", f"satır başına birden çok vurgu öbeği: «{coklu_vurgu[0]}» (kural: {sp.get('vurgu_kurali', 'tek anahtar kelime')[:80]})")
    kar = [k for k in kat if k.get("tip") == "alt_karartma"]
    if not kar:
        ekle("HATA", "altyazı arkasındaki hafif siyah degrade yok: {\"tip\":\"alt_karartma\"} katmanı ekle")
    elif parcalar:
        ilk, son = min(p[0] for p in parcalar), max(p[1] for p in parcalar)
        if not any(float(k.get("bas", 0)) <= ilk + 0.05 and float(k.get("son", 0)) >= son - 0.05 for k in kar):
            ekle("UYARI", f"alt karartma bütün altyazıları ({ilk:.1f}–{son:.1f} sn) kapsamıyor")
        for k in kar:
            for a_ in ("bas_y", "alt_opaklik"):
                if a_ in k:
                    ekle("UYARI", f"alt_karartma '{a_}' markanın ölçülen değerini eziyor")
    fps = (kd.get("format") or {}).get("fps")
    hedef = (sp.get("kurgu") or {}).get("fps")
    if fps and hedef and abs(float(fps) - float(hedef)) > 0.5:
        ekle("UYARI", f"{fps} fps; markanın animasyonları {hedef} fps")
    if not b:
        ekle("BİLGİ", f"CapCut altyazı özelliğine uygun ({len(parcalar)} parça, {', '.join(sp['aile'])} {sp['boyut']} px)")
    return b


# ------------------------------------------------------------------ 2. güvenli alan + profil ızgarası
def guvenli_alan_denetle(kd, olcu=(1080, 1920), ad="kurgu.json", m=None):
    b = []
    W, H = olcu
    if not kd or H / max(1, W) < 1.6:  # yalnız dikey (9:16)
        return b

    def ekle(sev, kontrol, mesaj):
        b.append({"seviye": sev, "kontrol": kontrol, "mesaj": mesaj, "nerede": ad})

    for k in _yazi_katmanlari(kd, m):
        konum = k.get("konum")
        if not konum:
            continue
        x, y = float(konum[0]), float(konum[1])
        boy = float(k.get("boyut", 72)) / 1920
        satir = max(1, len(k.get("satirlar", []) or []))
        yari = boy * satir * 0.6
        metin = (_metinler(k) or [""])[0][:30]
        alt_ucu, ust_ucu = y + yari, y - yari
        if alt_ucu > 0.88:
            ekle("HATA", "Reels güvenli alan", f"«{metin}» alt kenarı %{alt_ucu * 100:.0f}: Instagram/TikTok açıklaması ve kullanıcı adı altında kalır (≤ %88)")
        elif alt_ucu > 0.85:
            ekle("UYARI", "Reels güvenli alan", f"«{metin}» alt kenarı %{alt_ucu * 100:.0f}: alt yazı alanına çok yakın")
        if ust_ucu < 0.06:
            ekle("UYARI", "Reels güvenli alan", f"«{metin}» üst kenarı %{ust_ucu * 100:.0f}: üst çubuk altında kalabilir")
        sag = x + float(k.get("maks_en", 0.84)) / 2
        if 0.45 < y < 0.88 and x > 0.6 and sag > 0.9:
            ekle("UYARI", "Reels güvenli alan", f"«{metin}» sağ kenarı %{sag * 100:.0f}: beğeni/yorum düğmeleriyle çakışır")
        # profil ızgarası: kapak (ilk 1 sn) 3:4 ortadan kırpılır → y %12.5–%87.5 görünür
        if float(k.get("bas", 0)) < 1.0 and (ust_ucu < 0.135 or alt_ucu > 0.865):
            ekle("UYARI", "profil ızgarası", f"açılış yazısı «{metin}» profil ızgarasında (3:4) kesilir: %13.5–%86.5 içinde tut")
    return b


def izgara_gorsel_denetle(yol):
    """4:5 gönderi ızgarada 3:4 görünür (her yandan %3.1 kırpılır): kenar şeridinde yazı/ayrıntı var mı"""
    from PIL import Image
    im = Image.open(yol).convert("L")
    w, h = im.size
    oran = w / h
    if not (0.78 <= oran <= 0.82):
        return []
    a = np.asarray(im, np.float32)
    kirp = int(round((w - h * 0.75) / 2))
    if kirp < 4:
        return []
    kenar = np.concatenate([a[:, :kirp], a[:, -kirp:]], 1)
    gx = np.abs(np.diff(kenar, axis=1)).mean()
    orta = np.abs(np.diff(a[:, kirp:-kirp], axis=1)).mean()
    if gx > max(6.0, orta * 0.8):
        return [{"seviye": "UYARI", "kontrol": "profil ızgarası", "mesaj": f"4:5 görselin sol/sağ {kirp} px şeridinde ayrıntı var: "
                 "profil ızgarasında (3:4) kesilir, yazı ve logo bu şeridin dışında olmalı", "nerede": os.path.basename(yol)}]
    return []


# ------------------------------------------------------------------ 3. Türkçe harf kapsamı
def _font_yolu(aile):
    sys.path.insert(0, VF)
    try:
        from motor import yazi as Y
        ys = Y._dosyalar(aile)
        return ys[0] if ys else None
    except Exception:
        return None


def _cmap(yol):
    from fontTools.ttLib import TTFont
    f = TTFont(yol, lazy=True, fontNumber=0)
    return set(chr(c) for c in f.getBestCmap() or {})


def font_turkce_denetle(kd, m, ad="kurgu.json"):
    b = []
    metin = "".join("".join(_metinler(k)) for k in _yazi_katmanlari(kd))
    gerekli = set(TR_HARFLER) | {c for c in metin if c.isalpha()}
    aileler = {}
    for rol, v in ((m or {}).get("yazi") or {}).items():
        if isinstance(v, dict) and v.get("aile"):
            aileler[v["aile"][0]] = f"marka.json › yazi.{rol}"
    sp = (m or {}).get("animasyon_altyazi") or {}
    if sp.get("aile") and animasyon_mu(kd):
        aileler[sp["aile"][0]] = "animasyon_altyazi"
    for k in _yazi_katmanlari(kd):
        for a_ in ([k["aile"]] if isinstance(k.get("aile"), str) else k.get("aile") or [])[:1]:
            aileler[a_] = f"{k.get('tip')} katmanı"
    for aile, nereden in aileler.items():
        yol = _font_yolu(aile)
        if not yol:
            b.append({"seviye": "HATA", "kontrol": "font", "mesaj": f"{aile} ({nereden}) bulunamadı: motor yedek fonta düşer",
                      "nerede": ad})
            continue
        try:
            eksik = sorted(gerekli - _cmap(yol) - set(" "))
        except Exception:
            continue
        tr = [c for c in eksik if c in TR_HARFLER]
        if tr:
            b.append({"seviye": "HATA", "kontrol": "Türkçe harf", "mesaj": f"{aile} fontunda {' '.join(tr)} yok ({nereden}): "
                      "bu harfler yedek fontla çıkar", "nerede": ad})
        elif eksik:
            b.append({"seviye": "UYARI", "kontrol": "font kapsamı", "mesaj": f"{aile} fontunda {' '.join(eksik[:10])} yok", "nerede": ad})
    return b


# ------------------------------------------------------------------ 4. kontrast
def kontrast_denetle(yol, kd, ad=None, m=None):
    b = []
    ad = ad or os.path.basename(yol)
    orneks = []
    for k in _yazi_katmanlari(kd, m):
        if not k.get("konum") or k.get("tip") in ("etiket", "bilgi", "alt_bant"):  # kendi zemin kutusu var
            continue
        if k.get("parcalar"):
            for p in k["parcalar"][:40]:
                orneks.append(((p[0] + p[1]) / 2, k, p[2]))
        elif "bas" in k:
            orneks.append(((float(k["bas"]) + float(k.get("son", float(k["bas"]) + 1))) / 2, k, (_metinler(k) or [""])[0]))
    if not orneks:
        return b
    adim = max(1, len(orneks) // 24)
    zayif = []
    for t, k, metin in orneks[::adim]:
        a = kare(yol, t, 540)
        if a is None:
            continue
        H, W = a.shape[:2]
        x, y = float(k["konum"][0]), float(k["konum"][1])
        yb = float(k.get("boyut", 72)) / 1920 * 0.75
        bolge = a[int(max(0, y - yb) * H):int(min(1, y + yb) * H),
                  int(max(0, x - float(k.get("maks_en", 0.84)) / 2) * W):int(min(1, x + float(k.get("maks_en", 0.84)) / 2) * W)]
        if bolge.size == 0:
            continue
        L = _lum(bolge).ravel()
        yazi = np.percentile(L, 98)
        acik_yazi = yazi > 0.6
        if not acik_yazi:
            continue  # koyu yazıyı güvenle ayıramıyoruz
        zemin = L[L < yazi * 0.8]
        if zemin.size < 50:
            continue
        zm = np.percentile(zemin, 70)
        oran = (yazi + 0.05) / (zm + 0.05)
        if oran < 2.2:
            zayif.append((t, metin[:30], oran))
    if zayif:
        en = min(zayif, key=lambda z: z[2])
        b.append({"seviye": "HATA" if en[2] < 1.6 else "UYARI", "kontrol": "kontrast",
                  "mesaj": f"{len(zayif)} yazıda zemin açık (en kötü {en[0]:.1f} sn «{en[1]}», oran {en[2]:.1f}:1): "
                           "gölge/karartma güçlendir ya da yazıyı taşı", "nerede": ad})
    else:
        b.append({"seviye": "BİLGİ", "kontrol": "kontrast", "mesaj": f"{len(orneks[::adim])} yazı örneğinde zemin yeterli", "nerede": ad})
    return b


# ------------------------------------------------------------------ 5. marka rengi kayması
def _renkler(m):
    out = {}
    for ad_, h in ((m or {}).get("renkler") or {}).items():
        if isinstance(h, str) and re.fullmatch(r"#?[0-9a-fA-F]{6}", h.strip()):
            out[ad_] = h.strip()
    return out


def renk_kaymasi(rgb, m, nerede):
    """baskın doygun renkler markanın rengine YAKIN ama aynı değilse (ΔE 5–18) → kayma"""
    from PIL import Image
    renkler = _renkler(m)
    if not renkler:
        return []
    im = Image.fromarray(np.asarray(rgb, np.uint8)).convert("RGB")
    im.thumbnail((320, 320))
    q = im.quantize(8, method=Image.Quantize.MEDIANCUT)
    pal = np.array(q.getpalette()[:24], np.float64).reshape(-1, 3)
    say = np.bincount(np.asarray(q).ravel(), minlength=8)[:len(pal)] / q.width / q.height
    marka_lab = {k: _lab(np.array(_hex(v), np.float64)) for k, v in renkler.items()}
    b = []
    for c, pay in zip(pal, say):
        if pay < 0.08:
            continue
        mx, mn = c.max(), c.min()
        if mx < 40 or (mx - mn) / max(1, mx) < 0.25:
            continue  # nötr/karanlık
        lab = _lab(c)
        ad_, de = min(((k, float(np.linalg.norm(lab - v))) for k, v in marka_lab.items()), key=lambda z: z[1])
        if 5 <= de <= 18:
            b.append({"seviye": "UYARI", "kontrol": "marka rengi", "mesaj": f"baskın renk #{int(c[0]):02x}{int(c[1]):02x}{int(c[2]):02x} "
                      f"(%{pay * 100:.0f}) markanın '{ad_}' rengine ({renkler[ad_]}) yakın ama aynı değil, ΔE {de:.0f}",
                      "nerede": nerede})
    return b


def video_renk_denetle(yol, kd, m):
    b = []
    for k in (kd or {}).get("katmanlar", []):
        if k.get("tip") == "marka_karti":
            a = kare(yol, float(k.get("son", 0)) - 0.25, 540)
            if a is not None:
                b += renk_kaymasi(a, m, f"{os.path.basename(yol)} kapanış kartı")
    return b


# ------------------------------------------------------------------ 6. bulanık / titrek kare
def bulanik_titrek_denetle(yol):
    import cv2
    b = []
    ad = os.path.basename(yol)
    kar = _akis(yol, 2, 360)
    if len(kar) >= 6:
        net = np.array([cv2.Laplacian(f, cv2.CV_64F).var() for f in kar])
        ort = np.median(net)
        kotu = [i / 2 for i, v in enumerate(net) if v < ort * 0.28 and v < 60]
        # tek örneklik düşüş geçiş bulanıklığıdır (whoosh/blur geçişi); en az iki ardışık örnek (≥ 1 sn) aranır
        kotu = [t for t in kotu if (t - 0.5) in kotu or (t + 0.5) in kotu]
        if kotu:
            araliklar, bas, onceki = [], kotu[0], kotu[0]
            for t in kotu[1:] + [None]:
                if t is None or t - onceki > 0.6:
                    araliklar.append((bas, onceki))
                    if t is not None:
                        bas = t
                if t is not None:
                    onceki = t
            uzun = [(s, e) for s, e in araliklar if e - s >= 0.9]
            b.append({"seviye": "UYARI", "kontrol": "bulanık kare",
                      "mesaj": f"{len(kotu)} örnekte netlik çok düşük: " + ", ".join(f"{s:.1f}–{e + 0.5:.1f} sn" for s, e in araliklar[:6])
                               + (" (geçiş bulanıklığı değilse kaynağı değiştir)" if not uzun else " — 1 sn'den uzun bulanık bölüm var"),
                      "nerede": ad})
    kar = _akis(yol, 12, 240)
    if len(kar) >= 12:
        kay = []
        for f0, f1 in zip(kar[:-1], kar[1:]):
            (dx, dy), r = cv2.phaseCorrelate(np.float32(f0), np.float32(f1))
            kay.append((dx, dy) if r >= 0.3 and abs(dx) < 40 and abs(dy) < 40 else (np.nan, np.nan))  # kesme → yok say
        d = np.array(kay)
        # yüksek frekanslı artık: her ölçüm, komşularının ortancasından ne kadar sapıyor (kesmeler NaN → komşu sayılmaz).
        # Düzgün kaydırma, hızlanan kaydırma ve zoom'da artık küçüktür; el sarsıntısında yön sürekli değişir.
        art = np.full(len(d), np.nan)
        for i in range(1, len(d) - 1):
            ucl = d[i - 1:i + 2]
            if not np.isnan(ucl).any():
                art[i] = np.abs(d[i] - np.median(ucl, 0)).sum()
        titrek = []
        p_ = 12  # 1 sn
        for i in range(0, len(d) - p_, p_ // 2):
            w = art[i:i + p_]
            w = w[~np.isnan(w)]
            if len(w) >= p_ * 0.6 and w.mean() > 1.5:  # 240 px'te 1.5 px ≈ 1080'de ~7 px kare-kare sarsıntı
                titrek.append((i / 12, float(w.mean())))
        if titrek:
            b.append({"seviye": "UYARI", "kontrol": "titrek kare",
                      "mesaj": "sarsıntılı bölüm: " + ", ".join(f"{t:.1f} sn" for t, _ in titrek[:6])
                               + " (stabilize et ya da başka çekim)", "nerede": ad})
    return b


# ------------------------------------------------------------------ 7. seslendirme → yazı → metinle karşılaştır
def _senaryo(yol, kd):
    for aday in ("senaryo.txt", "seslendirme.txt", "metin.txt"):
        for kl in (os.path.dirname(yol), os.path.join(os.path.dirname(yol), "..")):
            p = os.path.join(kl, aday)
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    return f.read(), aday
    s = (kd or {}).get("seslendirme") or {}
    if isinstance(s, dict) and s.get("metin"):
        return s["metin"], "kurgu.json › seslendirme.metin"
    alt = [p[2] for k in (kd or {}).get("katmanlar", []) if k.get("tip") == "altyazi" for p in k.get("parcalar", [])]
    alt += [" ".join(w[2] for w in k["kelimeler"]) for k in (kd or {}).get("katmanlar", []) if k.get("tip") == "altyazi" and k.get("kelimeler")]
    if alt:
        return " ".join(alt).replace("*", ""), "altyazı metni"
    return None, None


def yaziya_dok(yol):
    """→ (metin, yöntem) ya da (None, neden)"""
    import konusma as KN

    if os.environ.get("VF_WHISPER") == "0":
        return None, "yerel konuşma tanıma kapalı"
    if KN.var_mi():
        return " ".join(w["k"] for w in KN.dok(yol)), "yerel Whisper"
    if os.environ.get("VF_KALITE_BULUT_STT") != "1":
        return None, "yerel Whisper modeli veya kütüphanesi eksik"
    anahtar = None
    try:
        sys.path.insert(0, os.path.join(KOK, "fabrika"))
        import anahtar as A
        anahtar = A.oku("elevenlabs")
    except Exception:
        anahtar = os.environ.get("ELEVENLABS_API_KEY")
    if not anahtar:
        return None, "yerel Whisper kullanılamıyor ve ElevenLabs anahtarı yok"
    import tempfile
    import urllib.request
    import uuid
    ses = os.path.join(tempfile.gettempdir(), f"vf_stt_{uuid.uuid4().hex}.mp3")
    subprocess.run([_ff(), "-v", "error", "-y", "-i", yol, "-vn", "-ac", "1", "-b:a", "96k", ses], check=True)
    try:
        sinir = uuid.uuid4().hex
        with open(ses, "rb") as f:
            veri = f.read()
        govde = b"".join([
            f"--{sinir}\r\nContent-Disposition: form-data; name=\"model_id\"\r\n\r\nscribe_v1\r\n".encode(),
            f"--{sinir}\r\nContent-Disposition: form-data; name=\"language_code\"\r\n\r\ntur\r\n".encode(),
            f"--{sinir}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"ses.mp3\"\r\nContent-Type: audio/mpeg\r\n\r\n".encode(),
            veri, f"\r\n--{sinir}--\r\n".encode()])
        req = urllib.request.Request("https://api.elevenlabs.io/v1/speech-to-text", data=govde, method="POST",
                                     headers={"xi-api-key": anahtar, "Content-Type": f"multipart/form-data; boundary={sinir}"})
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode("utf-8")).get("text", ""), "ElevenLabs Speech-to-Text"
    finally:
        try:
            os.remove(ses)
        except OSError:
            pass


def _kelimeler(s):
    return re.findall(r"[^\W_]+", kucuk(re.sub(r"['’`]", "", s or "")))  # kesme işareti eki köke bağlar: kliniği'ne → kliniğine


def seslendirme_denetle(yol, kd, m, metin_kaynak=None, transkript=None):
    ad = os.path.basename(yol)
    senaryo, kaynak = metin_kaynak or _senaryo(yol, kd)
    if not senaryo:
        return []
    if transkript is None:
        try:
            transkript, yontem = yaziya_dok(yol)
        except Exception as e:
            return [{"seviye": "UYARI", "kontrol": "seslendirme", "mesaj": f"yazıya dökülemedi ({type(e).__name__})", "nerede": ad}]
        if transkript is None:
            return [{"seviye": "UYARI", "kontrol": "seslendirme", "mesaj": f"karşılaştırma atlandı: {yontem}", "nerede": ad}]
    else:
        yontem = "verilen transkript"
    s, t = _kelimeler(senaryo), _kelimeler(transkript)
    if not t:
        return [{"seviye": "HATA", "kontrol": "seslendirme", "mesaj": "seste konuşma bulunamadı", "nerede": ad}]
    sm = difflib.SequenceMatcher(None, s, t, autojunk=False)
    hata, farklar = 0, []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        if _katlama("".join(s[i1:i2])) == _katlama("".join(t[j1:j2])):
            continue  # yalnız bitişik/ayrı yazım farkı (örnekklinik ↔ örnek klinik): ses doğru
        hata += max(i2 - i1, j2 - j1)
        farklar.append((" ".join(s[i1:i2]) or "—", " ".join(t[j1:j2]) or "—"))
    wer = hata / max(1, len(s))
    # isimler: senaryoda büyük harfle başlayan (cümle başı değil) kelimeler + marka adı
    isim = set()
    for x in re.finditer(r"(?<![.!?]\s)(?<!^)\b([A-ZÇĞİÖŞÜ][\wçğıöşü']+)", senaryo.strip()):
        isim.add(_kelimeler(x.group(1).split("'")[0])[0] if _kelimeler(x.group(1).split("'")[0]) else "")
    for a_ in ((m or {}).get("kisa_ad"), (m or {}).get("ad")):
        if a_:
            isim |= set(w for w in _kelimeler(a_) if len(w) > 3)
    bitisik = _katlama("".join(t))
    metin_bitisik = _katlama("".join(s))
    eksik_isim = sorted(w for w in isim if w and _katlama(w) in metin_bitisik and _katlama(w) not in bitisik)
    b = []
    sev = "HATA" if wer > 0.15 or eksik_isim else ("UYARI" if wer > 0.06 else "BİLGİ")
    mesaj = f"metne uyum %{(1 - wer) * 100:.0f} ({yontem}; metin: {kaynak})"
    if farklar:
        mesaj += "; farklar: " + "; ".join(f"«{a}» → «{c}»" for a, c in farklar[:6])
    b.append({"seviye": sev, "kontrol": "seslendirme", "mesaj": mesaj, "nerede": ad})
    if eksik_isim:
        b.append({"seviye": "HATA", "kontrol": "seslendirme (isim)",
                  "mesaj": "seste doğru duyulmayan isim: " + ", ".join(eksik_isim) + " → seslendirmeyi düzelt (telaffuz/yazım)", "nerede": ad})
    return b


# ------------------------------------------------------------------ 8. yazım
YAZIM = [
    (r"\bherkez\b", "herkes"), (r"\byanlız", "yalnız"), (r"\byalnış", "yanlış"), (r"\bbirşey", "bir şey"),
    (r"\bherşey", "her şey"), (r"\bhiçbirşey", "hiçbir şey"), (r"\bpekçok\b", "pek çok"), (r"\bmalesef\b", "maalesef"),
    (r"\byada\b", "ya da"), (r"\borjinal", "orijinal"), (r"\bsüpriz", "sürpriz"), (r"\btabiki\b|\btabi ki\b", "tabii ki"),
    (r"\bhaftasonu", "hafta sonu"), (r"\bhergün\b", "her gün"), (r"\bherzaman\b", "her zaman"),
    (r"\byanlızca\b", "yalnızca"), (r"\bşöför", "şoför"), (r"\bfilim\b", "film"),
    (r"\bvede\b", "ve de"), (r"\bbukadar\b", "bu kadar"),
    (r"\bşuan\b", "şu an"), (r"\bherhangibir", "herhangi bir"), (r"\bbiryandan\b", "bir yandan"),
    (r"\bsandoviç|\bsandaviç", "sandviç"), (r"\bkokareç", "kokoreç"),
]


def yazim_denetle(metin, m=None, nerede="metin"):
    b = []
    k = kucuk(metin)
    for desen, dogru in YAZIM:
        if not dogru:
            continue
        for x in re.finditer(desen, k):
            b.append({"seviye": "UYARI", "kontrol": "yazım", "mesaj": f"«{metin[x.start():x.end()]}» → «{dogru}»", "nerede": nerede})
    if re.search(r"\w\s+[?!]", metin):
        b.append({"seviye": "BİLGİ", "kontrol": "yazım", "mesaj": "soru/ünlem işaretinden önce boşluk var (CapCut altyazılarındaki gibi bilinçliyse sorun değil)",
                  "nerede": nerede})
    # marka adı: Türkçe harfsiz ya da bir harf yanlış yazılmış mı
    adlar = set()
    for a_ in [(m or {}).get("ad"), (m or {}).get("kisa_ad")] + list((m or {}).get("takma_adlar") or []):
        if isinstance(a_, str):
            adlar |= {w for w in re.findall(r"[^\W\d_]+", a_) if len(w) >= 5}
    gorulen = set()
    for w in re.findall(r"[^\W\d_]+", metin):
        if len(w) < 5 or w in gorulen:
            continue
        for a_ in adlar:
            if kucuk(w) == kucuk(a_):
                break
            if _katlama(w) == _katlama(a_):
                b.append({"seviye": "HATA", "kontrol": "marka adı", "mesaj": f"«{w}» Türkçe harfsiz yazılmış → «{a_}»", "nerede": nerede})
                gorulen.add(w)
                break
            if abs(len(w) - len(a_)) <= 1 and difflib.SequenceMatcher(None, kucuk(w), kucuk(a_)).ratio() >= 0.88:
                b.append({"seviye": "UYARI", "kontrol": "marka adı", "mesaj": f"«{w}» marka adına çok benziyor: «{a_}» mı olmalı?",
                          "nerede": nerede})
                gorulen.add(w)
                break
    return b


# ------------------------------------------------------------------ hepsi (video)
def video_ek(yol, m, olcu=(1080, 1920), ses_var=True):
    kd = kurgu_bul(yol)
    b = []
    adlar = [("animasyon altyazısı", lambda: animasyon_altyazi_denetle(kd, m, yol)),
             ("güvenli alan", lambda: guvenli_alan_denetle(kd, olcu, m=m)),
             ("font", lambda: font_turkce_denetle(kd, m) if kd else []),
             ("kontrast", lambda: kontrast_denetle(yol, kd, m=m) if kd else []),
             ("marka rengi", lambda: video_renk_denetle(yol, kd, m)),
             ("bulanık/titrek", lambda: bulanik_titrek_denetle(yol)),
             ("seslendirme", lambda: seslendirme_denetle(yol, kd, m) if ses_var and kd else []),
             ("ses", lambda: ses_denetle(yol, kd, m) if ses_var else []),
             ("ilk saniye", lambda: ilk_saniye_denetle(yol, kd)),
             ("dışa aktarım", lambda: disa_aktarim_denetle(yol)),
             ("logo", lambda: logo_denetle(yol, kd, m)),
             ("seride tekrar", lambda: seri_tekrar_denetle(yol, kd)),
             ("YZ klip", lambda: yz_klip_denetle(yol, kd, m))]
    for ad_, f in adlar:
        try:
            b += f()
        except Exception as e:  # tek kontrolün çökmesi kapıyı durdurmasın, ama görünsün
            b.append({"seviye": "UYARI", "kontrol": ad_, "mesaj": f"kontrol çalışmadı: {type(e).__name__}: {e}", "nerede": os.path.basename(yol)})
    return b


def gorsel_ek(yol, m):
    from PIL import Image
    b = []
    try:
        b += izgara_gorsel_denetle(yol)
        b += renk_kaymasi(np.asarray(Image.open(yol).convert("RGB")), m, os.path.basename(yol))
    except Exception as e:
        b.append({"seviye": "UYARI", "kontrol": "görsel", "mesaj": f"kontrol çalışmadı: {e}", "nerede": os.path.basename(yol)})
    return b


# ------------------------------------------------------------------ revizyon karşılaştırma
def karsilastir(eski, yeni, cikti=None, n=6):
    """iki sürümün aynı anlardaki kareleri yan yana (üst: eski, alt: yeni) + ekran yazısı farkı → (jpg yolu, fark listesi)"""
    from PIL import Image, ImageDraw
    _, _, s1 = _olcu(eski)
    _, _, s2 = _olcu(yeni)
    zaman = [min(s1, s2) * (i + 0.5) / n for i in range(n)]
    satir = []
    for yol, sure in ((eski, s1), (yeni, s2)):
        ims = []
        for t in zaman:
            a = kare(yol, t * sure / min(s1, s2), 270)
            ims.append(Image.fromarray(a) if a is not None else Image.new("RGB", (270, 480), (30, 30, 30)))
        satir.append(ims)
    h = max(im.height for r in satir for im in r)
    pano = Image.new("RGB", (n * 280 + 10, 2 * (h + 30) + 10), (24, 24, 24))
    d = ImageDraw.Draw(pano)
    from PIL import ImageFont
    try:
        fnt = ImageFont.truetype(_font_yolu("Bozon Bold") or "arial.ttf", 15)
    except OSError:
        fnt = ImageFont.load_default()
    for r, (ims, etiket) in enumerate(zip(satir, ("ÖNCEKİ: " + os.path.relpath(eski, KOK), "YENİ: " + os.path.relpath(yeni, KOK)))):
        d.text((10, r * (h + 30) + 6), etiket, fill=(230, 230, 230), font=fnt)
        for i, im in enumerate(ims):
            pano.paste(im, (10 + i * 280, r * (h + 30) + 26))
    cikti = cikti or os.path.splitext(yeni)[0] + ".karsilastirma.jpg"
    pano.save(cikti, quality=88)

    eski_kurgu = kurgu_bul(eski, eskiye_izin=False)
    yeni_kurgu = kurgu_bul(yeni, eskiye_izin=False)
    karsilastirildi = eski_kurgu is not None and yeni_kurgu is not None
    fark = []
    if karsilastirildi:
        def yazilar(kd):
            return [x for k in _yazi_katmanlari(kd) for x in _metinler(k)]
        fark = [x for x in difflib.unified_diff(yazilar(eski_kurgu), yazilar(yeni_kurgu), "önceki", "yeni", lineterm="", n=0)
                if not x.startswith(("---", "+++", "@@"))]
    return cikti, {"sure": [round(s1, 2), round(s2, 2)], "yazi_farki": fark, "yazi_karsilastirildi": karsilastirildi}


# ================================================================== 2. tur: ses, ilk saniye, dışa aktarım, logo, seri, YZ klip
SR = 48000


def _vf_ses():
    sys.path.insert(0, VF)
    from motor import ses as SS
    from motor.temel import coz_yol
    return SS, coz_yol


def _taban(yol, kd=None):
    if kd and isinstance(kd.get("_vf_taban"), str):
        return os.path.abspath(os.path.join(os.path.dirname(yol), kd["_vf_taban"]))
    for aday in (os.path.join(os.path.dirname(yol), ".."), os.path.dirname(yol)):
        if os.path.exists(os.path.join(aday, "kurgu.json")):
            return os.path.abspath(aday)
    return os.path.dirname(os.path.abspath(yol))


def ses_katmanlari(kd, taban, sure):
    """kurgu.json'dan konuşma (seslendirme + sesi açık klipler) ve müzik (kısma dahil) katmanlarını yeniden kurar → (ses, müzik) mono"""
    SS, coz_yol = _vf_ses()
    n = int(round(sure * SR))
    ses = np.zeros((2, n))
    var = False
    v = kd.get("seslendirme") or {}
    seslendirme = np.zeros_like(ses)
    for pc, kazanc_db in SS.seslendirme_parcalari(v):
        x = SS.coz(coz_yol(pc["dosya"], taban), pc.get("giris", 0.0), pc.get("sure"), pc.get("hiz", 1.0)) * SS.db(kazanc_db)
        SS.koy(seslendirme, SS.fade(x, 0.01, 0.03), pc.get("bas", 0.0))
        var |= bool(x.size)
    ses += seslendirme
    for k in kd.get("klipler", []):
        if k.get("ses") is None:
            continue
        uz = float(k["son"]) - float(k["bas"])
        try:
            x = SS.coz(coz_yol(k["kaynak"], taban), float(k.get("giris", 0)), uz, float(k.get("hiz", 1)), temizle=bool(k.get("ses_temizle")))
        except Exception:
            continue
        if x.size:
            x = SS.fade(x[:, :round(uz * SR)], 0.03, 0.03)
            SS.koy(ses, x * SS.db(k["ses"]), float(k["bas"]))
            var = True
    muz = None
    m = kd.get("muzik") or {}
    if m.get("dosya"):
        muz = SS.coz(coz_yol(m["dosya"], taban), m.get("giris", 0.0), sure + 0.1)[:, :n]
        if muz.shape[1] < n:
            muz = np.pad(muz, ((0, 0), (0, n - muz.shape[1])))
        muz = muz * SS.db(m.get("db", 0))
        if np.any(seslendirme):
            g = SS.zarf(seslendirme)
            muz = muz * (1 - g * (1 - SS.db(v.get("kisma_db", -12))))[None, :]
    return (ses.mean(0) if var else None), (muz.mean(0) if muz is not None else None)


def _zarf_db(x, pencere=0.02):
    k = int(SR * pencere)
    n = len(x) // k
    r = np.sqrt((x[:n * k].reshape(n, k) ** 2).mean(1) + 1e-12)
    return 20 * np.log10(r)


def konusma_bolumleri(ses):
    """konuşma katmanından [(başlangıç, bitiş)] (20 ms pencere, tepeye göre -30 dB eşik, 0.25 sn'den kısa boşluklar birleşir)"""
    e = _zarf_db(ses)
    esik = max(-50.0, np.percentile(e, 99) - 30)
    aktif = e > esik
    bol, bas = [], None
    for i, a in enumerate(np.append(aktif, False)):
        if a and bas is None:
            bas = i
        elif not a and bas is not None:
            bol.append([bas * 0.02, i * 0.02])
            bas = None
    birlesik = []
    for b in bol:
        if birlesik and b[0] - birlesik[-1][1] < 0.25:
            birlesik[-1][1] = b[1]
        else:
            birlesik.append(b)
    return [b for b in birlesik if b[1] - b[0] >= 0.15]


def ses_denetle(yol, kd, m=None):
    """altyazı ↔ konuşma eşzamanlılığı, konuşma/müzik farkı, başta sessizlik, kesik bitiş, patlama, klip sesi"""
    b = []
    ad = os.path.basename(yol)

    def ekle(sev, kontrol, mesaj):
        b.append({"seviye": sev, "kontrol": kontrol, "mesaj": mesaj, "nerede": ad})

    # son çıktının sesi
    # tek kanala ORTALAMA ile in: ffmpeg'in "-ac 1" karışımı ortadaki sesi √2 büyütür, tepe 0.89 iken 1.26 görünür (yanlış patlama)
    r = subprocess.run([_ff(), "-v", "error", "-i", yol, "-vn", "-af", "pan=mono|c0=0.5*c0+0.5*c1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout:  # tek kanallı kaynakta pan c1 yok
        r = subprocess.run([_ff(), "-v", "error", "-i", yol, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    cik = np.frombuffer(r.stdout, np.float32).astype(np.float64)
    if cik.size > SR:
        e = _zarf_db(cik)
        ilk = np.argmax(e > -45) * 0.02 if (e > -45).any() else None
        if ilk is None:
            ekle("HATA", "ses", "seste duyulur bir şey yok")
        elif ilk > 0.5:
            ekle("UYARI", "ses başı", f"ses {ilk:.1f} sn sessiz başlıyor: Reels'te ilk an sessiz kalmamalı")
        son = 20 * np.log10(np.sqrt((cik[-int(0.08 * SR):] ** 2).mean()) + 1e-12)
        if son > -28:
            ekle("UYARI", "ses bitişi", f"ses son 80 ms'de hâlâ {son:.0f} dBFS: müzik/ses kesik bitiyor, sona 0.5–1.5 sn azalma ekle")
        kirp = np.abs(cik) >= 0.995
        art = int((kirp[1:] & kirp[:-1]).sum())
        if art > 20:
            ekle("UYARI", "ses patlaması", f"{art} örnekte tam ölçek (clipping): kaynakta ya da karışımda seviye fazla")
    if not kd:
        return b
    taban = _taban(yol, kd)
    sure = float(kd.get("sure") or (cik.size / SR if cik.size else 0))
    # klip sesleri: animasyonda diyalog çoğunlukla klibin kendi sesinde
    anim = animasyon_mu(kd, yol)
    SS, coz_yol = _vf_ses()
    kapali = []
    for i, k in enumerate(kd.get("klipler", [])):
        kay = coz_yol(k.get("kaynak", ""), taban)
        if not kay or not os.path.exists(kay) or os.path.splitext(kay)[1].lower() not in (".mp4", ".mov", ".webm", ".m4v"):
            continue
        p = subprocess.run([_ff("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", kay],
                           capture_output=True, text=True).stdout.strip()
        if not p:
            continue
        if k.get("ses") is None:
            kapali.append(i + 1)
    if anim and kapali and not (kd.get("seslendirme") or {}):
        ekle("UYARI", "klip sesi", f"{len(kapali)} klibin kendi sesi (diyalog olabilir) kurguda kapalı: klip {', '.join(map(str, kapali[:8]))} "
             "→ diyalog klipteyse \"ses\": 0 ver")
    try:
        ses, muz = ses_katmanlari(kd, taban, sure)
    except Exception as e:
        ekle("BİLGİ", "ses katmanları", f"yeniden kurulamadı: {e}")
        return b
    if ses is None:
        return b
    bol = konusma_bolumleri(ses)
    if not bol:
        return b
    # konuşma / müzik farkı
    if muz is not None:
        fark = []
        for s0, s1 in bol:
            a, z = int(s0 * SR), int(s1 * SR)
            vs = 20 * np.log10(np.sqrt((ses[a:z] ** 2).mean()) + 1e-12)
            ms = 20 * np.log10(np.sqrt((muz[a:z] ** 2).mean()) + 1e-12)
            fark.append((vs - ms, s0))
        en = min(fark)
        if en[0] < 6:
            ekle("HATA", "konuşma/müzik", f"{en[1]:.1f} sn: konuşma müziğin yalnız {en[0]:.0f} dB üstünde (≥ 10 dB olmalı) → müziği kıs")
        elif en[0] < 10:
            ekle("UYARI", "konuşma/müzik", f"{en[1]:.1f} sn: konuşma müziğin {en[0]:.0f} dB üstünde (≥ 10 dB önerilir)")
        else:
            ekle("BİLGİ", "konuşma/müzik", f"konuşma müziğin en az {en[0]:.0f} dB üstünde")
    # altyazı ↔ konuşma
    parcalar = [p for k in kd.get("katmanlar", []) if k.get("tip") == "altyazi" for p in k.get("parcalar", [])]
    parcalar += [[w[0], w[1], w[2]] for k in kd.get("katmanlar", []) if k.get("tip") == "altyazi" for w in (k.get("kelimeler") or [])[:1]]
    if parcalar:
        kayik, sessiz = [], []
        for p in parcalar:
            t0, t1 = float(p[0]), float(p[1])
            if sum(max(0, min(t1, s1) - max(t0, s0)) for s0, s1 in bol) < 0.15 * (t1 - t0):
                sessiz.append((t0, p[2]))
        for s0, s1 in bol:
            # bu konuşma bölümüyle örtüşen ilk parça, bölüm başladığında açılmış olmalı (±0.25 sn)
            ortusen = sorted((float(p[0]), p[2]) for p in parcalar if float(p[0]) < s1 and float(p[1]) > s0)
            if not ortusen:
                continue
            t0, metin = ortusen[0]
            fark = t0 - s0
            onceki_devam = any(float(p[0]) < s0 - 0.25 and float(p[1]) >= s0 for p in parcalar)  # önceki cümle sürüyor
            if fark > 0.25 or (fark < -0.25 and not onceki_devam and not any(a_ <= t0 <= z_ for a_, z_ in bol)):
                kayik.append((t0, metin, abs(fark), "geç" if fark > 0 else "erken"))
        kapsanmayan = [(s0, s1) for s0, s1 in bol if s1 - s0 > 0.6 and
                       sum(max(0, min(s1, float(p[1])) - max(s0, float(p[0]))) for p in parcalar) < 0.3 * (s1 - s0)]
        if kayik:
            sev = "HATA" if len(kayik) > max(1, len(parcalar) // 4) else "UYARI"
            ek = max(kayik, key=lambda z: z[2])
            ekle(sev, "altyazı senkronu", f"{len(kayik)}/{len(parcalar)} parça konuşmadan kayık (en kötü {ek[0]:.1f} sn "
                 f"«{ek[1].replace('*', '')[:30]}» {ek[2]:.2f} sn {ek[3]}): konuşma başlarken ±0.25 sn içinde açılmalı")
        if sessiz:
            ekle("UYARI", "altyazı senkronu", f"{len(sessiz)} parça konuşma yokken ekranda: " + ", ".join(f"{t:.1f} sn «{x.replace('*', '')[:20]}»" for t, x in sessiz[:3]))
        if kapsanmayan:
            ekle("UYARI", "altyazı senkronu", f"{len(kapsanmayan)} konuşma bölümünün altyazısı yok: " + ", ".join(f"{a:.1f}–{z:.1f} sn" for a, z in kapsanmayan[:4]))
        if not (kayik or sessiz or kapsanmayan):
            ekle("BİLGİ", "altyazı senkronu", f"{len(parcalar)} parça konuşmayla eşzamanlı (±0.25 sn)")
        # altyazı metni ↔ söylenen (yerel Whisper; hızlı kapıda atlanır)
        if os.environ.get("VF_KALITE_HIZLI") != "1":
            try:
                import konusma as KN
                if KN.var_mi():
                    kel = KN.dok_dizi(ses, SR)
                    yanlis = KN.karsilastir([str(p[2]) for p in parcalar if isinstance(p, (list, tuple)) and len(p) > 2], kel)
                    if yanlis:
                        ekle("UYARI", "altyazı metni", f"{len(yanlis)} parça söylenenle uyuşmuyor: " + "; ".join(
                            f"«{t.replace('*', '')[:28]}» (%{int(o * 100)})" for t, o in yanlis[:4]) + " — döküm: fabrika.py konusma dok")
                    elif kel:
                        ekle("BİLGİ", "altyazı metni", f"altyazı söylenenle uyuşuyor ({len(kel)} kelime döküldü)")
            except Exception as e:
                ekle("BİLGİ", "altyazı metni", f"konuşma dökümü yapılamadı: {e}")
    return b


# ------------------------------------------------------------------ ilk saniye + süre
def acilis_profili(yol, kd=None):
    """İlk 2.5 sn'nin ölçüsü (yayın kaydına da yazılır; ölçülen izlenmeyle sonra ilişkilendirilir):
    ilk kesme, kesme sayısı, hareket, ilk yazının anı, ilk karede yüz."""
    w, h, _ = _olcu(yol)
    boy = int(round(h * 160 / max(1, w) / 2) * 2)
    r = subprocess.run([_ff(), "-v", "error", "-t", "2.5", "-i", yol, "-vf", "fps=12,scale=160:-2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    n = len(r.stdout) // (160 * boy * 3)
    p = {"ilk_kesme": None, "kesme_2sn": 0, "hareket": None, "ilk_yazi": None, "yuz": None}
    if n >= 3:
        kar = np.frombuffer(r.stdout[:n * 160 * boy * 3], np.uint8).reshape(n, boy, 160, 3).astype(np.float32)
        g = kar.mean(axis=3)
        p["hareket"] = round(float(np.mean(np.abs(np.diff(g, axis=0)))), 2)
        hist = [np.histogramdd(k.reshape(-1, 3), bins=(6, 6, 6), range=((0, 256),) * 3)[0].ravel() / (k.size / 3) for k in kar]
        kesme = [i / 12 for i in range(1, n) if 0.5 * np.abs(hist[i] - hist[i - 1]).sum() > 0.45]
        p["ilk_kesme"] = round(kesme[0], 2) if kesme else None
        p["kesme_2sn"] = sum(t <= 2.0 for t in kesme)
    if kd:
        bas = [float(k.get("bas", (k.get("parcalar") or [[99]])[0][0] or 99)) for k in _yazi_katmanlari(kd)]
        p["ilk_yazi"] = round(min(bas), 2) if bas else None
    try:
        import cv2
        mp = os.path.expanduser("~/.videofabrika/modeller/yunet/face_detection_yunet_2023mar.onnx")
        a = kare(yol, 0.1, 480)
        if a is not None and os.path.exists(mp):
            bgr = cv2.cvtColor(np.asarray(a, dtype=np.uint8), cv2.COLOR_RGB2BGR)
            d = cv2.FaceDetectorYN.create(mp, "", (bgr.shape[1], bgr.shape[0]), 0.75)
            _, f = d.detect(bgr)
            p["yuz"] = 0 if f is None else int(len(f))
    except Exception:
        pass
    return p


def ilk_saniye_denetle(yol, kd=None):
    b = []
    ad = os.path.basename(yol)
    _, _, sure = _olcu(yol)
    a = kare(yol, 0.0, 360)
    if a is not None:
        L = _lum(a)
        if L.mean() < 0.03:
            b.append({"seviye": "HATA", "kontrol": "ilk saniye", "mesaj": "ilk kare siyah: akışta ve kapakta boş görünür", "nerede": ad})
        elif L.std() < 0.02:
            b.append({"seviye": "UYARI", "kontrol": "ilk saniye", "mesaj": "ilk kare düz renk: kaydırırken boş görünür", "nerede": ad})
    yazi_var = any(float(k.get("bas", (k.get("parcalar") or [[9]])[0][0])) < 1.0 for k in _yazi_katmanlari(kd)) if kd else False
    kar = []
    r = subprocess.run([_ff(), "-v", "error", "-t", "1.2", "-i", yol, "-vf", "fps=10,scale=180:-2", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True)
    w, h, _ = _olcu(yol)
    boy = int(round(h * 180 / max(1, w) / 2) * 2)
    n = len(r.stdout) // (180 * boy)
    if n >= 3:
        kar = np.frombuffer(r.stdout[:n * 180 * boy], np.uint8).reshape(n, boy, 180).astype(np.float32)
        hareket = float(np.mean(np.abs(np.diff(kar, axis=0))))
        if hareket < 0.8 and not yazi_var:
            b.append({"seviye": "UYARI", "kontrol": "ilk saniye", "mesaj": f"ilk 1 sn'de hareket de yazı da yok (kare farkı {hareket:.1f}): "
                      "izleyici ilk anda kaydırır, açılışa hareket ya da yazı koy", "nerede": ad})
    try:
        pr = acilis_profili(yol, kd)
        parca = [f"ilk kesme {pr['ilk_kesme']:.1f} sn" if pr["ilk_kesme"] is not None else "ilk 2.5 sn tek çekim",
                 f"2 sn'de {pr['kesme_2sn']} kesme", f"hareket {pr['hareket']}" if pr["hareket"] is not None else "",
                 f"ilk yazı {pr['ilk_yazi']:.1f} sn" if pr["ilk_yazi"] is not None else "ilk 2 sn yazısız",
                 f"ilk karede {pr['yuz']} yüz" if pr["yuz"] else ""]
        b.append({"seviye": "BİLGİ", "kontrol": "açılış", "mesaj": "açılış: " + " · ".join(x for x in parca if x), "nerede": ad})
        if pr["ilk_kesme"] is None and (pr["hareket"] or 0) < 1.5 and (pr["ilk_yazi"] is None or pr["ilk_yazi"] > 1.0):
            b.append({"seviye": "UYARI", "kontrol": "açılış", "mesaj": "ilk 2.5 sn durağan (kesme yok, hareket az, yazı geç): "
                      "açılışa en güçlü görüntüyü ya da soruyu koy", "nerede": ad})
    except Exception:
        pass
    if sure < 6:
        b.append({"seviye": "UYARI", "kontrol": "süre", "mesaj": f"{sure:.1f} sn: Reels için çok kısa (en az ~7 sn)", "nerede": ad})
    elif sure > 90:
        b.append({"seviye": "UYARI", "kontrol": "süre", "mesaj": f"{sure:.0f} sn: Reels için uzun (ideal 15–60 sn)", "nerede": ad})
    return b


# ------------------------------------------------------------------ dışa aktarım ayarları
def _atomlar(yol):
    out = []
    with open(yol, "rb") as f:
        boyut = os.path.getsize(yol)
        konum = 0
        while konum + 8 <= boyut and len(out) < 50:
            f.seek(konum)
            bas = f.read(16)
            uz = int.from_bytes(bas[:4], "big")
            tip = bas[4:8].decode("latin-1")
            if uz == 1:
                uz = int.from_bytes(bas[8:16], "big")
            elif uz == 0:
                uz = boyut - konum
            out.append(tip)
            if uz < 8:
                break
            konum += uz
    return out


def disa_aktarim_denetle(yol):
    b = []
    ad = os.path.basename(yol)

    def ekle(sev, mesaj):
        b.append({"seviye": sev, "kontrol": "dışa aktarım", "mesaj": mesaj, "nerede": ad})

    r = subprocess.run([_ff("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", yol], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    p = json.loads(r.stdout or "{}")
    v = next((s for s in p.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in p.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v:
        return b
    w, h = int(v["width"]), int(v["height"])
    br = float(v.get("bit_rate") or 0) or float(p.get("format", {}).get("bit_rate") or 0) - float((a or {}).get("bit_rate") or 0)
    mbps = br / 1e6
    hedef = 8 * (w * h) / (1080 * 1920)
    if mbps and mbps < hedef * 0.6:
        ekle("UYARI", f"görüntü bit hızı {mbps:.1f} Mbps: Instagram yeniden sıkıştırınca bloklanır (1080×1920 için ≥ 8 Mbps)")
    if v.get("codec_name") not in ("h264", "hevc"):
        ekle("UYARI", f"kodek {v.get('codec_name')}: Instagram/TikTok için H.264")
    elif v.get("codec_name") == "hevc":
        ekle("BİLGİ", "HEVC: Instagram kabul eder; WhatsApp ve bazı Android cihazlar için H.264 daha güvenli")
    renk = (v.get("color_primaries"), v.get("color_transfer"), v.get("color_space"))
    if any(x in (None, "unknown", "reserved") for x in renk):
        ekle("UYARI", f"renk etiketi eksik {renk}: telefonlar rengi yanlış yorumlayabilir (soluk/doygun) → bt709 etiketle")
    elif any(x not in ("bt709",) for x in renk):
        ekle("UYARI", f"renk etiketi {renk}: SDR yayın için bt709 bekleniyor (HDR/HLG ise Instagram tonu bozabilir)")
    if v.get("color_range") == "pc":
        ekle("UYARI", "tam aralık (pc/full range): bazı oynatıcılarda siyahlar griye kayar → tv (limited)")
    sayi, _, bolen = (v.get("r_frame_rate") or "0/1").partition("/")
    sayi2, _, bolen2 = (v.get("avg_frame_rate") or "0/1").partition("/")
    r_fps = float(sayi) / max(1.0, float(bolen or 1))
    a_fps = float(sayi2) / max(1.0, float(bolen2 or 1))
    if r_fps > 60.5:
        ekle("UYARI", f"{r_fps:.0f} fps: platformlar 60 fps'e düşürür, harekette takılma olur")
    if a_fps and abs(r_fps - a_fps) > 0.5:
        ekle("UYARI", f"değişken kare hızı ({a_fps:.2f} ort., {r_fps:.2f} nominal): sesle görüntü kayabilir → sabit fps'e çevir")
    atom = _atomlar(yol)
    if "moov" in atom and "mdat" in atom and atom.index("moov") > atom.index("mdat"):
        ekle("UYARI", "faststart yok (moov sonda): tarayıcıda ve WhatsApp'ta yavaş açılır → -movflags +faststart")
    if a:
        if a.get("codec_name") != "aac":
            ekle("UYARI", f"ses kodeki {a.get('codec_name')}: AAC olmalı")
        if int(a.get("sample_rate") or 0) not in (44100, 48000):
            ekle("UYARI", f"ses örnekleme {a.get('sample_rate')} Hz: 48 kHz önerilir")
        if float(a.get("bit_rate") or 192000) < 128000:
            ekle("UYARI", f"ses bit hızı {float(a['bit_rate']) / 1000:.0f} kbps: ≥ 128 kbps")
    if not b:
        ekle("BİLGİ", f"{v.get('codec_name')} {mbps:.1f} Mbps, bt709, faststart, " + (f"{a.get('codec_name')} {a.get('sample_rate')} Hz" if a else "ses yok"))
    return b


# ------------------------------------------------------------------ logo
def _logo_yollari(m):
    kl = (m or {}).get("_klasor") or ""
    ad = []
    for x in [(m or {}).get("logo")] + list(((m or {}).get("logolar") or {}).values()):
        if isinstance(x, str) and x not in ad:
            ad.append(x)
    out = []
    for x in ad:
        y = x if os.path.isabs(x) else os.path.join(kl, x)
        if os.path.exists(y):
            out.append(y)
    return out


def logo_bul(rgb, logo_yolu):
    """karede logoyu ara: SIFT öznitelikleri + homografi (RANSAC). → (güven 0–1, x, y, en, boy) kare pikselinde.
    güven = doğrulanan eşleşme sayısı / 25 (≥ 0.5 ≈ 12+ tutarlı nokta)"""
    import cv2
    from PIL import Image
    lg = Image.open(logo_yolu).convert("RGBA")
    if max(lg.size) > 900:
        lg.thumbnail((900, 900))
    a = np.asarray(lg)
    al = a[..., 3]
    ys, xs = np.nonzero(al > 20)
    if len(ys) == 0:
        return (0, 0, 0, 0, 0)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    sift = cv2.SIFT_create()
    en_iyi = (0.0, 0, 0, 0, 0)
    kare_gri = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2GRAY)
    kp2, d2 = sift.detectAndCompute(kare_gri, None)
    if d2 is None or len(kp2) < 8:
        return en_iyi
    maske = (a[..., 3] > 40).astype(np.uint8) * 255
    for zemin in (0, 128, 255):  # logonun hangi zeminde durduğunu bilmiyoruz
        rgbz = (a[..., :3].astype(np.float32) * (a[..., 3:] / 255.0) + zemin * (1 - a[..., 3:] / 255.0)).astype(np.uint8)
        g = cv2.cvtColor(rgbz, cv2.COLOR_RGB2GRAY)
        kp1, d1 = sift.detectAndCompute(g, cv2.dilate(maske, np.ones((5, 5), np.uint8)))
        if d1 is None or len(kp1) < 8:
            continue
        es = cv2.BFMatcher().knnMatch(d1, d2, k=2)
        iyi = [m_[0] for m_ in es if len(m_) == 2 and m_[0].distance < 0.75 * m_[1].distance]
        if len(iyi) < 8:
            continue
        src = np.float32([kp1[m_.queryIdx].pt for m_ in iyi]).reshape(-1, 1, 2)
        dst = np.float32([kp2[m_.trainIdx].pt for m_ in iyi]).reshape(-1, 1, 2)
        Hm, ic = cv2.findHomography(src, dst, cv2.RANSAC, 4.0)
        if Hm is None:
            continue
        say = int(ic.sum())
        h_, w_ = g.shape
        kose = cv2.perspectiveTransform(np.float32([[0, 0], [w_, 0], [w_, h_], [0, h_]]).reshape(-1, 1, 2), Hm).reshape(-1, 2)
        x0, y0 = kose.min(0)
        x1, y1 = kose.max(0)
        bw, bh = x1 - x0, y1 - y0
        if bw < 20 or bh < 8 or abs(bw / max(1, bh) - w_ / h_) > 0.35 * (w_ / h_):
            continue  # bozuk geometri: gerçek logo değil
        guven = min(1.0, say / 25)
        if guven > en_iyi[0]:
            en_iyi = (guven, int(x0), int(y0), int(bw), int(bh))
    return en_iyi


def logo_denetle(yol, kd, m):
    b = []
    ad = os.path.basename(yol)
    kart = [k for k in (kd or {}).get("katmanlar", []) if k.get("tip") in ("marka_karti", "logo")]
    logolar = _logo_yollari(m)
    if not kart or not logolar:
        return b
    beklenen = any(k.get("tip") == "logo" or k.get("logo") or k.get("varyant") == "merkez" for k in kart)
    son = max(float(k.get("son", 0)) for k in kart)
    a = kare(yol, son - 0.3, 540)
    if a is None:
        return b
    sonuc = max(((logo_bul(a, y), y) for y in logolar), key=lambda z: z[0][0])
    (s, x, y, lw, lh), lyol = sonuc
    H, W = a.shape[:2]
    if s < 0.5:
        if beklenen:
            b.append({"seviye": "UYARI", "kontrol": "logo", "mesaj": f"kapanışta markanın kayıtlı logosu bulunamadı (güven {s:.2f}): "
                      "yanlış/eski logo sürümü ya da logo yok", "nerede": ad})
        return b
    oran = lw / W
    if oran < 0.18:
        b.append({"seviye": "UYARI", "kontrol": "logo", "mesaj": f"kapanış logosu küçük (genişliğin %{oran * 100:.0f}'i; ≥ %18 okunur)", "nerede": ad})
    import cv2
    pay = int(max(lw, lh) * 0.15)
    gri = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    kenar = cv2.Canny(gri, 60, 160) > 0
    x0, y0, x1, y1 = max(0, x - pay), max(0, y - pay), min(W, x + lw + pay), min(H, y + lh + pay)
    halka = kenar[y0:y1, x0:x1].copy()
    halka[y - y0:y - y0 + lh, x - x0:x - x0 + lw] = False
    alan = (y1 - y0) * (x1 - x0) - lw * lh
    yog = halka.sum() / max(1, alan)
    if yog > 0.06:
        b.append({"seviye": "UYARI", "kontrol": "logo", "mesaj": f"logonun çevresi kalabalık (boşluk payında kenar yoğunluğu %{yog * 100:.0f}): "
                  "logo çevresinde en az logo yüksekliğinin %15'i kadar boşluk bırak", "nerede": ad})
    if not b:
        b.append({"seviye": "BİLGİ", "kontrol": "logo", "mesaj": f"kayıtlı logo ({os.path.basename(lyol)}) kapanışta, genişliğin %{oran * 100:.0f}'i, "
                  f"güven {s:.2f}", "nerede": ad})
    return b


# ------------------------------------------------------------------ seride tekrar
def _klip_araliklari(kd, taban):
    out = []
    for k in (kd or {}).get("klipler", []):
        kay = k.get("kaynak")
        if not kay:
            continue
        y = os.path.normcase(os.path.abspath(kay if os.path.isabs(kay) else os.path.join(taban, kay)))
        g = float(k.get("giris", 0))
        out.append((y, g, g + (float(k["son"]) - float(k["bas"])) * float(k.get("hiz", 1))))
    return out


def _seri_bilgi(klasor_adi):
    """ritim_afis_1207_2124_s03 → ("ritim_afis", "1207", 21*60+24, 3); seri numarası yoksa None"""
    m_ = re.match(r"(.+?)_(\d{4})_(\d{2})(\d{2})(?:\d{2}_([0-9a-f]{8}))?_s(\d+)$", klasor_adi)
    if not m_:
        return None
    return m_.group(1), m_.group(2), int(m_.group(3)) * 60 + int(m_.group(4)), int(m_.group(6)), m_.group(5)


def seri_tekrar_denetle(yol, kd):
    """Aynı üretim partisindeki (aynı konsept, aynı gün, ≤ 20 dk arayla, farklı seri numarası) videolarla ortak çekim ve
    aynı açılış. Aynı numaranın önceki sürümleri kardeş sayılmaz (revizyondur)."""
    b = []
    if not kd:
        return b
    taban = _taban(yol, kd)
    ben = _klip_araliklari(kd, taban)
    if not ben:
        return b
    kurgu_kok = os.path.dirname(taban)
    ad_ben = os.path.basename(taban)
    sb = _seri_bilgi(ad_ben)
    if not sb:
        return b
    # parti: aynı konsept + gün, zamana göre sıralı; seri numarası artmayı bırakınca (yeni s01) yeni parti başlar
    ayni = sorted((x for x in os.listdir(kurgu_kok) if _seri_bilgi(x) and _seri_bilgi(x)[:2] == sb[:2]), key=lambda x: _seri_bilgi(x)[2])
    partiler, onceki = [], None
    for x in ayni:
        bi = _seri_bilgi(x)
        if onceki is None or bi[3] <= onceki[3] or bi[2] - onceki[2] > 20:
            partiler.append([])
        partiler[-1].append(x)
        onceki = bi
    parti = ([k for k in ayni if _seri_bilgi(k)[4] == sb[4]] if sb[4]
             else next((p_ for p_ in partiler if ad_ben in p_), [ad_ben]))
    kardesler = []
    for kl in parti:
        if kl == ad_ben:
            continue
        yk = os.path.join(kurgu_kok, kl, "kurgu.json")
        if not os.path.exists(yk):
            continue
        try:
            with open(yk, encoding="utf-8") as f:
                o = _klip_araliklari(json.load(f), os.path.join(kurgu_kok, kl))
        except Exception:
            continue
        ortak = sum(1 for y, a, z in ben if any(y == y2 and min(z, z2) - max(a, a2) >= 0.4 for y2, a2, z2 in o))
        acilis = bool(o) and ben[0][0] == o[0][0] and min(ben[0][2], o[0][2]) - max(ben[0][1], o[0][1]) >= 0.4
        kardesler.append((kl, ortak, acilis))
    sorunlu = [(kl, n, ac) for kl, n, ac in kardesler if ac or n / len(ben) > 0.3]
    if sorunlu:
        b.append({"seviye": "UYARI", "kontrol": "seride tekrar", "mesaj": "aynı partideki videolarla: " + "; ".join(
            f"{kl}: {n}/{len(ben)} çekim ortak" + (", AÇILIŞ AYNI" if ac else "") for kl, n, ac in sorunlu)
            + " → seride her video farklı çekimle açılmalı, ortak çekim %30'u geçmemeli", "nerede": os.path.basename(yol)})
    elif kardesler:
        b.append({"seviye": "BİLGİ", "kontrol": "seride tekrar", "mesaj": f"partideki {len(kardesler)} videoyla açılış farklı, ortak çekim ≤ %30",
                  "nerede": os.path.basename(yol)})
    return b


# ------------------------------------------------------------------ YZ klip bozulması (Flow/Veo)
def ocr(goruntuler):
    """Windows'un yerleşik Türkçe OCR'ı → {yol: [satır metni, ...]}"""
    if sys.platform != "win32" or not goruntuler:
        return {}
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(KOK, "fabrika", "ocr.ps1")] + goruntuler,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    out = {}
    for satir in r.stdout.splitlines():
        try:
            d = json.loads(satir)
            out[d["dosya"]] = [s["metin"] for s in d.get("satirlar", [])]
        except Exception:
            pass
    return out


SESLI = set("aeıioöuüAEIİOÖUÜâî")


def bozuk_kelime_mi(w, bilinen):
    w = w.strip(".,:;!?\"'()-–")
    if len(w) < 3 or w.isdigit() or kucuk(w) in bilinen:
        return False
    if re.search(r"[^\wçğıöşüÇĞİÖŞÜâîû'.-]", w) or re.search(r"\d", w) and re.search(r"[^\W\d_]", w):
        return True  # harf+rakam karışık, garip simge
    harf = re.sub(r"[^\wçğıöşüÇĞİÖŞÜ]", "", w)
    if len(harf) >= 4 and not any(c in SESLI for c in harf):
        return True
    if re.search(r"[bcçdfgğhjklmnprsştvyzqwx]{4,}", kucuk(harf)):
        return True
    if re.search(r"[a-zçğıöşü][A-ZÇĞİÖŞÜ]", harf) and not re.match(r"^[A-ZÇĞİÖŞÜ][a-zçğıöşü]+[A-ZÇĞİÖŞÜ][a-zçğıöşü]+$", harf):
        return True  # kElime gibi karışık büyük/küçük
    return False


def yz_klip_denetle(yol, kd, m=None, rapor_klasoru=None):
    """Animasyon kliplerinde: (1) kaynak klip karelerindeki yazıları okur, bozuk görünen kelimeleri işaretler;
    (2) aynı çekim içinde ani doku/biçim sıçraması (morf) arar. Şüpheli kareler bir sayfada toplanır."""
    import cv2
    import tempfile
    b = []
    if not kd or not animasyon_mu(kd, yol):
        return b
    ad = os.path.basename(yol)
    taban = _taban(yol)
    SS, coz_yol = _vf_ses()
    bilinen = set()
    for a_ in [(m or {}).get("ad"), (m or {}).get("kisa_ad"), (m or {}).get("sehir"), (m or {}).get("slogan")] + list((m or {}).get("takma_adlar") or []):
        if isinstance(a_, str):
            bilinen |= set(_kelimeler(a_))
    gecici = tempfile.mkdtemp(prefix="vf_yz_")
    kareler, supheli = [], []
    for i, k in enumerate(kd.get("klipler", [])):
        kay = coz_yol(k.get("kaynak", ""), taban)
        if not kay or not os.path.exists(kay) or os.path.splitext(kay)[1].lower() not in (".mp4", ".mov", ".webm", ".m4v"):
            continue
        g = float(k.get("giris", 0))
        uz = (float(k["son"]) - float(k["bas"])) * float(k.get("hiz", 1))
        for j, u in enumerate((0.2, 0.55, 0.9)):
            p = os.path.join(gecici, f"k{i:02d}_{j}.png")
            subprocess.run([_ff(), "-v", "error", "-y", "-ss", f"{g + uz * u:.3f}", "-i", kay, "-frames:v", "1", p])
            if os.path.exists(p):
                kareler.append((p, i, g + uz * u))
        # morf: çekim içinde ani değişim
        r = subprocess.run([_ff(), "-v", "error", "-ss", f"{g:.3f}", "-t", f"{uz:.3f}", "-i", kay, "-vf", "fps=12,scale=240:-2",
                            "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
        w, h, _ = _olcu(kay)
        boy = int(round(h * 240 / max(1, w) / 2) * 2)
        n = len(r.stdout) // (240 * boy)
        if n >= 6:
            f = np.frombuffer(r.stdout[:n * 240 * boy], np.uint8).reshape(n, boy, 240).astype(np.float32)
            dif, alan = [], []
            for f0, f1 in zip(f[:-1], f[1:]):
                (dx, dy), _ = cv2.phaseCorrelate(f0, f1)
                M = np.float32([[1, 0, dx], [0, 1, dy]])
                f0k = cv2.warpAffine(f0, M, (240, boy), borderMode=cv2.BORDER_REPLICATE)
                dd = np.abs(f1[8:-8, 8:-8] - f0k[8:-8, 8:-8])
                dif.append(float(dd.mean()))
                alan.append(float((dd > 25).mean()))
            dif, alan = np.array(dif), np.array(alan)
            med = np.median(dif) + 0.5
            for t_ in np.nonzero((dif > med * 4) & (dif > 6))[0]:
                zaman = (t_ + 1) / 12
                if zaman < 0.25 or zaman > uz - 0.25 or alan[t_] > 0.35:
                    continue  # klip başı/sonu ya da kesme (görüntünün çoğu değişti)
                supheli.append((i, g + zaman, f"bölgesel ani değişim ×{dif[t_] / med:.0f}, alanın %{alan[t_] * 100:.0f}'i"))
    okunan = ocr([p for p, _, _ in kareler])
    aday, tum = {}, set()
    bilinen_k = [_katlama(x) for x in bilinen if len(x) >= 4]
    for p, i, t_ in kareler:
        for satir in okunan.get(p, []):
            tum.add(satir)
            for w in satir.split():
                if not bozuk_kelime_mi(w, bilinen):
                    continue
                wk = _katlama(re.sub(r"[^\w]", "", w))
                if any(difflib.SequenceMatcher(None, wk, x[:len(wk) + 1]).ratio() >= 0.6 for x in bilinen_k):
                    continue  # kısmen kapanmış / uzaktaki bilinen ad (İZMİR → "İNEGÇ"): OCR hatası
                aday.setdefault(i, []).append((t_, w, satir))
    bozuk = []
    for i, lst in aday.items():
        for t_, w, satir in lst:
            if sum(1 for t2, w2, _ in lst if t2 != t_ and difflib.SequenceMatcher(None, w, w2).ratio() >= 0.7) >= 1:
                bozuk.append((i, t_, w, satir))
                break
    try:
        for f_ in os.listdir(gecici):
            os.remove(os.path.join(gecici, f_))
        os.rmdir(gecici)
    except OSError:
        pass
    if bozuk:
        b.append({"seviye": "UYARI", "kontrol": "YZ klip yazısı", "mesaj": f"{len(bozuk)} bozuk görünen yazı: " +
                  "; ".join(f"klip {i + 1} «{w}» ({s[:30]})" for i, _, w, s in bozuk[:6]) + " → kareye bak, tabela/ekran yazısı bozuksa sahneyi yeniden üret",
                  "nerede": ad})
    if tum:
        b.append({"seviye": "BİLGİ", "kontrol": "YZ klip yazısı", "mesaj": "kliplerde okunan yazılar: " + " | ".join(sorted(tum)[:12]), "nerede": ad})
    if supheli:
        b.append({"seviye": "UYARI", "kontrol": "YZ klip bozulması", "mesaj": f"{len(supheli)} ani biçim/doku sıçraması: " +
                  ", ".join(f"klip {i + 1} {t_:.1f} sn ({n_})" for i, t_, n_ in supheli[:6]) + " → el/yüz/diş eriyor mu bak", "nerede": ad})
    return b


def onceki_surumler(yol, sinir=12):
    """aynı videonun önceki sürümleri (en yeni önce): aynı çıktı klasöründeki eski mp4'ler + aynı konsept/seri numarasının
    önceki üretim klasörleri (ritim_afis_1207_2028_s01 → ritim_afis_*_s01) ya da adı tarih ekiyle ayrılan klasörler"""
    yol = os.path.abspath(yol)
    zaman = os.path.getmtime(yol)
    out = []
    kl = os.path.dirname(yol)
    for f in os.listdir(kl):
        p = os.path.join(kl, f)
        if p != yol and f.lower().endswith(".mp4") and os.path.getmtime(p) < zaman and ".karsilastirma" not in f:
            out.append(p)
    taban = _taban(yol)
    kok, ad = os.path.dirname(taban), os.path.basename(taban)
    sb = _seri_bilgi(ad)
    kisa = re.sub(r"_\d{4}_\d{4}(_s\d+)?$", "", ad)
    for d in os.listdir(kok):
        if d == ad or d.startswith(("_", ".")):
            continue
        ob = _seri_bilgi(d)
        ayni = (sb and ob and ob[0] == sb[0] and ob[3] == sb[3]) or (not sb and re.sub(r"_\d{4}_\d{4}(_s\d+)?$", "", d) == kisa)
        if not ayni:
            continue
        ck = os.path.join(kok, d, "cikti")
        if os.path.isdir(ck):
            for f in os.listdir(ck):
                p = os.path.join(ck, f)
                if f.lower().endswith(".mp4") and ".karsilastirma" not in f and os.path.getmtime(p) < zaman:
                    out.append(p)
    out.sort(key=os.path.getmtime, reverse=True)
    return [{"yol": p, "ad": os.path.relpath(p, kok).replace("\\", "/"), "zaman": int(os.path.getmtime(p))} for p in out[:sinir]]
