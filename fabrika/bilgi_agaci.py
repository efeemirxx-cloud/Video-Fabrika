# -*- coding: utf-8 -*-
"""Video Fabrika — bilgi ağacı ve istek çözücü.

Panelin istek kutusuna bağlı yapay zekâ buradan beslenir:
  istek_coz("Güler yüz için animasyon oluşturacağım")
      → marka = ornekklinik, bölüm = animasyon, yönlendirme "ornekklinik/animasyon" + markanın tam özeti
  bilgi_agaci("ornekklinik")
      → markanın bütün bilgisi ağaç halinde: kimlik, kesin bilgiler, stil (tasarım/video/animasyon), ton, kurallar,
        öğrenilenler, analizler, varlıklar (logo, font, görsel, çekim, müzik), ilham, geçmiş işler, onay bekleyenler
  dugum_oku("ornekklinik", "hafiza/stil.md#Animasyon")
      → ağaçtaki herhangi bir yaprağın içeriği

Kullanıcı markayı bir kez anlatır; bilgi hafızaya yazılır; sonraki her istekte ajan bu ağaçla başlar.
"""
import json
import os
import re

import hafiza as H

# ------------------------------------------------------------------ metin normalleştirme
_TR = str.maketrans("çğıöşüâîûÇĞIİÖŞÜÂÎÛ", "cgiosuaiuCGIIOSUAIU")


def _sade(metin):
    """Türkçe küçük harf + aksansız + tek boşluk: 'GÜLER YÜZ Diş' → 'guler yuz dis'."""
    m = (metin or "").replace("I", "ı").replace("İ", "i").lower().translate(_TR)
    return re.sub(r"[^a-z0-9]+", " ", m).strip()


def _bitisik(metin):
    return _sade(metin).replace(" ", "")


# ------------------------------------------------------------------ marka tanıma
def takma_adlar(kod):
    """Markanın anılabileceği adlar: marka.json 'takma_adlar' + kod + tam ad + Instagram/web adı."""
    m = H.marka_json(kod)
    adlar = list(m.get("takma_adlar") or [])
    adlar += [kod, m.get("ad", "")]
    ig = (m.get("instagram") or "").lstrip("@")
    if ig:
        adlar.append(ig)
    web = re.sub(r"^https?://(www\.)?", "", m.get("web") or "").split(".")[0]
    if web:
        adlar.append(web)
    out = []
    for a in adlar:
        b = _bitisik(a)
        if len(b) >= 4 and b not in out:
            out.append(b)
    return out


def marka_tani(metin):
    """Metinde anılan marka(lar) → [(kod, eşleşen ad, puan)] en iyi önce. Puan = eşleşen adın uzunluğu."""
    b = _bitisik(metin)
    sonuc = []
    for mk in H.markalar():
        en_iyi = None
        for a in takma_adlar(mk["kod"]):
            if a in b and (en_iyi is None or len(a) > len(en_iyi)):
                en_iyi = a
        if en_iyi:
            sonuc.append((mk["kod"], en_iyi, len(en_iyi)))
    return sorted(sonuc, key=lambda x: -x[2])


# ------------------------------------------------------------------ bölüm (iş türü) tanıma
BOLUMLER = {
    "animasyon": ["animasyon", "animasyonlu", "flow", "karakter", "cizgi film", "ai video", "yapay zeka video", "veo",
                  "canlandir"],
    "tasarim": ["tasarim", "pdf", "brosur", "afis", "poster", "kartvizit", "katalog", "post", "gonderi", "story",
                "hikaye", "banner", "davetiye", "hediye ceki", "el ilani", "billboard", "gorsel", "kapak", "menu karti",
                "sunum", "logo"],
    "video": ["video", "reels", "reel", "kurgu", "tiktok", "shorts", "tanitim filmi", "seslendirme", "altyazi"],
    "ilham": ["ilham"],
    "hafiza": ["hafiza", "marka bilgisi", "kurallar", "ogrenilen"],
}
# 'ai video' gibi ifadelerde animasyon, düz 'video'dan önce gelir.
_SIRA = ["animasyon", "tasarim", "video", "ilham", "hafiza"]

ISLER = {
    "arastirma": ["arastir", "trend", "search console", "en cok aranan", "konu bul", "fikir", "gundem"],
    "analiz": ["analiz", "incele", "gozden gecir"],
    "duzenleme": ["duzenle", "revize", "degistir", "guncelle", "editle"],
    "uretim": ["olustur", "yap", "hazirla", "uret", "cikar", "kurgula", "ciz", "tasarla", "cek"],
}


def bolum_tani(metin):
    s = " " + _sade(metin) + " "
    for b in _SIRA:
        for k in BOLUMLER[b]:
            if re.search(r"\b" + re.escape(k), s):
                return b, k
    return None, None


def is_tani(metin):
    s = " " + _sade(metin) + " "
    return [i for i, ks in ISLER.items() if any(re.search(r"\b" + re.escape(k), s) for k in ks)]


def istek_coz(metin, ozet_ekle=True):
    """İstek kutusundaki serbest metin → marka + bölüm + iş türü + yönlendirme (+ markanın tam özeti ve bilgi ağacı dizini).

    Panel bunu çağırıp kullanıcıyı ilgili ekrana götürür; ajan da cevabına bu bağlamla başlar."""
    adaylar = marka_tani(metin)
    bolum, bolum_kelime = bolum_tani(metin)
    out = {"metin": metin, "marka": None, "marka_adi": None, "eslesen": None,
           "alternatifler": [a[0] for a in adaylar[1:]], "bolum": bolum, "bolum_kelimesi": bolum_kelime,
           "isler": is_tani(metin), "yonlendir": None, "eksik": []}
    if adaylar:
        kod, eslesen, _ = adaylar[0]
        out.update(marka=kod, marka_adi=H.marka_json(kod).get("ad", kod), eslesen=eslesen)
    else:
        out["eksik"].append("marka")
    if not bolum:
        out["eksik"].append("bolum")
    if out["marka"]:
        out["yonlendir"] = out["marka"] + (f"/{bolum}" if bolum else "")
        if ozet_ekle:
            out["ozet"] = H.ozet(out["marka"])
            out["bilgi_agaci"] = agac_metni(out["marka"], derinlik=2)
    if out["eksik"]:
        sor = []
        if "marka" in out["eksik"]:
            sor.append("hangi marka için (" + ", ".join(m["ad"] for m in H.markalar()) + ")")
        if "bolum" in out["eksik"]:
            sor.append("tasarım mı, video mu, animasyon mu")
        out["sorulacak"] = "Kullanıcıya sor: " + " ve ".join(sor) + "?"
    return out


# ------------------------------------------------------------------ bilgi ağacı
def _kisa(metin, n=140):
    metin = re.sub(r"(?m)^#+\s*", "", metin or "")
    metin = re.sub(r"\s+", " ", metin).strip()
    return metin if len(metin) <= n else metin[: n - 1] + "…"


def _md_dallar(yol_goreli, metin):
    """Markdown dosyasının ## başlıkları → dallar (içerik önizlemesiyle)."""
    dallar = []
    for m in re.finditer(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", metin, re.M | re.S):
        baslik, govde = m.group(1).strip(), m.group(2).strip()
        satir = [x for x in govde.splitlines() if x.strip()]
        dallar.append({"ad": baslik, "tur": "bolum", "yol": f"{yol_goreli}#{baslik}",
                       "ozet": _kisa(govde) if govde else "(boş — öğrenilince doldurulacak)", "sayi": len(satir)})
    return dallar


def _dosyalar(klasor, uzantilar=None, sinir=200):
    if not os.path.isdir(klasor):
        return []
    out = []
    klasor = os.path.abspath(klasor)

    def guvenli(yol):
        return os.path.normcase(os.path.realpath(yol)) == os.path.normcase(yol)

    if not guvenli(klasor):
        return out

    for kok, dirs, fs in os.walk(klasor):
        dirs[:] = sorted(d for d in dirs if not d.startswith((".", "__")) and guvenli(os.path.join(kok, d)))
        for f in sorted(fs):
            if f.startswith(".") or (uzantilar and os.path.splitext(f)[1].lower() not in uzantilar):
                continue
            yol = os.path.join(kok, f)
            if not guvenli(yol):
                continue
            out.append(yol)
            if len(out) >= sinir:
                return out
    return out


def bilgi_agaci(kod):
    """Markanın bütün bilgisi ağaç olarak. Her düğüm: ad, tur, yol (dugum_oku ile açılır), ozet, sayi, dallar."""
    k = H.marka_klasoru(kod)
    kod = os.path.basename(k)
    m = H.marka_json(kod)
    kay = m.get("_kaynaklar", {})
    rel = lambda y: os.path.relpath(y, k).replace("\\", "/")

    def md(dosya, ad):
        y = os.path.join(k, "hafiza", dosya)
        metin = H._oku(y)
        return {"ad": ad, "tur": "dosya", "yol": f"hafiza/{dosya}", "dallar": _md_dallar(f"hafiza/{dosya}", metin)}

    # kesin bilgiler (marka.json)
    kesin = []
    kesin.append({"ad": "Fontlar", "tur": "deger", "yol": "marka.json#yazi", "ozet": H._font_ozeti(m),
                  "kaynak": kay.get("yazi")})
    if m.get("renkler"):
        kesin.append({"ad": "Renkler", "tur": "deger", "yol": "marka.json#renkler",
                      "ozet": ", ".join(f"{a} {v}" for a, v in m["renkler"].items()), "kaynak": kay.get("renkler")})
    ilet = {a: m[a] for a in ("adres", "telefon", "cep", "whatsapp", "eposta", "instagram", "web", "saatler") if m.get(a)}
    if ilet:
        kesin.append({"ad": "İletişim", "tur": "deger", "yol": "marka.json#iletisim", "ozet": " · ".join(ilet.values())})
    an = m.get("anlatim") or {}
    if an:
        kesin.append({"ad": "Anlatım", "tur": "deger", "yol": "marka.json#anlatim",
                      "ozet": _kisa(an.get("ton", "")), "dallar": [
                          {"ad": a, "tur": "deger", "yol": f"marka.json#anlatim.{a}", "ozet": _kisa(json.dumps(v, ensure_ascii=False))}
                          for a, v in an.items() if not a.startswith("_")]})
    v = m.get("varsayilan") or {}
    if v:
        kesin.append({"ad": "Varsayılan video ayarı", "tur": "deger", "yol": "marka.json#varsayilan",
                      "ozet": f"stil {v.get('stil', '-')}, konsept {v.get('konsept', '-')}"})
    for a in ("vitrin", "sehir_videosu", "kapanis"):
        if m.get(a):
            kesin.append({"ad": a, "tur": "deger", "yol": f"marka.json#{a}",
                          "ozet": _kisa(json.dumps(m[a], ensure_ascii=False))})

    # varlıklar
    lg = m.get("logolar") or ({"ana": m["logo"]} if m.get("logo") else {})
    gor_m = os.path.join(k, "gorseller", "gorseller.json")
    gorseller = _dosyalar(os.path.join(k, "gorseller"), {".jpg", ".jpeg", ".png", ".webp", ".heic"})
    cekimler = _dosyalar(os.path.join(k, "cekimler"), {".mp4", ".mov", ".m4v", ".webm", ".mkv"})
    cekimler += [y for y in _dosyalar(k, {".mp4", ".mov"}, 50) if os.path.dirname(y) == k]  # kökteki referans videolar
    muzik = _dosyalar(os.path.join(k, "muzik"), {".mp3", ".wav", ".m4a", ".txt"})
    fontlar = _dosyalar(os.path.join(k, "fontlar"), {".ttf", ".otf", ".woff", ".woff2"})
    varlik = [
        {"ad": "Logolar", "tur": "klasor", "sayi": len(lg),
         "dallar": [{"ad": a, "tur": "dosya", "yol": f} for a, f in lg.items()]},
        {"ad": "Font dosyaları", "tur": "klasor", "yol": "fontlar", "sayi": len(fontlar),
         "ozet": "markanın kendi fontları (kullanıcı koyar)" if fontlar else
                 "boş — fontlar ortak kütüphanede (video-fabrika/fontlar) ya da kullanıcı koyacak",
         "dallar": [{"ad": os.path.basename(f), "tur": "dosya", "yol": rel(f)} for f in fontlar]},
        {"ad": "Görseller", "tur": "klasor", "yol": "gorseller", "sayi": len(gorseller),
         "ozet": "manifest: gorseller/gorseller.json (açılış, ürün, odak, kullan)" if os.path.exists(gor_m) else "",
         "dallar": [{"ad": os.path.basename(f), "tur": "dosya", "yol": rel(f)} for f in gorseller]},
        {"ad": "Çekimler", "tur": "klasor", "yol": "cekimler", "sayi": len(cekimler),
         "dallar": [{"ad": os.path.basename(f), "tur": "dosya", "yol": rel(f)} for f in cekimler]},
        {"ad": "Müzik", "tur": "klasor", "yol": "muzik", "sayi": len(muzik),
         "ozet": "" if muzik else "müzik yok — video isteğinde sor",
         "dallar": [{"ad": os.path.basename(f), "tur": "dosya", "yol": rel(f)} for f in muzik]},
    ]

    # ilham
    il = H.ilham(kod)
    ilham_d = []
    for t in H.ILHAM_TURLERI:
        x = [i for i in il if i["tur"] == t]
        ilham_d.append({"ad": t, "tur": "klasor", "yol": f"ilham/{t}", "sayi": len(x),
                        "ozet": f"{sum(1 for i in x if i['analiz'])}/{len(x)} analiz edildi" if x else "boş",
                        "dallar": [{"ad": os.path.basename(i["dosya"]), "tur": "dosya", "yol": i["dosya"],
                                    "ozet": "analiz edildi" if i["analiz"] else "ANALİZ EDİLMEDİ"} for i in x]})

    # analizler
    ak = os.path.join(k, "hafiza", "analizler")
    analizler = sorted(f for f in os.listdir(ak) if f.endswith(".md")) if os.path.isdir(ak) else []

    # geçmiş işler (kurgu klasörleri)
    kk = os.path.join(k, "kurgu")
    isler = []
    if os.path.isdir(kk):
        for d in sorted(os.listdir(kk)):
            dk = os.path.join(kk, d)
            if os.path.isdir(dk) and not d.startswith("."):
                cikti = [f for f in os.listdir(dk) if f.lower().endswith(".mp4")]
                isler.append({"ad": d, "tur": "klasor", "yol": f"kurgu/{d}",
                              "ozet": f"{len(cikti)} video" if cikti else "çıktı yok"})

    og = [x for x in H._oku(os.path.join(k, "hafiza", "ogrenilenler.md")).splitlines() if x.startswith("- ")]
    bekleyen = [{"ad": a, "tur": "deger", "yol": f"marka.json#_kaynaklar.{a}", "ozet": d}
                for a, d in kay.items() if H._bekliyor(d)]

    dallar = [
        md("kimlik.md", "Kimlik"),
        {"ad": "Kesin bilgiler", "tur": "dosya", "yol": "marka.json", "dallar": kesin},
        md("stil.md", "Stil"),
        md("ton.md", "Ton"),
        md("kurallar.md", "Kurallar"),
        {"ad": "Öğrenilenler", "tur": "dosya", "yol": "hafiza/ogrenilenler.md", "sayi": len(og),
         "ozet": _kisa(og[-1][2:]) if og else "henüz yok"},
        {"ad": "Analizler", "tur": "klasor", "yol": "hafiza/analizler", "sayi": len(analizler),
         "dallar": [{"ad": a, "tur": "dosya", "yol": f"hafiza/analizler/{a}"} for a in analizler]},
        {"ad": "Varlıklar", "tur": "klasor", "dallar": varlik},
        {"ad": "İlham", "tur": "klasor", "yol": "ilham", "dallar": ilham_d},
        {"ad": "Geçmiş işler", "tur": "klasor", "yol": "kurgu", "sayi": len(isler), "dallar": isler},
    ]
    if bekleyen:
        dallar.append({"ad": "⚠ Onay bekleyenler", "tur": "klasor", "sayi": len(bekleyen), "dallar": bekleyen})
    return {"ad": m.get("ad", kod), "kod": kod, "klasor": k, "sehir": m.get("sehir", ""), "sektor": m.get("sektor", ""),
            "dallar": dallar}


def agac_metni(kod, derinlik=3):
    """Bilgi ağacının girintili metin hali (ajanın bağlamına konur; yaprakları dugum_oku ile açar)."""
    a = bilgi_agaci(kod)
    s = [f"{a['ad']} ({a['kod']}) — {a['sektor']} · {a['sehir']}"]

    def yaz(dugum, d):
        if d > derinlik:
            return
        for x in dugum.get("dallar", []):
            ek = []
            if x.get("sayi") is not None and x.get("tur") != "bolum":
                ek.append(str(x["sayi"]))
            if x.get("ozet"):
                ek.append(_kisa(x["ozet"], 90))
            yol = f"  [{x['yol']}]" if x.get("yol") else ""
            s.append("  " * d + f"- {x['ad']}" + (f": {' · '.join(ek)}" if ek else "") + yol)
            yaz(x, d + 1)

    yaz(a, 1)
    return "\n".join(s) + "\n"


# ------------------------------------------------------------------ yaprak okuma
_METIN = {".md", ".txt", ".json", ".csv", ".srt", ".vtt"}


def dugum_oku(kod, yol):
    """Ağaçtaki bir yolu aç: 'hafiza/stil.md#Video', 'marka.json#renkler', 'marka.json#anlatim.ton', 'gorseller/gorseller.json',
    bir klasör (liste döner). Yalnız marka klasörü içinde; ikili dosyalar için yalnız bilgi döner."""
    k = H.marka_klasoru(kod)
    dosya, _, parca = yol.partition("#")
    hedef = H.marka_yolu(k, dosya)
    if dosya == "marka.json" or dosya == "":
        m = H.marka_json(kod)
        if not parca:
            return json.dumps(m, ensure_ascii=False, indent=2)
        if parca == "iletisim":
            return json.dumps({a: m.get(a) for a in ("adres", "telefon", "cep", "whatsapp", "eposta", "instagram", "web",
                                                    "saatler") if m.get(a)}, ensure_ascii=False, indent=2)
        d = m
        for p in parca.split("."):
            if not isinstance(d, dict) or p not in d:
                raise H.HafizaHatasi(f"marka.json'da yok: {parca}")
            d = d[p]
        return json.dumps(d, ensure_ascii=False, indent=2) if not isinstance(d, str) else d
    if os.path.isdir(hedef):
        return "\n".join(os.path.relpath(y, k).replace("\\", "/") for y in _dosyalar(hedef))
    if not os.path.exists(hedef):
        raise H.HafizaHatasi(f"yok: {yol}")
    uz = os.path.splitext(hedef)[1].lower()
    if uz not in _METIN:
        boyut = os.path.getsize(hedef)
        analiz = H.marka_yolu(k, hedef + ".analiz.md")
        bilgi = f"ikili dosya: {hedef} ({round(boyut / 1024)} KB). Görmek için dosyayı doğrudan aç."
        if os.path.exists(analiz):
            bilgi += "\n\n" + H._oku(analiz)
        return bilgi
    metin = H._oku(hedef)
    if parca:
        b = H._bolum(metin, parca)
        if not b:
            raise H.HafizaHatasi(f"bölüm yok: {parca} ({dosya})")
        return f"## {parca}\n{b}\n"
    return metin
