# -*- coding: utf-8 -*-
"""Video Fabrika — marka hafızası (tek doğruluk kaynağı).

Her marka proje kökünde kendi klasöründe yaşar (ör. ornekklinik/):
  marka.json            kesin bilgiler: ad, renkler, fontlar (yazi), logo, iletişim, varsayılan stil… (motor da bunu okur)
  hafiza/kimlik.md      kim, ne iş yapar, kime hitap eder
  hafiza/stil.md        görsel tarz: ## Genel · ## Tasarım · ## Video · ## Animasyon
  hafiza/ton.md         anlatım dili
  hafiza/kurallar.md    kesin kurallar (mevzuat, yasaklar, kullanıcı kararları)
  hafiza/ogrenilenler.md tarihli öğrenme günlüğü
  hafiza/analizler/     Instagram, Search Console, trend… raporları (tarihli)
  hafiza/.gecmis/       her değişiklikten önceki sürüm (hiçbir şey kaybolmaz)
  fontlar/              markanın fontları (kullanıcı koyar)
  ilham/tasarim|video|animasyon/   kullanıcının bıraktığı örnekler
Ortak (bütün markalar): fabrika/ortak/kurallar.md, fabrika/ortak/ogrenilenler.md

Bütün ajanlar (Claude, Codex, Antigravity, proxy modeller, yerel ajanlar) bu modülü MCP sunucusu (mcp_sunucu.py) ya da
komut satırı (fabrika.py) üzerinden kullanır. Bir marka için iş yapmadan önce ozet(kod) okunur.
"""
import datetime as _dt
import json
import os
import re
import shutil
import time
import tempfile
from guvenlik import kapsamli_yol, gizli_alan, maskele

FABRIKA = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(FABRIKA)  # <proje klasörü>
ORTAK = os.path.join(FABRIKA, "ortak")

DOSYALAR = ["kimlik.md", "stil.md", "ton.md", "kurallar.md", "ogrenilenler.md"]
ILHAM_TURLERI = ["tasarim", "video", "animasyon"]
_MEDYA = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".pdf", ".svg", ".ai", ".psd", ".mp4", ".mov", ".webm",
          ".mkv", ".m4v", ".mp3", ".wav", ".m4a", ".txt", ".md"}


class HafizaHatasi(Exception):
    pass


def _simdi():
    return _dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def _bugun():
    return _dt.date.today().isoformat()


def _oku(yol, varsayilan=""):
    if not os.path.exists(yol):
        return varsayilan
    with open(yol, encoding="utf-8") as f:
        return f.read()


def _yedekle(yol, klasor_gecmis):
    """Dosyanın şimdiki halini .gecmis/<ad>/<zaman><uzantı> olarak sakla."""
    if not os.path.exists(yol):
        return None
    ad, uz = os.path.splitext(os.path.basename(yol))
    hedef_k = os.path.join(klasor_gecmis, ad)
    os.makedirs(hedef_k, exist_ok=True)
    hedef = os.path.join(hedef_k, _dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f") + uz)
    shutil.copy2(yol, hedef)
    return hedef


def _yaz(yol, icerik, gecmis):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    _yedekle(yol, gecmis)
    fd, gecici = tempfile.mkstemp(dir=os.path.dirname(yol), suffix=".yaziliyor")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(maskele(icerik) if yol.endswith(".md") else icerik)
        os.replace(gecici, yol)
    finally:
        if os.path.exists(gecici):
            os.unlink(gecici)


# ------------------------------------------------------------------ markalar
def _kod_temizle(kod):
    kod = (kod or "").strip().lower().translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    return re.sub(r"[^a-z0-9_-]+", "", kod)


def markalar():
    """Proje kökündeki marka klasörleri (marka.json olanlar)."""
    out = []
    for ad in sorted(os.listdir(KOK)):
        k = os.path.join(KOK, ad)
        if os.path.normcase(os.path.realpath(k)) != os.path.normcase(k):
            continue
        mj = os.path.join(k, "marka.json")
        if os.path.isfile(mj) and os.path.normcase(os.path.realpath(mj)) == os.path.normcase(mj):
            try:
                m = json.loads(_oku(mj, "{}"))
            except (OSError, ValueError):
                continue
            if not isinstance(m, dict):
                continue
            out.append({"kod": ad, "ad": m.get("ad", ad), "sehir": m.get("sehir", ""), "sektor": m.get("sektor", ""),
                        "klasor": os.path.join(KOK, ad)})
    return out


def marka_klasoru(kod):
    kod_ = _kod_temizle(kod)
    hepsi = markalar()
    for m in hepsi:
        if m["kod"] == kod_:
            return m["klasor"]
    for m in hepsi:
        if kod_ and _kod_temizle(m["ad"]).startswith(kod_):
            return m["klasor"]
    if kod_:  # takma adla: "kasap", "örnek klinik", "örnek kasap", "lokanta"…
        import bilgi_agaci  # geç içe aktarma (döngüsel bağımlılık yok: o modül yalnız tam kodla çağırır)
        aday = bilgi_agaci.marka_tani(kod)
        if aday:
            return next(m["klasor"] for m in hepsi if m["kod"] == aday[0][0])
    var = ", ".join(m["kod"] for m in hepsi)
    raise HafizaHatasi(f"marka bulunamadı: '{kod}' (var olanlar: {var})")


def _hafiza_k(kod):
    return marka_yolu(marka_klasoru(kod), "hafiza")


def _gecmis_k(kod):
    if kod == "ortak":
        return os.path.join(ORTAK, ".gecmis")
    return os.path.join(_hafiza_k(kod), ".gecmis")


def _dosya_yolu(kod, dosya):
    dosya = os.path.basename(dosya)
    if not dosya.endswith(".md") and dosya != "marka.json":
        dosya += ".md"
    if kod == "ortak":
        return os.path.join(ORTAK, dosya)
    if dosya == "marka.json":
        return os.path.join(marka_klasoru(kod), "marka.json")
    return marka_yolu(marka_klasoru(kod), os.path.join("hafiza", dosya))


def marka_json(kod):
    return json.loads(_oku(os.path.join(marka_klasoru(kod), "marka.json"), "{}"))


# ------------------------------------------------------------------ okuma / yazma
def oku(kod, dosya):
    """kod: marka kodu ya da 'ortak'; dosya: kimlik, stil, ton, kurallar, ogrenilenler, marka.json ya da analizler/<ad>.md"""
    if dosya.startswith("analizler/"):
        yol = marka_yolu(marka_klasoru(kod), os.path.join("hafiza", "analizler", os.path.basename(dosya)))
    else:
        yol = _dosya_yolu(kod, dosya)
    if not os.path.exists(yol):
        raise HafizaHatasi(f"dosya yok: {yol}")
    return _oku(yol)


def yaz(kod, dosya, icerik, kim="?"):
    """Dosyayı tamamen değiştir (önceki sürüm .gecmis'e). Ekleme için ogrenilen_ekle / kural_ekle / bolum_yaz kullan."""
    yol = _dosya_yolu(kod, dosya)
    if dosya.endswith("marka.json") or os.path.basename(yol) == "marka.json":
        json.loads(icerik)  # bozuk JSON yazılmasın
    _yaz(yol, icerik, _gecmis_k(kod))
    _gunluk(kod, f"{os.path.basename(yol)} yeniden yazıldı", kim)
    return yol


def bolum_yaz(kod, dosya, baslik, icerik, kim="?"):
    """Markdown dosyasında '## baslik' bölümünün içeriğini değiştir (yoksa sona ekle)."""
    if os.path.basename(dosya) == "marka.json":
        raise HafizaHatasi("marka.json için alan güncellemesini kullan")
    yol = _dosya_yolu(kod, dosya)
    metin = _oku(yol)
    desen = re.compile(rf"(^## {re.escape(baslik)}[ \t]*\n)(.*?)(?=^## |\Z)", re.M | re.S)
    yeni_govde = icerik.strip() + "\n\n"
    if desen.search(metin):
        metin = desen.sub(lambda m: m.group(1) + yeni_govde, metin, count=1)
    else:
        metin = metin.rstrip() + f"\n\n## {baslik}\n{yeni_govde}"
    _yaz(yol, metin, _gecmis_k(kod))
    _gunluk(kod, f"{os.path.basename(yol)} › {baslik} güncellendi", kim)
    return yol


def _satir_ekle(kod, dosya, bolum, satir, kim):
    yol = _dosya_yolu(kod, dosya)
    metin = _oku(yol, f"# {dosya}\n")
    m = re.search(rf"^## {re.escape(bolum)}[ \t]*\n", metin, re.M)
    if m:
        # bölümün sonuna (bir sonraki ## öncesine) ekle
        son = re.search(r"^## ", metin[m.end():], re.M)
        kes = m.end() + (son.start() if son else len(metin) - m.end())
        once = metin[:kes].rstrip("\n") + "\n"
        metin = once + satir + "\n" + ("\n" + metin[kes:] if son else "")
    else:
        metin = metin.rstrip() + f"\n\n## {bolum}\n{satir}\n"
    _yaz(yol, metin, _gecmis_k(kod))
    return yol


def ogrenilen_ekle(kod, metin, kaynak="", kim="?", konu="Genel"):
    """Öğrenme günlüğüne tarihli satır: '- 2026-12-08 · kaynak · kim: metin'."""
    satir = f"- {_bugun()} · {kaynak or 'kaynak yok'} · {kim}: {metin.strip()}"
    return _satir_ekle(kod, "ogrenilenler.md", konu, satir, kim)


def kural_ekle(kod, metin, kaynak="kullanıcı", kim="?"):
    """Kesin kural / kullanıcı kararı (kurallar.md › Kullanıcı kararları)."""
    satir = f"- {metin.strip()}  _({kaynak}, {_bugun()})_"
    yol = _satir_ekle(kod, "kurallar.md", "Kullanıcı kararları", satir, kim)
    _gunluk(kod, f"kural eklendi: {metin.strip()[:80]}", kim)
    return yol


def alan_guncelle(kod, alan, deger, kaynak, kim="?"):
    """marka.json'da noktalı alan yolu ('renkler.ana', 'yazi.baslik.aile') → değer; kaynağı _kaynaklar'a yazılır."""
    if kod == "ortak":
        raise HafizaHatasi("ortak hafızada marka.json yok")
    yol = os.path.join(marka_klasoru(kod), "marka.json")
    m = json.loads(_oku(yol, "{}"))
    if isinstance(deger, str):
        try:
            deger = json.loads(deger)
        except (json.JSONDecodeError, ValueError):
            pass
    def gizli_deger(v):
        if isinstance(v, dict):
            return any(gizli_alan(ad) or gizli_deger(x) for ad, x in v.items())
        if isinstance(v, list):
            return any(map(gizli_deger, v))
        return isinstance(v, str) and maskele(v) != v

    d = m
    parcalar = alan.split(".")
    if any(map(gizli_alan, parcalar)) or gizli_deger(deger):
        raise HafizaHatasi("gizli değerleri marka hafızası yerine Ayarlar › Bağlantılar üzerinden kaydet")
    for p in parcalar[:-1]:
        if not isinstance(d.get(p), dict):
            d[p] = {}
        d = d[p]
    d[parcalar[-1]] = deger
    m.setdefault("_kaynaklar", {})[alan] = f"{kaynak} ({_bugun()})"
    _yaz(yol, json.dumps(m, ensure_ascii=False, indent=2) + "\n", _gecmis_k(kod))
    _gunluk(kod, f"marka.json {alan} güncellendi", kim)
    return yol


def kaynak_isaretle(kod, alan, kaynak, kim="?"):
    """Değeri değiştirmeden bir alanın kaynağını/durumunu yaz (ör. 'onay bekliyor', 'kullanıcı doğruladı')."""
    if kod == "ortak":
        raise HafizaHatasi("ortak hafızada marka.json yok")
    yol = os.path.join(marka_klasoru(kod), "marka.json")
    m = json.loads(_oku(yol, "{}"))
    m.setdefault("_kaynaklar", {})[alan] = f"{kaynak} ({_bugun()})"
    _yaz(yol, json.dumps(m, ensure_ascii=False, indent=2) + "\n", _gecmis_k(kod))
    _gunluk(kod, f"marka.json {alan} kaynağı: {kaynak[:80]}", kim)
    return yol


def analiz_kaydet(kod, baslik, icerik, tur="genel", kim="?"):
    """hafiza/analizler/<tarih>_<tur>_<baslik>.md (Instagram, Search Console, trend, mevzuat, ilham analizi…)."""
    tur = "search_console" if tur == "search-console" else tur
    slug = _kod_temizle(baslik.replace(" ", "-"))[:50] or "analiz"
    k = os.path.join(_hafiza_k(kod), "analizler")
    os.makedirs(k, exist_ok=True)
    yol = os.path.join(k, f"{_bugun()}_{_kod_temizle(tur)}_{slug}.md")
    govde = f"# {baslik}\n\n_tür: {tur} · {_simdi()} · {kim}_\n\n{icerik.strip()}\n"
    _yaz(yol, govde, _gecmis_k(kod))
    _gunluk(kod, f"analiz kaydedildi: {os.path.basename(yol)}", kim)
    return yol


def _gunluk(kod, olay, kim):
    """Kim neyi ne zaman değiştirdi (hafiza/degisiklikler.log) — panel ve kullanıcı için iz."""
    try:
        k = ORTAK if kod == "ortak" else _hafiza_k(kod)
        os.makedirs(k, exist_ok=True)
        with open(os.path.join(k, "degisiklikler.log"), "a", encoding="utf-8") as f:
            f.write(f"{_simdi()}\t{maskele(kim)}\t{maskele(olay)}\n")
    except Exception:
        pass


def gecmis(kod, dosya):
    """Bir dosyanın saklanan eski sürümleri (en yeni önce)."""
    ad = os.path.splitext(os.path.basename(dosya if "." in dosya else dosya + ".md"))[0]
    k = os.path.join(_gecmis_k(kod), ad)
    if not os.path.isdir(k):
        return []
    return sorted((os.path.join(k, f) for f in os.listdir(k)), reverse=True)


# ------------------------------------------------------------------ ilham
def ilham(kod, tur=None):
    """ilham/<tur>/ dosyaları; yanında <dosya>.analiz.md varsa analiz edilmiş sayılır."""
    marka = marka_klasoru(kod)
    k = marka_yolu(marka, "ilham")
    if tur and tur not in ILHAM_TURLERI:
        raise HafizaHatasi("ilham türü: " + ", ".join(ILHAM_TURLERI))
    out = []
    for t in ([tur] if tur else ILHAM_TURLERI):
        tk = marka_yolu(marka, os.path.join("ilham", t))
        if not os.path.isdir(tk):
            continue
        for kok, dizinler, dosyalar in os.walk(tk):
            def guvenli(yol):
                try:
                    return kapsamli_yol(k, yol).exists()
                except (OSError, ValueError):
                    return False
            dizinler[:] = [d for d in dizinler if not getattr(os.path, "isjunction", lambda _: False)(os.path.join(kok, d)) and guvenli(os.path.join(kok, d))]
            for f in sorted(dosyalar):
                if f.endswith(".analiz.md") or f.startswith(".") or f.upper() == "OKU.MD":
                    continue
                if os.path.splitext(f)[1].lower() not in _MEDYA:
                    continue
                y = os.path.join(kok, f)
                if not guvenli(y):
                    continue
                out.append({"tur": t, "dosya": os.path.relpath(y, marka).replace("\\", "/"),
                            "boyut_kb": round(os.path.getsize(y) / 1024), "analiz": os.path.exists(y + ".analiz.md")})
    return out


def marka_yolu(kok, yol):
    try:
        return os.fspath(kapsamli_yol(kok, yol))
    except (ValueError, OSError) as e:
        raise HafizaHatasi("dosya, izin verilen marka klasörü dışında") from e


def ilham_analizi_kaydet(kod, dosya, icerik, kim="?"):
    marka = marka_klasoru(kod)
    ilham_k = marka_yolu(marka, "ilham")
    kaynak = os.path.join(marka, dosya)
    y = marka_yolu(ilham_k, kaynak)
    if not os.path.isfile(y):
        raise HafizaHatasi(f"ilham dosyası yok: {dosya}")
    hedef = marka_yolu(ilham_k, kaynak + ".analiz.md")
    _yaz(hedef, f"# Analiz: {os.path.basename(dosya)}\n\n_{_simdi()} · {kim}_\n\n{icerik.strip()}\n", _gecmis_k(kod))
    _gunluk(kod, f"ilham analizi: {dosya}", kim)
    return hedef


# ------------------------------------------------------------------ arama
def ara(sorgu, kod=None):
    """Hafıza dosyalarında (md + marka.json) büyük/küçük harf duyarsız arama → [(dosya, satır no, satır)]."""
    s = sorgu.lower()
    kapsam = [("ortak", ORTAK)] if kod in (None, "ortak") else []
    if kod != "ortak":
        for m in markalar():
            if kod is None or m["kod"] == _kod_temizle(kod):
                kapsam.append((m["kod"], m["klasor"]))
    out = []
    for etiket, k in kapsam:
        yollar = [os.path.join(k, "marka.json")] if etiket != "ortak" else []
        hk = k if etiket == "ortak" else os.path.join(k, "hafiza")
        for kok, dirs, dosyalar in os.walk(hk):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            yollar += [os.path.join(kok, f) for f in dosyalar if f.endswith(".md")]
        il = os.path.join(k, "ilham")
        for kok, _, dosyalar in os.walk(il):
            yollar += [os.path.join(kok, f) for f in dosyalar if f.endswith(".analiz.md")]
        for y in yollar:
            for i, satir in enumerate(_oku(y).splitlines(), 1):
                if s in satir.lower():
                    out.append((os.path.relpath(y, KOK).replace("\\", "/"), i, satir.strip()[:240]))
    return out


# ------------------------------------------------------------------ özet (ajanların ilk okuduğu şey)
def _font_ozeti(m):
    y = m.get("yazi") or {}
    roller = {r: (v.get("aile") or [None])[0] for r, v in y.items() if isinstance(v, dict) and v.get("aile")}
    if not roller:
        return "marka.json'da font yok (stilin fontları kullanılır)"
    gruplar = {}
    for r, f in roller.items():
        gruplar.setdefault(f, []).append("tümü" if r == "*" else r)
    return "; ".join(f"**{f}** ({', '.join(r)})" for f, r in gruplar.items())


BEKLEME_IZI = re.compile(r"onay[ıi]? bekl|doğrulanmadı|doğrulanacak|doğrulat|tahmin", re.I)


def _bekliyor(kaynak):
    """Kaynak notu 'kullanıcıya sorulmalı' diyor mu? ('kullanıcı onayladı' sayılmaz.)"""
    return bool(BEKLEME_IZI.search(str(kaynak)))


def _bolum(metin, baslik):
    m = re.search(rf"^## {re.escape(baslik)}[ \t]*\n(.*?)(?=^## |\Z)", metin, re.M | re.S)
    return m.group(1).strip() if m else ""


def ozet(kod, ogrenilen_sayisi=12):
    """Bir marka için iş yapmadan önce okunacak tek sayfa: kesin bilgiler + kaynakları, kurallar, stil, ton, son öğrenilenler,
    ilham ve analizler, onay bekleyenler. Ortak kurallar da dahil."""
    k = marka_klasoru(kod)
    m = marka_json(kod)
    hk = os.path.join(k, "hafiza")
    kay = m.get("_kaynaklar", {})
    s = [f"# {m.get('ad', kod)} — marka özeti", f"_kod: {os.path.basename(k)} · klasör: {k} · {_simdi()}_", ""]
    s.append("## Kesin bilgiler (marka.json)")
    s.append(f"- Fontlar: {_font_ozeti(m)}" + (f"  — kaynak: {kay['yazi']}" if kay.get("yazi") else ""))
    if m.get("renkler"):
        s.append("- Renkler: " + ", ".join(f"{a} {v}" for a, v in m["renkler"].items())
                 + (f"  — kaynak: {kay['renkler']}" if kay.get("renkler") else ""))
    lg = m.get("logolar") or ({"ana": m["logo"]} if m.get("logo") else {})
    if lg:
        s.append("- Logolar: " + ", ".join(f"{a}: {v}" for a, v in lg.items()))
    for a in ("slogan", "sehir", "sektor", "adres", "telefon", "whatsapp", "instagram", "web", "saatler"):
        if m.get(a):
            s.append(f"- {a}: {m[a]}" + (f"  — kaynak: {kay[a]}" if kay.get(a) else ""))
    v = m.get("varsayilan") or {}
    if v:
        s.append(f"- Varsayılan: stil `{v.get('stil', '-')}`, konsept `{v.get('konsept', '-')}`"
                 + (f", müzik tarifi: {v['muzik_tarifi']}" if v.get("muzik_tarifi") else ""))
    bekleyen = [f"{a}: {d}" for a, d in kay.items() if _bekliyor(d)]
    if bekleyen:
        s.append("")
        s.append("## ⚠ Onay bekleyenler (kullanıcıya sor, tahmin etme)")
        s += [f"- {b}" for b in bekleyen]
    for baslik, dosya in (("Kurallar", "kurallar.md"), ("Stil", "stil.md"), ("Ton", "ton.md"), ("Kimlik", "kimlik.md")):
        metin = _oku(os.path.join(hk, dosya)).strip()
        if metin:
            metin = re.sub(r"^# [^\n]*\n", "", metin).strip()
            s += ["", f"## {baslik} ({dosya})", metin]
    og = _oku(os.path.join(hk, "ogrenilenler.md"))
    satirlar = [x for x in og.splitlines() if x.startswith("- ")]
    if satirlar:
        s += ["", f"## Son öğrenilenler (ogrenilenler.md, {len(satirlar)} kayıttan son {min(ogrenilen_sayisi, len(satirlar))})"]
        s += satirlar[-ogrenilen_sayisi:]
    il = ilham(kod)
    if il:
        s += ["", "## İlham klasörü"]
        for t in ILHAM_TURLERI:
            x = [i for i in il if i["tur"] == t]
            if x:
                s.append(f"- {t}: {len(x)} dosya, {sum(1 for i in x if i['analiz'])} analiz edildi"
                         + (" → analiz edilmeyenleri incele, ilham_analizi_kaydet ile yaz" if any(not i["analiz"] for i in x) else ""))
    ak = os.path.join(hk, "analizler")
    if os.path.isdir(ak):
        an = sorted(f for f in os.listdir(ak) if f.endswith(".md"))
        if an:
            s += ["", "## Analizler (hafiza/analizler/)"] + [f"- {a}" for a in an[-15:]]
    ortak = _oku(os.path.join(ORTAK, "kurallar.md")).strip()
    if ortak:
        s += ["", "## Ortak kurallar (bütün markalar)", re.sub(r"^# [^\n]*\n", "", ortak).strip()]
    return "\n".join(s) + "\n"


# ------------------------------------------------------------------ yeni marka
SABLONLAR = {
    "kimlik.md": "# Kimlik\n\n## Kim\n\n## Hizmetler / ürünler\n\n## Hedef kitle\n\n## Konum ve iletişim\nmarka.json'da.\n",
    "stil.md": "# Stil\n\n## Genel\n\n## Tasarım\n\n## Video\n\n## Animasyon\n",
    "ton.md": "# Ton\n\n## Anlatım\n\n## Örnek cümleler\n\n## Kaçınılacaklar\n",
    "kurallar.md": "# Kurallar\n\n## Kullanıcı kararları\n\n## Mevzuat ve sektör\n",
    "ogrenilenler.md": "# Öğrenilenler\n\n_Tarihli günlük: ne öğrenildi, nereden (kaynak), kim yazdı. En yeni en altta._\n\n## Genel\n",
}


def iskelet(kod):
    """Var olan marka klasörüne hafiza/, fontlar/, ilham/ iskeletini kur (dolu dosyaya dokunmaz)."""
    k = marka_klasoru(kod)
    hk = os.path.join(k, "hafiza")
    os.makedirs(os.path.join(hk, "analizler"), exist_ok=True)
    for f, ic in SABLONLAR.items():
        y = os.path.join(hk, f)
        if not os.path.exists(y):
            with open(y, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(ic)
    os.makedirs(os.path.join(k, "fontlar"), exist_ok=True)
    for t in ILHAM_TURLERI:
        os.makedirs(os.path.join(k, "ilham", t), exist_ok=True)
    oku_ = os.path.join(k, "ilham", "OKU.md")
    if not os.path.exists(oku_):
        with open(oku_, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("# İlham klasörü\n\nÖrnek tasarımları `tasarim/`, videoları `video/`, animasyonları `animasyon/` içine bırak.\n"
                     "Ajan her dosyayı inceler, yanına `<dosya>.analiz.md` yazar ve ortak bulguları `hafiza/stil.md`'ye işler.\n")
    return k


SILINENLER = os.path.join(KOK, ".silinenler")


def marka_sil(kod):
    """Markayı kalıcı silmez: klasörünü .silinenler/<kod>-<zaman> altına taşır (geri_al ile döner)."""
    k = marka_klasoru(kod)
    if os.path.dirname(os.path.abspath(k)) != os.path.abspath(KOK) or not os.path.isfile(os.path.join(k, "marka.json")):
        raise HafizaHatasi(f"marka klasörü değil: {k}")
    os.makedirs(SILINENLER, exist_ok=True)
    hedef = os.path.join(SILINENLER, os.path.basename(k) + "-" + time.strftime("%Y%m%d-%H%M%S"))
    shutil.move(k, hedef)
    return hedef


def silinenler():
    """Silinen (taşınan) markalar: [{klasor, kod, ad, zaman}]."""
    out = []
    if os.path.isdir(SILINENLER):
        for ad in sorted(os.listdir(SILINENLER), reverse=True):
            y = os.path.join(SILINENLER, ad, "marka.json")
            if os.path.isfile(y):
                try:
                    m = json.loads(_oku(y, "{}"))
                except ValueError:
                    m = {}
                out.append({"klasor": ad, "kod": ad[:-16], "ad": m.get("ad", ad), "zaman": ad[-15:]})
    return out


def marka_geri_al(klasor):
    kaynak = os.path.join(SILINENLER, os.path.basename(klasor))
    if not os.path.isfile(os.path.join(kaynak, "marka.json")):
        raise HafizaHatasi(f"silinenlerde yok: {klasor}")
    kod = os.path.basename(kaynak)[:-16]
    hedef = os.path.join(KOK, kod)
    if os.path.exists(hedef):
        raise HafizaHatasi(f"aynı adla marka var: {kod}")
    shutil.move(kaynak, hedef)
    return hedef


def marka_olustur(kod, ad):
    kod = _kod_temizle(kod)
    if not kod:
        raise HafizaHatasi("geçersiz marka kodu")
    k = os.path.join(KOK, kod)
    if os.path.normcase(marka_yolu(KOK, kod)) != os.path.normcase(k):
        raise HafizaHatasi("marka kodu bir dizin bağlantısına karşılık geliyor")
    if os.path.exists(os.path.join(k, "marka.json")):
        raise HafizaHatasi(f"marka zaten var: {kod}")
    os.makedirs(k, exist_ok=True)
    with open(os.path.join(k, "marka.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"ad": ad, "renkler": {}, "yazi": {}, "anlatim": {}, "_kaynaklar": {}}, f, ensure_ascii=False, indent=2)
    iskelet(kod)
    _gunluk(kod, "marka oluşturuldu", "?")
    return k
