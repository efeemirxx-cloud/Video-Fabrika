# -*- coding: utf-8 -*-
"""Panelin Tasarım ve Animasyon bölümleri ile Pano analizi için veri.

    python fabrika/fabrika.py tasarimlar <marka>     → JSON: tasarım işleri (PDF/PNG/kaynak/Canva), aileler, kapak küçük resimleri
    python fabrika/fabrika.py animasyonlar <marka>   → JSON: Flow üretimleri (görsel/video + prompts.md), karakter kartları, klip işleri
    python fabrika/fabrika.py analiz-pano <marka>    → JSON: üretim istatistikleri, hafıza sağlığı, kalite, site, görevler, disk
Küçük resimler <marka>/_panel/onizleme/ altına önbelleklenir (panel asset protokolü nokta klasörleri sunmuyor).
"""
import datetime as dt
import glob
import hashlib
import json
import os
import re
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GORSEL = (".png", ".jpg", ".jpeg", ".webp")
VIDEO = (".mp4", ".mov", ".m4v", ".webm")
TASARIM_UZ = (".pdf", ".designcraft", ".svg", ".ai", ".indd", ".psd") + GORSEL
ATLA = {"onbellek", "_panel", ".vf_onbellek", "Document Fonts", "node_modules"}


def _oku(yol, varsayilan=None):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return varsayilan


def _marka_klasor(kod):
    mk = os.path.join(KOK, kod)
    if not os.path.exists(os.path.join(mk, "marka.json")):
        raise SystemExit(f"marka yok: {kod}")
    return mk


def _gez(klasor, uzantilar, derinlik=3):
    """Klasör altındaki dosyalar (önbellek/panel klasörleri hariç, sınırlı derinlik)."""
    out = []
    if not os.path.isdir(klasor):
        return out
    taban = klasor.rstrip("\\/").count(os.sep)
    for r, ds, fs in os.walk(klasor):
        ds[:] = [d for d in ds if d not in ATLA and not d.startswith(".")]
        if r.count(os.sep) - taban >= derinlik:
            ds[:] = []
        out += [os.path.join(r, f) for f in fs if f.lower().endswith(uzantilar) and not f.endswith(".kalite.json")]
    return out


def _kucuk_resim(mk, kaynak, en=420):
    """PDF ya da büyük görsel için önbellekli küçük PNG; olmazsa None (panel kaynağın kendisini gösterir)."""
    try:
        z = os.path.getmtime(kaynak)
    except OSError:
        return None
    anahtar = hashlib.md5(f"{kaynak}|{z}|{en}".encode("utf-8")).hexdigest()[:16]
    hedef = os.path.join(mk, "_panel", "onizleme", anahtar + ".png")
    if os.path.exists(hedef):
        return hedef
    os.makedirs(os.path.dirname(hedef), exist_ok=True)
    try:
        if kaynak.lower().endswith(".pdf"):
            import pymupdf
            with pymupdf.open(kaynak) as belge:
                s = belge[0]
                olcek = en / max(1, s.rect.width)
                s.get_pixmap(matrix=pymupdf.Matrix(olcek, olcek), alpha=False).save(hedef)
            return hedef
        from PIL import Image
        with Image.open(kaynak) as im:
            if max(im.size) <= en * 1.5:
                return None
            im.thumbnail((en, en * 2))
            im.convert("RGB").save(hedef)
        return hedef
    except Exception:  # noqa: BLE001 — küçük resim yoksa panel dosya simgesi gösterir
        return None


def _kalite(yol):
    k = _oku(yol + ".kalite.json")
    return {"durum": k.get("durum"), "bulgu": len(k.get("bulgular", []))} if k else None


def _dosya_turu(ad):
    a = ad.lower()
    if a.endswith(".pdf"):
        return "baski" if "_baski" in a or "baski" in a else "pdf"
    if a.endswith(".designcraft"):
        return "kaynak"
    if a.endswith(GORSEL):
        return "gorsel"
    if a.endswith((".py", ".js")):
        return "betik"
    return "diger"


# ------------------------------------------------------------------ Tasarım
def tasarimlar(kod):
    mk = _marka_klasor(kod)
    adaylar = []
    for kok in ("kurgu", "tasarim"):
        for d in glob.glob(os.path.join(mk, kok, "*")) + glob.glob(os.path.join(mk, kok, "*", "*")):
            if os.path.isdir(d) and not os.path.basename(d) in ATLA:
                adaylar.append(d)
    isler, gorulen = [], set()
    for d in sorted(set(adaylar), key=len):
        if any(d.startswith(g + os.sep) for g in gorulen):
            continue
        dosyalar = [y for y in _gez(d, TASARIM_UZ + (".py",), 2)]
        pdf = [y for y in dosyalar if y.lower().endswith(".pdf")]
        kaynak = [y for y in dosyalar if y.lower().endswith(".designcraft")]
        canva = os.path.basename(d).lower().startswith("canva")
        if not (pdf or kaynak or canva):
            continue  # video/kurgu klasörü
        gorulen.add(d)
        rel = os.path.relpath(d, mk)
        gorseller = [y for y in dosyalar if y.lower().endswith(GORSEL)]
        kapak_kaynak = (pdf or gorseller or [None])[0]
        kapak = _kucuk_resim(mk, kapak_kaynak) if kapak_kaynak else None
        if not kapak and kapak_kaynak and kapak_kaynak.lower().endswith(GORSEL):
            kapak = kapak_kaynak
        zaman = max([os.path.getmtime(y) for y in dosyalar] or [os.path.getmtime(d)])
        kaliteler = [k for k in (_kalite(y) for y in pdf) if k]
        durum = None
        if kaliteler:
            sira = {"GEÇMEDİ": 0, "BAK": 1, "GEÇTİ": 2}
            durum = min((k["durum"] for k in kaliteler), key=lambda x: sira.get(x, 1))
        canva_link = None
        for y in glob.glob(os.path.join(d, "*.md")) + glob.glob(os.path.join(d, "*.txt")):
            try:
                m = re.search(r"https://www\.canva\.com/design/[^\s)\]>\"']+", open(y, encoding="utf-8", errors="replace").read())
            except OSError:
                m = None
            if m:
                canva_link = m.group(0)
                break
        isler.append({
            "ad": os.path.basename(d).replace("_", " ").strip(), "yol": d, "rel": rel, "zaman": zaman,
            "deneme": os.path.basename(d).startswith("_") or "/_" in rel.replace("\\", "/"),
            "kapak": kapak, "kalite": durum, "canva": canva or bool(canva_link), "canva_link": canva_link,
            "dosyalar": [{"yol": y, "ad": os.path.basename(y), "tur": _dosya_turu(y), "boyut": os.path.getsize(y)}
                         for y in sorted(dosyalar, key=lambda y: (_dosya_turu(y) != "baski", _dosya_turu(y) != "pdf", y))][:24],
            "sayfa": len(pdf),
        })
    isler.sort(key=lambda x: x["zaman"], reverse=True)
    aileler = []
    for d in sorted(glob.glob(os.path.join(mk, "sablonlar", "*"))):
        if os.path.isdir(d):
            ornek = [y for y in _gez(d, GORSEL + (".pdf",), 2)]
            k = ornek[0] if ornek else None
            aileler.append({"ad": os.path.basename(d).replace("_", " "), "yol": d, "dosya": len(_gez(d, TASARIM_UZ + (".py",), 3)),
                            "kapak": (_kucuk_resim(mk, k) or (k if k and k.lower().endswith(GORSEL) else None)) if k else None})
    analizler = [{"yol": y, "ad": os.path.basename(y)[11:-3].replace("tasarim_", "").replace("-", " ")}
                 for y in sorted(glob.glob(os.path.join(mk, "hafiza", "analizler", "*_tasarim_*.md")), reverse=True)]
    return {"marka": kod, "isler": isler, "aileler": aileler, "analizler": analizler,
            "fontlar": sorted({os.path.splitext(os.path.basename(y))[0] for y in _gez(os.path.join(mk, "fontlar"), (".otf", ".ttf"), 3)})[:40],
            "klasor": mk}


# ------------------------------------------------------------------ Animasyon
def animasyonlar(kod):
    mk = _marka_klasor(kod)
    uretimler = []
    for d in sorted(glob.glob(os.path.join(mk, "gorseller", "flow-*")) + glob.glob(os.path.join(mk, "kurgu", "*", "klipler")) +
                    glob.glob(os.path.join(mk, "animasyon", "*")), reverse=True):
        if not os.path.isdir(d):
            continue
        medya = _gez(d, GORSEL + VIDEO, 2)
        prompt_yol = next((y for y in (os.path.join(d, "prompts.md"), os.path.join(os.path.dirname(d), "prompts.md")) if os.path.exists(y)), None)
        promptlar = []
        if prompt_yol:
            try:
                metin = open(prompt_yol, encoding="utf-8", errors="replace").read()
                promptlar = [p.strip() for p in re.split(r"\n(?=#+ )", metin) if p.strip()][:12]
            except OSError:
                pass
        rel = os.path.relpath(d, mk)
        tur = "flow" if os.path.basename(d).startswith("flow-") else "klip" if os.path.basename(d) == "klipler" else "animasyon"
        ad = os.path.basename(os.path.dirname(d)) if tur == "klip" else os.path.basename(d)
        uretimler.append({
            "ad": ad.replace("_", " "), "yol": d, "rel": rel, "tur": tur,
            "zaman": max([os.path.getmtime(y) for y in medya] or [os.path.getmtime(d)]),
            "medya": [{"yol": y, "ad": os.path.basename(y), "video": y.lower().endswith(VIDEO),
                       "kucuk": (_kucuk_resim(mk, y) or y) if y.lower().endswith(GORSEL) else None} for y in sorted(medya)[:30]],
            "gorsel": sum(1 for y in medya if y.lower().endswith(GORSEL)), "video": sum(1 for y in medya if y.lower().endswith(VIDEO)),
            "prompt_yol": prompt_yol, "promptlar": promptlar,
        })
    uretimler.sort(key=lambda x: x["zaman"], reverse=True)
    ilham_anim = os.path.join(mk, "ilham", "animasyon")
    karakter_yol = os.path.join(ilham_anim, "karakterler.md")
    karakterler = []
    if os.path.exists(karakter_yol):
        metin = open(karakter_yol, encoding="utf-8", errors="replace").read()
        for blok in re.split(r"\n(?=## )", metin):
            m = re.match(r"## (.+)", blok.strip())
            if m:
                karakterler.append({"ad": m.group(1).strip(), "metin": blok.strip()[len(m.group(0)):].strip()[:600]})
    ec = [{"yol": y, "ad": os.path.basename(y), "zaman": os.path.getmtime(y)} for y in _gez(os.path.join(mk, "kurgu"), (".ecproj",), 3)
          if "_motor_karsilastirma" not in y]
    return {"marka": kod, "uretimler": uretimler, "karakterler": karakterler,
            "karakter_yol": karakter_yol if os.path.exists(karakter_yol) else None,
            "ilham": [{"yol": y, "ad": os.path.basename(y)} for y in _gez(ilham_anim, GORSEL + VIDEO, 2)][:24],
            "hareketli_grafik": sorted(ec, key=lambda x: x["zaman"], reverse=True)[:12], "klasor": mk}


# ------------------------------------------------------------------ Pano analizi
def _md_maddeler(yol):
    """Dolu bilgi satırı sayısı (başlık ve boş satır hariç; madde ya da düz paragraf satırı)."""
    try:
        with open(yol, encoding="utf-8") as f:
            return sum(1 for s in f if s.strip() and not s.lstrip().startswith("#") and not s.strip().startswith(">"))
    except OSError:
        return 0


def _klasor_boyut(klasor):
    t, n = 0, 0
    for r, ds, fs in os.walk(klasor):
        ds[:] = [d for d in ds if d not in ("onbellek", ".vf_onbellek")]
        for f in fs:
            try:
                t += os.path.getsize(os.path.join(r, f)); n += 1
            except OSError:
                pass
    return t, n


def analiz(kod):
    import takvim
    mk = _marka_klasor(kod)
    m = _oku(os.path.join(mk, "marka.json"), {})
    simdi = time.time()
    olaylar = takvim.gecmis(kod, 120)
    # haftalık üretim (son 12 hafta, Pazartesi başlangıçlı)
    bugun = dt.date.today()
    hafta0 = bugun - dt.timedelta(days=bugun.weekday()) - dt.timedelta(weeks=11)
    turler = ["video", "tasarim", "site", "analiz", "gorev", "hafiza"]
    haftalar = [{"bas": (hafta0 + dt.timedelta(weeks=i)).isoformat(), **{t: 0 for t in turler}} for i in range(12)]
    for o in olaylar:
        try:
            g = dt.date.fromisoformat(o["zaman"][:10])
        except ValueError:
            continue
        i = (g - hafta0).days // 7
        if 0 <= i < 12 and o["tur"] in turler:
            haftalar[i][o["tur"]] += 1

    def say(gun, tur=None):
        s = simdi - gun * 86400
        return sum(1 for o in olaylar if (tur is None or o["tur"] == tur) and dt.datetime.fromisoformat(o["zaman"]).timestamp() >= s)

    uretim = {t: {"30": say(30, t), "onceki30": say(60, t) - say(30, t)} for t in turler}
    # kalite kapısı: markanın bütün .kalite.json kayıtları
    kalite = {"GEÇTİ": 0, "BAK": 0, "GEÇMEDİ": 0}
    kalite_son = []
    for y in glob.glob(os.path.join(mk, "**", "*.kalite.json"), recursive=True):
        k = _oku(y, {})
        d = k.get("durum")
        if d in kalite:
            kalite[d] += 1
            kalite_son.append({"yol": y[:-len(".kalite.json")], "durum": d, "zaman": os.path.getmtime(y), "bulgu": len(k.get("bulgular", []))})
    kalite_son.sort(key=lambda x: x["zaman"], reverse=True)
    # hafıza sağlığı
    hz = os.path.join(mk, "hafiza")
    dosyalar = {ad: _md_maddeler(os.path.join(hz, ad + ".md")) for ad in ("kimlik", "stil", "ton", "kurallar", "ogrenilenler")}
    kaynaklar = m.get("_kaynaklar") or {}
    bekleyen = [a for a, d in kaynaklar.items() if re.search(r"onay[ıi]? bekl|doğrulanmadı|doğrulanacak|doğrulat|tahmin", str(d), re.I)]
    son_degisiklik = None
    try:
        son_degisiklik = os.path.getmtime(os.path.join(hz, "degisiklikler.log"))
    except OSError:
        pass
    eksik = [ad for ad, n in dosyalar.items() if n == 0]
    for alanlar, ad in ((("renkler",), "renkler"), (("yazi",), "fontlar"), (("telefon", "whatsapp", "eposta"), "iletişim"),
                        (("adres",), "adres"), (("logo", "logolar"), "logo")):
        if not any(m.get(a) for a in alanlar):
            eksik.append(ad)
    puan = max(0, 100 - 12 * len(eksik) - 8 * len(bekleyen) - (5 if dosyalar["ogrenilenler"] < 3 else 0))
    # içerik hattı
    konular = _oku(os.path.join(mk, "kurgu", "konular.json"), {}) or {}
    analizler = sorted(glob.glob(os.path.join(hz, "analizler", "*.md")), reverse=True)
    # site
    site = None
    try:
        import site_pano
        s = site_pano.site(kod)
        if s.get("var"):
            site = {"canli": s.get("canli"), "degisen": s.get("degisen_sayi", 0), "acik_is": len(s.get("isler") or []),
                    "son_commit": (s.get("commitler") or [{}])[0].get("tarih"), "sayfa": s.get("sayfa"), "yerel": s.get("yerel")}
    except Exception:  # noqa: BLE001
        site = None
    # görevler
    gl = takvim.liste(kod)
    calismalar = [c for g in gl for c in g.get("calismalar", [])]
    gorev = {"planli": sum(1 for g in gl if g.get("durum") in ("planlandi", "tekrar")),
             "calisiyor": sum(1 for g in gl if g.get("durum") == "calisiyor"),
             "basarili": sum(1 for c in calismalar if not c.get("hata")), "hatali": sum(1 for c in calismalar if c.get("hata")),
             "toplam_sure_dk": round(sum(c.get("sure_sn") or 0 for c in calismalar) / 60),
             "siradaki": next(({"baslik": g["baslik"], "zaman": g["zaman"]} for g in gl if g.get("durum") in ("planlandi", "tekrar")), None)}
    boyut, dosya_sayisi = _klasor_boyut(mk)
    malzeme = {ad: len(_gez(os.path.join(mk, ad), uz, 4)) for ad, uz in
               (("cekimler", VIDEO), ("gorseller", GORSEL + VIDEO), ("muzik", (".mp3", ".wav", ".m4a")), ("ilham", GORSEL + VIDEO + (".pdf",)),
                ("fontlar", (".otf", ".ttf")))}
    # öneriler: veriden çıkan net sonraki adımlar
    oneriler = []
    if bekleyen:
        oneriler.append(["uyari", f"{len(bekleyen)} bilgi onay bekliyor", "Onay bekleyen bilgileri listele ve tek tek sor"])
    if not konular.get("konular"):
        oneriler.append(["bilgi", "Video konu listesi boş", "Instagram hesabını ve rakipleri araştır, konular.json'u doldur"])
    elif konular.get("guncelleme") and (simdi - dt.datetime.fromisoformat(str(konular["guncelleme"])[:19]).timestamp()) > 21 * 86400:
        oneriler.append(["bilgi", "Konu listesi 3 haftadan eski", "Konu listesini yeni araştırmayla güncelle"])
    if uretim["video"]["30"] == 0:
        oneriler.append(["bilgi", "Son 30 günde video yok", "Bu hafta için bir video kurgula"])
    if kalite["GEÇMEDİ"]:
        oneriler.append(["kotu", f"{kalite['GEÇMEDİ']} çıktı kalite kapısından geçmedi", "Kalite kapısından geçmeyen çıktıları düzelt"])
    if site and site["degisen"]:
        oneriler.append(["uyari", f"Sitede {site['degisen']} kaydedilmemiş değişiklik", "Sitedeki kaydedilmemiş değişiklikleri özetle"])
    if site and site["acik_is"]:
        oneriler.append(["bilgi", f"Sitede {site['acik_is']} açık iş", "Sitenin açık işlerinden en önemlisini yap"])
    if gorev["hatali"]:
        oneriler.append(["kotu", f"{gorev['hatali']} görev hatayla bitti", "Hatayla biten zamanlanmış görevlere bak"])
    for ad in eksik:
        oneriler.append(["uyari", f"Hafızada eksik: {ad}", f"Hafızada {ad} bölümünü benimle birlikte doldur"])
    return {
        "marka": kod, "haftalar": haftalar, "uretim": uretim, "kalite": kalite, "kalite_son": kalite_son[:6],
        "hafiza": {"dosyalar": dosyalar, "bekleyen": bekleyen, "eksik": eksik, "puan": puan, "son_degisiklik": son_degisiklik,
                   "analiz": len(analizler), "son_analiz": os.path.basename(analizler[0])[:10] if analizler else None},
        "icerik": {"konu": len(konular.get("konular") or []), "guncelleme": konular.get("guncelleme")},
        "site": site, "gorev": gorev, "disk": {"bayt": boyut, "dosya": dosya_sayisi}, "malzeme": malzeme, "oneriler": oneriler[:8],
    }
