# -*- coding: utf-8 -*-
"""Uçtan uca üretim hattı: araştırma → konu → senaryo → müzik → malzeme → kurgu → kalite → teslim.

Skill: fabrika/skills/uretim/SKILL.md. Ajan her aşamayı bu dosyadaki iş kaydına yazar; panel aynı kaydı okuyup hattı,
kontrol noktalarını (yarı otomatik) ve müzik sorusunu gösterir.

    python fabrika/fabrika.py uretim hazirlik <marka> [--tur video|animasyon]   → eksikler (JSON)
    python fabrika/fabrika.py uretim muzik <marka> [--tur …] [--adet 8]         → müzik seçenekleri (JSON)
    python fabrika/fabrika.py uretim baslat <marka> "<istek>" --mod tam|yari [--tur video|animasyon|otomatik]
    python fabrika/fabrika.py uretim asama <id> <aşama> <durum> [--ozet …] [--cikti yol …] [--soru …] [--secenek … …]
    python fabrika/fabrika.py uretim onay <id> <aşama> onay|revize [--not "…"]   (panelden kullanıcı)
    python fabrika/fabrika.py uretim durum <marka>                               → son iş + hazırlık özeti

Aşama durumları: bekliyor · surer · kontrol (yarı otomatikte kullanıcı onayı bekliyor) · onaylandi · revize · atlandi · hata
"""
import datetime as _dt
import glob
import json
import os
import re
import subprocess
import sys
import uuid

import hafiza as H
from guvenlik import dosya_kilidi, json_yaz, maskele

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ASAMALAR = [  # ad, başlık, skill
    ("hazirlik", "Hazırlık", "uretim"),
    ("arastirma", "Araştırma", "arastirma"),
    ("konu", "Konu ve fikir", "arastirma"),
    ("senaryo", "Senaryo ve sahne planı", "kurgu / animasyon"),
    ("muzik", "Müzik", "uretim"),
    ("malzeme", "Malzeme: çekim, web stok, Flow klipleri", "video-fabrika / tarayici / animasyon"),
    ("kurgu", "Kurgu ve render", "video-fabrika / kurgu"),
    ("kalite", "Kalite kapısı", "kalite"),
    ("teslim", "Teslim", "uretim"),
]
DURUMLAR = ("bekliyor", "surer", "kontrol", "onaylandi", "revize", "atlandi", "hata", "tamam")
SES_UZANTI = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")
SFX_DESEN = re.compile(r"sound ?effect|sfx|swoosh|whoosh|transition|laugh|clap|ding|elevenlabs|^[0-9a-f]{32}\.", re.I)


def _simdi():
    return _dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _marka(kod):
    klasor = H.marka_klasoru(kod)
    m = H.marka_json(kod)
    m["_klasor"] = klasor
    return m


def _is_klasoru(kod):
    return H.marka_yolu(H.marka_klasoru(kod), "uretim")


def _yaz(yol, veri):
    json_yaz(yol, veri)


_IS_ID = re.compile(r"([a-z0-9_-]+)_\d{8}-\d{4}(?:\d{2})?_[a-z0-9-]+(?:_[0-9a-f]{12})?")


def _is_yolu(is_id):
    es = _IS_ID.fullmatch(is_id)
    if not es:
        raise ValueError("geçersiz üretim iş kimliği")
    kod = es[1]
    klasor = H.marka_klasoru(kod)
    if os.path.basename(klasor) != kod:
        raise ValueError("iş kimliği geçerli bir marka kodu içermiyor")
    return H.marka_yolu(klasor, os.path.join("uretim", is_id + ".json"))


def is_oku(is_id):
    with open(_is_yolu(is_id), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ hazırlık (eksik listesi)
def hazirlik(kod, tur=None):
    """Her aşamanın girdisi var mı. Her madde: {asama, ad, durum: tamam|eksik|uyari, kim: kullanici|ajan, nasil}"""
    m = _marka(kod)
    k = m["_klasor"]
    out = []

    def ekle(asama, ad, tamam, kim, nasil, uyari=False):
        out.append({"asama": asama, "ad": ad, "durum": "tamam" if tamam else ("uyari" if uyari else "eksik"), "kim": kim,
                    "nasil": "" if tamam else nasil})

    try:
        import tarayici_mcp as T
        td = T.durum()
    except Exception:
        td = {"var": False, "siteler": []}
    siteler = td.get("siteler", [])
    ekle("arastirma", "Fabrika tarayıcısında Instagram girişi", "Instagram" in siteler, "kullanici",
         "Panel › Ayarlar › Kurulum rehberi › Tarayıcı ya da `fabrika.py tarayici ac` → instagram.com'da giriş yap")
    ekle("arastirma", "Fabrika tarayıcısında Google girişi (Search Console, Flow)", "Google" in siteler, "kullanici",
         "`fabrika.py tarayici ac` → accounts.google.com'da giriş yap (Search Console ve Google Flow aynı hesap)")
    ekle("arastirma", "Instagram hesabı", bool(m.get("instagram")), "kullanici", "marka.json › instagram")
    ekle("arastirma", "Rakip hesapları", bool(m.get("rakipler")), "kullanici",
         "rakip Instagram hesaplarını söyle → marka.json › rakipler (ajan ilk araştırmada aday önerir, sen onaylarsın)",
         uyari=True)
    ekle("arastirma", "Search Console mülkü", bool(m.get("search_console")), "kullanici",
         "Search Console'daki mülk adı (ör. sc-domain:ornekklinik.com) → marka.json › search_console", uyari=True)
    analizler = glob.glob(os.path.join(k, "hafiza", "analizler", "*.md"))
    taze = [a for a in analizler if re.search(r"_(instagram|search[_-]console|trend|rakip)_", os.path.basename(a))]
    ekle("arastirma", "Kayıtlı araştırma (Instagram / Search Console / trend)", bool(taze), "ajan",
         "ilk üretimde araştırma skill'i çalışır ve analiz kaydeder", uyari=True)
    kon = os.path.join(k, "kurgu", "konular.json")
    ekle("konu", "Konu listesi (konular.json)", os.path.exists(kon), "ajan", "araştırmadan sonra ajan yazar", uyari=True)

    # video malzemesi
    cek = m.get("cekimler") or "cekimler"
    cek_k = cek if os.path.isabs(str(cek)) else os.path.join(k, str(cek))
    n_cek = len([f for f in glob.glob(os.path.join(cek_k, "**", "*"), recursive=True)
                 if f.lower().endswith((".mp4", ".mov", ".avi", ".mkv"))]) if os.path.isdir(cek_k) else 0
    try:
        import anahtar as AN
        an = AN.durum()
    except Exception:
        an = {}
    if tur in (None, "video", "otomatik"):
        ekle("malzeme", f"Markanın kendi çekimleri ({n_cek} video)", n_cek >= 6, "kullanici",
             "çekimleri sohbete sürükle ya da `fabrika.py yukle <marka> <dosyalar>`; yoksa web stok + site fotoğrafı kullanılır",
             uyari=True)
        ekle("malzeme", "Web stok video anahtarı (Pexels / Pixabay)",
             an.get("pexels", {}).get("var") or an.get("pixabay", {}).get("var"), "kullanici",
             "Panel › Ayarlar › Bağlantılar › Stok video (Wikimedia Commons anahtarsız çalışır, seçenek az)", uyari=True)
    if tur in (None, "animasyon", "otomatik"):
        aa = m.get("animasyon_altyazi")
        ekle("senaryo", "Animasyon altyazı stili (CapCut'tan ölçülmüş)", bool(aa), "ajan",
             "markanın CapCut animasyonu analiz edilir (animasyon skill'i)")
        kart = os.path.join(k, "ilham", "animasyon", "karakterler.md")
        ekle("senaryo", "Karakter / sahne kartı", os.path.exists(kart), "ajan",
             "ilk animasyonda ajan kartı çıkarır, onayına sunar", uyari=True)
        kap = (aa or {}).get("kurgu", {}).get("kapanis", "")
        kap_yol = re.search(r"([A-Za-z]:[/\\][^ ]+?\.(?:mp4|mov))", kap or "")
        yerel = glob.glob(os.path.join(k, "ilham", "animasyon", "kapanis*"))
        ekle("kurgu", "Animasyon kapanışı", bool(yerel) or bool(kap_yol and os.path.exists(kap_yol.group(1))), "kullanici",
             "kapanış klibini (logo animasyonu) ilham/animasyon/ klasörüne koy", uyari=True)
    ekle("senaryo", "ElevenLabs anahtarı (seslendirme, karakter sesleri, ses kontrolü)",
         an.get("elevenlabs", {}).get("var"), "kullanici", "Panel › Ayarlar › Bağlantılar › ElevenLabs", uyari=True)

    # font: hafızada adı geçen her ailenin dosyası bilgisayarda var mı
    bulunamayan = sorted({a for a in _aileler(m) if not _font_var(a, k)})
    ekle("kurgu", "Font dosyaları", not bulunamayan, "kullanici",
         "bulunamayan: " + ", ".join(bulunamayan) + " → font dosyasını <marka>/fontlar/ klasörüne koy")
    onay = []
    try:
        import hafiza as H
        onay = [x for x in re.findall(r"⚠[^\n]*", H.ozet(kod) or "") if "Onay bekleyenler" not in x]
    except Exception:
        pass
    for o in onay[:4]:
        out.append({"asama": "hazirlik", "ad": "Onay bekleyen bilgi", "durum": "uyari", "kim": "kullanici", "nasil": o[:200]})
    eksik = [x for x in out if x["durum"] == "eksik"]
    return {"marka": kod, "tur": tur, "maddeler": out, "eksik": len(eksik),
            "uyari": len([x for x in out if x["durum"] == "uyari"]),
            "engel": [x["ad"] for x in eksik if x["kim"] == "kullanici"]}


def _aileler(m):
    out = set()
    for v in list((m.get("yazi") or {}).values()) + [m.get("animasyon_altyazi") or {}]:
        if isinstance(v, dict) and v.get("aile"):
            out.add(v["aile"][0])
    return out


_FONT_DOSYALARI = None


def _font_var(aile, marka_k):
    global _FONT_DOSYALARI
    if _FONT_DOSYALARI is None:
        kl = [os.path.join(KOK, "video-fabrika", "fontlar"), os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"),
              os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
        _FONT_DOSYALARI = [os.path.basename(f) for d in kl for f in glob.glob(os.path.join(d, "**", "*.*"), recursive=True)
                           if f.lower().endswith((".ttf", ".otf", ".woff2", ".woff"))]
    yerel = [os.path.basename(f) for f in glob.glob(os.path.join(marka_k, "fontlar", "*.*"))]
    sik = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    hedef = sik(aile)
    return any(sik(os.path.splitext(f)[0]).startswith(hedef[:max(5, len(hedef) - 6)]) for f in yerel + _FONT_DOSYALARI)


# ------------------------------------------------------------------ müzik seçenekleri
_ONBELLEK = os.path.join(os.path.expanduser("~"), ".videofabrika", "muzik_onbellek.json")


def _sure(yol):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", yol],
                           capture_output=True, text=True, timeout=20)
        return float(r.stdout.strip() or 0)
    except Exception:
        return 0.0


def _bpm(yol):
    try:
        sys.path.insert(0, os.path.join(KOK, "video-fabrika"))
        from motor import ritim
        return int(round(ritim.analiz(yol, bas=5.0, sure=30.0)["bpm"]))
    except Exception:
        return None


def _bilgi(yol, onb):
    an = f"{yol}|{int(os.path.getmtime(yol))}"
    if an not in onb:
        onb[an] = {"sure": round(_sure(yol), 1), "bpm": _bpm(yol)}
    return onb[an]


def _bilinen_klasorler():
    """Windows'un İndirilenler ve Müzik klasörleri (kullanıcı taşıdıysa yeni yeri, ör. D:\\Downloads)."""
    out = []
    if os.name == "nt":
        import ctypes
        import uuid
        from ctypes import wintypes
        for g in ("374DE290-123F-4565-9164-39C4925E467B", "4BD8D571-6D19-48D3-BE97-422220080E43"):  # Downloads, Music
            try:
                kimlik = uuid.UUID(g).bytes_le
                buf = ctypes.c_wchar_p()
                if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.c_char_p(kimlik), 0, None, ctypes.byref(buf)) == 0:
                    out.append(buf.value)
                    ctypes.windll.ole32.CoTaskMemFree(buf)
            except Exception:
                pass
    ev = os.path.expanduser("~")
    for d in (os.path.join(ev, "Downloads"), os.path.join(ev, "Music")):
        if d not in out:
            out.append(d)
    return [d for d in out if os.path.isdir(d)]


def muzik_secenekleri(kod, tur=None, adet=8, tara=None):
    """Sıra: markanın muzik/ klasörü → markanın önceki işlerinde kullandığı müzikler (marka.json › muzik_gecmisi) →
    indirilenlerdeki uygun müzikler (efekt ve seslendirme dosyaları elenir; tarifteki BPM aralığına yakın olan önce)."""
    m = _marka(kod)
    try:
        with open(_ONBELLEK, encoding="utf-8") as f:
            onb = json.load(f)
    except (OSError, ValueError):
        onb = {}
    tarif = (m.get("varsayilan") or {}).get("muzik_tarifi", "")
    aa = m.get("animasyon_altyazi") or {}
    if tur == "animasyon" and aa.get("kurgu", {}).get("muzik"):
        tarif = aa["kurgu"]["muzik"]
    ar = re.search(r"(\d{2,3})\s*[-–]\s*(\d{2,3})\s*BPM", tarif or "", re.I)
    aralik = (int(ar.group(1)), int(ar.group(2))) if ar else None
    adaylar, goruldu = [], set()

    def ekle(yol, kaynak, neden, oncelik):
        yol = os.path.normpath(yol)
        if yol.lower() in goruldu or not os.path.isfile(yol):
            return
        goruldu.add(yol.lower())
        b = _bilgi(yol, onb)
        if b["sure"] and b["sure"] < 12:
            return
        puan = oncelik
        if aralik and b["bpm"]:
            bpm = b["bpm"]
            uy = min(abs(bpm - x) for x in (aralik[0], aralik[1], bpm * 2 if bpm < aralik[0] else bpm)) if not (aralik[0] <= bpm <= aralik[1]) else 0
            if aralik[0] <= bpm * 2 <= aralik[1] or aralik[0] <= bpm / 2 <= aralik[1]:
                uy = min(uy, 4)
            puan -= min(uy, 40) / 10
        adaylar.append({"yol": yol, "ad": os.path.splitext(os.path.basename(yol))[0], "kaynak": kaynak, "neden": neden,
                        "sure": b["sure"], "bpm": b["bpm"], "puan": round(puan, 2)})

    for f in sorted(glob.glob(os.path.join(m["_klasor"], "muzik", "*"))):
        if f.lower().endswith(SES_UZANTI):
            ekle(f, "marka klasörü", "markanın müzik klasöründe", 10)
    for g in m.get("muzik_gecmisi") or []:
        if tur and g.get("tur") and g["tur"] != tur:
            continue
        ekle(g.get("yol", ""), "önceki iş", f"kullanıldı: {g.get('is', 'önceki iş')} (seviye {g.get('seviye', '?')})", 8)
    # indirilenlerde markanın önceki müziklerine / tarifine benzeyen adlar öne (turkish, istanbul, cartoon…)
    anahtar = {w for g in (m.get("muzik_gecmisi") or []) for w in re.findall(r"[a-z]{4,}", os.path.basename(g.get("yol", "")).lower())}
    anahtar |= set(re.findall(r"[a-zçğıöşü]{5,}", (tarif or "").lower()))
    anahtar -= {"music", "background", "videos", "royalty", "copyright", "free", "seviye"}
    for kl in (tara or _bilinen_klasorler()):
        if not os.path.isdir(kl):
            continue
        sesler = [f for f in os.listdir(kl) if f.lower().endswith(SES_UZANTI) and not SFX_DESEN.search(f)]
        for f in sorted(sesler, key=lambda x: -os.path.getmtime(os.path.join(kl, x)))[:250]:
            if True:
                ortak = anahtar & set(re.findall(r"[a-z]{4,}", f.lower()))
                ekle(os.path.join(kl, f), "indirilenler", "benzer: " + ", ".join(sorted(ortak)) if ortak else "bilgisayarında",
                     3 + min(2, len(ortak)))
    os.makedirs(os.path.dirname(_ONBELLEK), exist_ok=True)
    with open(_ONBELLEK, "w", encoding="utf-8") as f:
        json.dump(onb, f)
    adaylar.sort(key=lambda a: -a["puan"])
    tek, imza = [], set()
    for a in adaylar:  # aynı parçanın "(1)" kopyaları tek seçenek
        i = (round(a["sure"] or 0), a["bpm"])
        if a["sure"] and i in imza:
            continue
        imza.add(i)
        tek.append(a)
    adaylar = tek
    return {"marka": kod, "tur": tur, "tarif": tarif, "bpm_aralik": aralik, "secenekler": adaylar[:adet],
            "not": "Kullanıcıya sor: 'Hangi müziği kullanalım?' — seçenekleri numarayla, süre/BPM ile göster; "
                   "'kendin seç' derse puanı en yüksek olanı al; yeni müzik yüklerse muzik/ klasörüne koy."}


# ------------------------------------------------------------------ iş kaydı
def baslat(kod, istek, mod="yari", tur="otomatik"):
    if mod not in ("tam", "yari"):
        raise ValueError("mod: tam | yari")
    kod = os.path.basename(H.marka_klasoru(kod))
    if not istek or not istek.strip():
        raise ValueError("üretim isteği boş olamaz")
    slug = re.sub(r"[^a-z0-9]+", "-", istek.lower().translate(str.maketrans("çğıöşüâî", "cgiosuai")))[:32].strip("-") or "is"
    is_id = f"{kod}_{_dt.datetime.now().strftime('%Y%m%d-%H%M%S')}_{slug}_{uuid.uuid4().hex[:12]}"
    veri = {"id": is_id, "marka": kod, "istek": istek, "mod": mod, "tur": tur, "olusturma": _simdi(), "guncelleme": _simdi(),
            "durum": "surer", "asamalar": [{"ad": a, "baslik": b, "skill": s, "durum": "bekliyor", "ozet": "", "ciktilar": [],
                                            "soru": None, "secenekler": [], "kullanici": None} for a, b, s in ASAMALAR]}
    _yaz(_is_yolu(is_id), veri)
    return veri


def bildir(baslik, metin):
    """Windows bildirimi (arka planda; panel kapalıyken de görünür). Kapatmak: VF_BILDIRIM=0 ya da
    ~/.videofabrika/ayar.json › "bildirim": false"""
    if os.environ.get("VF_BILDIRIM") == "0":
        return False
    try:
        with open(os.path.join(os.path.expanduser("~"), ".videofabrika", "ayar.json"), encoding="utf-8") as f:
            if json.load(f).get("bildirim") is False:
                return False
    except (OSError, ValueError):
        pass
    from takvim import _bildir
    return _bildir(baslik, metin)


def _is_durumu(asamalar):
    if any(a["ad"] == "teslim" and a["durum"] in ("tamam", "onaylandi") for a in asamalar):
        return "bitti"
    if any(a["durum"] == "hata" for a in asamalar):
        return "hata"
    if any(a["durum"] == "kontrol" or (a.get("soru") and a["durum"] in ("bekliyor", "surer")) for a in asamalar):
        return "bekliyor"
    return "surer"


def asama(is_id, ad, durum, ozet=None, ciktilar=None, soru=None, secenekler=None):
    with dosya_kilidi(_is_yolu(is_id) + ".lock"):
        return _asama(is_id, ad, durum, ozet, ciktilar, soru, secenekler)


def _asama(is_id, ad, durum, ozet, ciktilar, soru, secenekler):
    if durum not in DURUMLAR:
        raise ValueError("durum: " + " | ".join(DURUMLAR))
    v = is_oku(is_id)
    a = next((x for x in v["asamalar"] if x["ad"] == ad), None)
    if a is None:
        raise ValueError("aşama yok: " + ad + " (olanlar: " + ", ".join(x[0] for x in ASAMALAR) + ")")
    onceki_durum = (v.get("durum"), next((x["ad"] for x in v["asamalar"] if x.get("durum") in ("kontrol", "hata")), None))
    a["durum"] = durum
    a["zaman"] = _simdi()
    if ozet is not None:
        a["ozet"] = maskele(ozet)
    if ciktilar:
        a["ciktilar"] = [os.path.abspath(c) if os.path.exists(c) else c for c in ciktilar]
    if soru is not None:
        a["soru"] = maskele(soru) or None
    elif durum in ("tamam", "onaylandi", "atlandi", "hata"):
        a["soru"] = None
    if secenekler is not None:
        a["secenekler"] = secenekler
    if durum in ("surer", "onaylandi", "tamam"):
        a["kullanici"] = a.get("kullanici") if durum != "surer" else None
    v["guncelleme"] = _simdi()
    v["durum"] = _is_durumu(v["asamalar"])
    _yaz(_is_yolu(is_id), v)
    if (durum in ("kontrol", "hata") or soru) and onceki_durum != (v["durum"], ad):
        etiket = {x[0]: x[1] for x in ASAMALAR}.get(ad, ad)
        try:
            with open(os.path.join(KOK, v["marka"], "marka.json"), encoding="utf-8") as f:
                mj = json.load(f)
            marka = mj.get("ad") or mj.get("kisa_ad") or v["marka"]
        except (OSError, ValueError, KeyError):
            marka = v.get("marka", "")
        bildir(f"Video Fabrika · {marka}",
               (f"{etiket}: hata — " + (ozet or "")) if v["durum"] == "hata" else
               (f"{etiket}: {soru}" if soru else f"{etiket} hazır — onayın bekleniyor (Pano › Üretim hattı)"))
    return v


def onay(is_id, ad, karar, not_=""):
    """Kullanıcının bekleyen kontrol noktası kararını atomik olarak kaydet."""
    if karar not in ("onay", "revize"):
        raise ValueError("karar: onay | revize")
    yol = _is_yolu(is_id)
    with dosya_kilidi(yol + ".lock"):
        v = is_oku(is_id)
        a = next((x for x in v["asamalar"] if x["ad"] == ad), None)
        if a is None or not (a["durum"] == "kontrol" or (a.get("soru") and a["durum"] in ("bekliyor", "surer"))):
            raise ValueError("aşama artık onay beklemiyor")
        a["kullanici"] = {"karar": karar, "not": maskele(not_), "zaman": _simdi()}
        if ad == "muzik" and karar == "onay" and str(not_).isdigit():
            secenekler = a.get("secenekler") or []
            i = int(not_) - 1
            if 0 <= i < len(secenekler) and secenekler[i].get("yol"):
                a["kullanici"]["muzik"] = secenekler[i]["yol"]
        a["durum"] = "onaylandi" if karar == "onay" else "revize"
        a["soru"] = None
        v["durum"] = _is_durumu(v["asamalar"])
        v["guncelleme"] = _simdi()
        _yaz(yol, v)
    return v


def isler(kod, sinir=10):
    kod = os.path.basename(H.marka_klasoru(kod))
    yollar = []
    for yol in glob.glob(os.path.join(_is_klasoru(kod), "*.json")):
        ad = os.path.splitext(os.path.basename(yol))[0]
        es = _IS_ID.fullmatch(ad)
        if es and es[1] == kod:
            try:
                yollar.append((os.path.getmtime(yol), ad))
            except OSError:
                continue
    out = []
    for _, is_id in sorted(yollar, reverse=True):
        try:
            v = is_oku(is_id)
            if isinstance(v, dict) and v.get("id") == is_id and isinstance(v.get("asamalar"), list):
                out.append(v)
        except (OSError, ValueError, H.HafizaHatasi):
            continue
        if len(out) >= sinir:
            break
    return out


def durum(kod, hazirlik_da=True):
    kod = os.path.basename(H.marka_klasoru(kod))
    ls = isler(kod, 6)
    oto = []
    try:
        import takvim as T
        oto = [{"id": g["id"], "baslik": g["baslik"], "sonraki": T.sonraki_zaman(g)} for g in T.liste(kod)
               if g.get("tekrar") and str(g.get("baslik", "")).startswith("Otopilot") and g.get("durum") in ("planlandi", "tekrar", "calisiyor")]
    except Exception:
        pass
    return {"marka": kod, "aktif": next((x for x in ls if x.get("durum") != "bitti"), None), "son": ls[:6],
            "hazirlik": hazirlik(kod) if hazirlik_da else None, "otopilot": oto}


def son_muzik(kod, tur=None):
    """Son onaylı ve hâlâ kullanılabilir müziği seç."""
    adaylar = []
    for v in isler(kod):
        if tur in ("video", "animasyon") and v.get("tur") not in (None, "otomatik", tur):
            continue
        a = next((x for x in v["asamalar"] if x.get("ad") == "muzik"), None)
        if not a or a.get("durum") not in ("tamam", "onaylandi"):
            continue
        onay = a.get("kullanici") or {}
        yollar = [onay.get("muzik")] + (a.get("ciktilar") or [])
        for c in yollar:
            if c and os.path.isfile(c) and c.lower().endswith(SES_UZANTI):
                adaylar.append((onay.get("zaman") or a.get("zaman") or v.get("olusturma", ""), c, v["id"]))
                break
    if adaylar:
        _, yol, is_id = max(adaylar)
        return {"yol": yol, "kaynak": f"üretim işi {is_id}"}
    for x in _marka(kod).get("muzik_gecmisi") or []:
        if tur in ("video", "animasyon") and x.get("tur") not in (None, "otomatik", tur):
            continue
        if os.path.isfile(x.get("yol", "")):
            return {"yol": x["yol"], "kaynak": x.get("is", "muzik_gecmisi"), "seviye": x.get("seviye")}
    return None


GUNLER = {"pzt": 0, "sal": 1, "car": 2, "çar": 2, "per": 3, "cum": 4, "cmt": 5, "paz": 6}
GUN_AD = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


def otopilot(kod, gun="pzt", saat="09:00", tur="otomatik", istek=None, sil=False):
    """Haftalık otomatik üretim: Windows Görev Zamanlayıcısı'nda (takvim.py) her hafta aynı gün/saatte TAM OTOMATİK
    üretim. Kullanıcı başında değil: müzik sorusu yerine son onaylanan müzik (son_muzik); o da yoksa iş müzik
    aşamasında durur ve bildirim gelir. Hiçbir şey yayınlanmaz; teslim dosyası + bildirim."""
    import datetime as dt
    import takvim as T
    kod = os.path.basename(H.marka_klasoru(kod))
    if sil:
        n = 0
        for g in T.liste(kod):
            if g.get("tekrar") and g.get("baslik", "").startswith("Otopilot"):
                T.sil(g["id"])
                n += 1
        return {"silinen": n}
    g_ = GUNLER.get(gun.lower()[:3])
    if g_ is None:
        raise SystemExit("gün: " + ", ".join(GUNLER))
    hh, mm = map(int, saat.split(":"))
    simdi = dt.datetime.now()
    z = simdi.replace(hour=hh, minute=mm, second=0, microsecond=0) + dt.timedelta(days=(g_ - simdi.weekday()) % 7)
    if z <= simdi:
        z += dt.timedelta(days=7)
    istem = istek or "Bu haftanın içeriğini üret: araştır, en güçlü konuyu seç, videoyu/animasyonu çıkar."
    g = T.planla(kod, istem, z.isoformat(timespec="minutes"), baslik=f"Otopilot · her {GUN_AD[g_]} {saat}", tekrar="haftalik",
                 kim="uretim otopilot", uretim_turu=tur)
    return {"gorev": g["id"], "ilk": g["zaman"], "muzik": son_muzik(kod, tur)}


def otopilot_istemi(gorev):
    kod = gorev["marka"]
    # Eski görevlerin istemine gömülmüş kurulum anındaki müzik cümlesini yenile.
    istem, _, eski = gorev["istem"].partition(" Mod: TAM OTOMATİK (uretim skill'i,")
    es = re.search(r"--tur (video|animasyon|otomatik)", eski)
    tur = gorev.get("uretim_turu") or (es[1] if es else "otomatik")
    muz = son_muzik(kod, tur)
    if not muz:
        v = baslat(kod, istem, "tam", tur)
        asama(v["id"], "muzik", "kontrol", soru="Otopilot için hangi müziği onaylıyorsun?")
        return None
    return (f'{istem} Mod: TAM OTOMATİK. Üretim işini {tur} türünde aç. '
            f'Bu çalışmada onaylı müziği kullan: {muz["yol"]}. Müzik seçimini yine sorma. '
            'Gönderi taslağı ve kapağı son kalite denetiminden önce hazırla. '
            'Kalite raporunu --kaydet ile çıktının yanına yaz. Yayınlama.')


YAYIN_DOSYA = "yayinlar.json"


def yayin_kaydet(kod, video, url=None, tarih=None, olcum_gun=3):
    """Kullanıcı videoyu paylaştığını söyleyince: <marka>/uretim/yayinlar.json'a yazar ve olcum_gun sonra Instagram
    sonuçlarını (izlenme, beğeni, yorum, kaydetme) fabrika tarayıcısıyla okuyup hafızaya öğrenilen olarak yazacak tek
    seferlik bir görev planlar. Ölçüm Instagram girişi ister; giriş yoksa görev bunu raporlar."""
    import datetime as dt
    import takvim as T
    yol = os.path.join(_is_klasoru(kod), YAYIN_DOSYA)
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    try:
        ls = json.load(open(yol, encoding="utf-8"))
    except (OSError, ValueError):
        ls = []
    t = tarih or _simdi()
    kayit = {"video": os.path.abspath(video) if os.path.exists(video) else video, "url": url, "tarih": t, "olcumler": []}
    if os.path.exists(video):  # videonun ölçülebilir özellikleri: sonuçla birlikte neyin işe yaradığını gösterir
        try:
            import kalite_ek as KE
            kd = KE.kurgu_bul(video)
            kayit["ozellik"] = {"acilis": KE.acilis_profili(video, kd), "sure": round(KE._olcu(video)[2], 1),
                                "tur": "animasyon" if KE.animasyon_mu(kd, video) else "video"}
        except Exception:
            pass
    zaman = (dt.datetime.now() + dt.timedelta(days=olcum_gun)).replace(hour=11, minute=0, second=0, microsecond=0)
    istem = (f"Yayın sonucu ölçümü: {url or os.path.basename(video)} ({t} paylaşıldı). Fabrika tarayıcısında (MCP tarayici) "
             "gönderiyi aç; izlenme, beğeni, yorum, kaydetme, paylaşım sayılarını ve öne çıkan yorumları oku. "
             f"`fabrika.py uretim yayin-olcum {kod} \"{kayit['video']}\" --veri '<json>'` ile kaydet; markanın önceki "
             "yayınlarıyla (yayinlar.json › ozellik: açılış, süre, tür) karşılaştırıp neyin işe yaradığını tek cümleyle `fabrika.py ogren` ile hafızaya yaz. "
             "Instagram girişi yoksa yalnız bunu raporla.")
    try:
        g = T.planla(kod, istem, zaman.isoformat(timespec="minutes"), baslik="Yayın ölçümü · " + os.path.basename(video)[:60],
                     kim="uretim yayin")
        kayit["olcum_gorevi"] = g["id"]
    except SystemExit as e:
        kayit["olcum_gorevi"] = None
        kayit["not"] = str(e)
    ls.insert(0, kayit)
    _yaz(yol, ls)
    return kayit


def yayin_olcum(kod, video, veri):
    yol = os.path.join(_is_klasoru(kod), YAYIN_DOSYA)
    ls = json.load(open(yol, encoding="utf-8"))
    v = os.path.abspath(video) if os.path.exists(video) else video
    k = next((x for x in ls if x["video"] == v or os.path.basename(x["video"]) == os.path.basename(v)), None)
    if not k:
        raise SystemExit("bu video yayın kaydında yok")
    k["olcumler"].append({"zaman": _simdi(), **(json.loads(veri) if isinstance(veri, str) else veri)})
    _yaz(yol, ls)
    return k


def cli(a):
    if a.islem == "otopilot":
        return otopilot(a.marka, a.gun, a.saat, a.tur or "otomatik", a.istek, a.sil)
    if a.islem == "son-muzik":
        return son_muzik(a.marka)
    if a.islem == "yayin":
        return yayin_kaydet(a.marka, a.istek, a.url)
    if a.islem == "yayin-olcum":
        return yayin_olcum(a.marka, a.istek, a.veri)
    if a.islem == "hazirlik":
        return hazirlik(a.marka, a.tur)
    if a.islem == "muzik":
        return muzik_secenekleri(a.marka, a.tur, a.adet)
    if a.islem == "baslat":
        return baslat(a.marka, a.istek, a.mod, a.tur or "otomatik")
    if a.islem == "asama":
        sec = None
        if a.secenek:
            sec = []
            for s in a.secenek:
                try:
                    sec.append(json.loads(s))
                except ValueError:
                    sec.append({"etiket": s})
        return asama(a.marka, a.asama, a.durum, a.ozet, a.cikti, a.soru, sec)
    if a.islem == "onay":
        return onay(a.marka, a.asama, a.durum, a.not_ or "")
    if a.islem == "durum":
        return durum(a.marka, not a.hizli)
    raise SystemExit(__doc__)
