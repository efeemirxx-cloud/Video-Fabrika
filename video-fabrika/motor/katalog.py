# -*- coding: utf-8 -*-
"""Çekim kataloğu: her ham dosya için "ne gösteriyor?" hafızası (invideo'nun "her klibi izleyip kaydetmesi" karşılığı).

İki katman:
  1) OTOMATİK sahne gruplama (bu modül): her dosyadan 5 kare → küçük görüntü + renk histogramı.
       benzerlik(A,B) = 0,5·max_{a∈A,b∈B} NCC(gri_a, gri_b) + 0,5·Σ min(hist_A, hist_B)
     benzerlik ≥ esik olan dosyalar birleşim-bul (union-find) ile aynı sahneye düşer ("oto_3").
     Aynı mekânı farklı dosyalardan çeken çekimler (üst kat salonu 3 ayrı videoda) böylece TEK sahne sayılır.
  2) CLAUDE etiketi: `vf.py katalog <klasör>` bir kontak sayfası (vf_katalog.jpg) ve vf_katalog.json üretir; Claude sayfaya
     bakıp her dosyaya anlamlı sahne adı, açıklama, kalite (0–5; 0 = kullanma), hariç aralık, hareket yönü yazar.
     Elle yazılan alanlar sonraki çalıştırmalarda korunur.

Kesme optimizasyonu (cekim.hizala) sahneleri kullanır: aynı sahne art arda gelmez (w_t cezası, sahne başına), atlanan
sahne cezalandırılır (w_a), kalite puanı Q'ya eklenir, "hikaye" listesi verilirse havuz o sahne sırasına dizilir.
"""
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from .medya import _font, probe, tara, tur_bul
from .temel import ffmpeg, oku_json, yaz_json

DOSYA = "vf_katalog.json"
SAYFA = "vf_katalog.jpg"
ESIK = 0.68  # 0905 çekimlerinde: aynı mekân 0,66–0,78; farklı mekân ≤ 0,64
TW, TH = 24, 42


def _kareler(b, n=5, en=TW, boy=TH):
    sure = max(0.1, b.get("sure") or 1)
    out = []
    for i in range(n):
        t = sure * (i + 0.5) / n
        p = subprocess.run([ffmpeg(), "-v", "error", "-ss", f"{t:.2f}", "-i", b["dosya"], "-frames:v", "1",
                            "-vf", f"scale={en}:{boy}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           capture_output=True)
        if len(p.stdout) >= en * boy * 3:
            out.append(np.frombuffer(p.stdout[:en * boy * 3], np.uint8).reshape(boy, en, 3))
    return out


def _ozellik(kareler):
    gri = []
    for k in kareler:
        g = k.astype(np.float32).mean(axis=2)
        g = (g - g.mean()) / (g.std() + 1e-6)
        gri.append(g.ravel() / np.sqrt(g.size))
    hepsi = np.concatenate([k.reshape(-1, 3) for k in kareler]).astype(np.int32) // 32  # 8×8×8 renk kutusu
    h = np.bincount(hepsi[:, 0] * 64 + hepsi[:, 1] * 8 + hepsi[:, 2], minlength=512).astype(np.float32)
    return np.array(gri), h / max(1.0, h.sum())


def benzerlik(fa, fb):
    ga, ha = fa
    gb, hb = fb
    ncc = float((ga @ gb.T).max()) if len(ga) and len(gb) else 0.0
    return 0.5 * ncc + 0.5 * float(np.minimum(ha, hb).sum())


def otomatik_sahneler(yollar, esik=ESIK):
    """→ ({yol: "oto_n"}, benzerlik matrisi, özellikler)"""
    oz = {}
    for y in yollar:
        b = probe(y)
        oz[y] = _ozellik(_kareler(b))
    ys = list(yollar)
    n = len(ys)
    S = np.eye(n)
    ebeveyn = list(range(n))

    def bul(i):
        while ebeveyn[i] != i:
            ebeveyn[i] = ebeveyn[ebeveyn[i]]
            i = ebeveyn[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            S[i, j] = S[j, i] = benzerlik(oz[ys[i]], oz[ys[j]])
            if S[i, j] >= esik:
                ebeveyn[bul(j)] = bul(i)
    kok_no, etiket = {}, {}
    for i, y in enumerate(ys):
        r = bul(i)
        kok_no.setdefault(r, len(kok_no) + 1)
        etiket[y] = f"oto_{kok_no[r]}"
    return etiket, S, oz


def yol_of(klasor):
    return os.path.join(klasor, DOSYA)


def yukle(klasor):
    y = yol_of(klasor)
    return oku_json(y) if os.path.exists(y) else None


def dosya_bilgisi(yol):
    """Bir video dosyasının katalog kaydı (yoksa {})."""
    k = yukle(os.path.dirname(os.path.abspath(yol)))
    if not k:
        return {}, None
    return k.get("dosyalar", {}).get(os.path.basename(yol), {}), k


def olustur(klasor, esik=ESIK):
    """Otomatik sahneleri hesapla, mevcut katalogdaki elle alanları koru, kontak sayfası üret → (json yolu, sayfa yolu)"""
    klasor = os.path.abspath(klasor)
    videolar = [f for f in tara(klasor) if tur_bul(f) == "video" and os.path.dirname(f) == klasor]
    etiket, S, _ = otomatik_sahneler(videolar, esik)
    eski = yukle(klasor) or {}
    dos = eski.get("dosyalar", {})
    yeni = {}
    for v in videolar:
        ad = os.path.basename(v)
        b = probe(v)
        k = dict(dos.get(ad, {}))
        k["oto_sahne"] = etiket[v]
        k.setdefault("sahne", etiket[v])
        k.setdefault("aciklama", "")
        k.setdefault("kalite", 3)
        k.setdefault("haric", [])
        k.setdefault("yon", "")
        k["sure"] = round(b.get("sure") or 0, 2)
        yeni[ad] = k
    kat = {"surum": 1,
           "not": "Claude/kullanıcı doldurur: sahne (anlamlı ad, aynı mekân = aynı ad), aciklama, kalite 0-5 (0 = kullanma), "
                  "haric [[bas,son]] sn, yon (ileri/geri/sola/saga/sabit). 'hikaye': sahnelerin videoda görünme sırası.",
           "hikaye": eski.get("hikaye", []), "dosyalar": yeni}
    yaz_json(yol_of(klasor), kat)
    sayfa = kontak(klasor, videolar, yeni)
    return yol_of(klasor), sayfa


def kontak(klasor, videolar, kayit, kare=6, en=150):
    boy = int(en * 16 / 9)
    satir_h = boy + 26
    im = Image.new("RGB", (kare * en + 260, satir_h * len(videolar) + 40), "#141414")
    d = ImageDraw.Draw(im)
    d.text((8, 10), f"çekim kataloğu · {os.path.basename(klasor)} · {len(videolar)} video · her satır bir dosya (soldan sağa zaman)",
           fill="#ffd400", font=_font(18))
    for r, v in enumerate(videolar):
        b = probe(v)
        y0 = 40 + r * satir_h
        ks = _kareler(b, kare, en, boy)
        for i, k in enumerate(ks):
            im.paste(Image.fromarray(k), (i * en, y0))
            t = (b.get("sure") or 0) * (i + 0.5) / kare
            d.text((i * en + 4, y0 + boy + 4), f"{t:.1f}s", fill="#aaa", font=_font(13))
        k = kayit[os.path.basename(v)]
        x = kare * en + 10
        d.text((x, y0 + 6), os.path.basename(v), fill="#fff", font=_font(17))
        d.text((x, y0 + 30), f"{b.get('sure', 0):.1f} sn", fill="#aaa", font=_font(15))
        d.text((x, y0 + 52), f"oto: {k['oto_sahne']}", fill="#7fd1ff", font=_font(15))
        if k.get("sahne") and k["sahne"] != k["oto_sahne"]:
            d.text((x, y0 + 74), f"sahne: {k['sahne']}", fill="#3ddc84", font=_font(15))
        if k.get("kalite") is not None:
            d.text((x, y0 + 96), f"kalite: {k['kalite']}", fill="#ffb020", font=_font(15))
    yol = os.path.join(klasor, SAYFA)
    im.save(yol, quality=84)
    return yol


def capcut_ice_al(klasor, taslak, pay=0.25):
    """Kullanıcının CapCut kurgusundan öğren: hangi dosyanın hangi aralığını kullanmış?
      - onayli: kullanılan kaynak aralıkları (kullanıcının seçtiği anlar)
      - haric: son kullanılan andan sonrası (kullanıcı orayı bilerek kesmiş: yürüyen adam, sokağa kayan kuyruk...)
      - kullanılmamış dosyada kalite 1 düşer (silinmez: seri üretimde çeşitlilik için kalır)
    → değişen dosya sayısı"""
    import json as _json
    if os.path.isdir(taslak):
        taslak = os.path.join(taslak, "draft_content.json")
    d = _json.load(open(taslak, encoding="utf-8"))
    vid = {v["id"]: v for v in d["materials"]["videos"]}
    kullanim = {}
    for t in d["tracks"]:
        if t["type"] != "video":
            continue
        for s in t["segments"]:
            v = vid.get(s["material_id"], {})
            yol = v.get("path") or ""
            if not yol or os.path.normcase(os.path.dirname(os.path.abspath(yol))) != os.path.normcase(os.path.abspath(klasor)):
                continue
            sr = s["source_timerange"]
            kullanim.setdefault(os.path.basename(yol), []).append([round(sr["start"] / 1e6, 2), round((sr["start"] + sr["duration"]) / 1e6, 2)])
    kat = yukle(klasor)
    if not kat:
        olustur(klasor)
        kat = yukle(klasor)
    n = 0
    for ad, k in kat["dosyalar"].items():
        if ad in kullanim:
            ar = sorted(kullanim[ad])
            k["onayli"] = ar
            son = max(b for _, b in ar) + pay
            if son < (k.get("sure") or 0) - 0.3:
                k["haric"] = [h for h in k.get("haric", []) if h[0] < son] + [[round(son, 2), round(k["sure"] + 1, 2)]]
        elif "onayli" not in k and not k.get("_capcut_dusuk"):
            k["kalite"] = max(1, int(k.get("kalite", 3)) - 1)
            k["_capcut_dusuk"] = True
        n += 1
    kat["capcut_kaynak"] = taslak
    yaz_json(yol_of(klasor), kat)
    return len(kullanim)


# ------------------------------------------------------------------ anlar: dosyanın içinde saniye saniye ne oluyor?
# Kalite/sahne dosya düzeyindedir; profesyonel kurgu ise ANI seçer (kepçenin pilava girdiği an, buharın yükseldiği an).
# `vf.py anlar <klasör>` her dosya için zaman damgalı yoğun bir sayfa üretir (0,5 sn'de bir kare + hareket/ilgi eğrisi);
# Claude sayfaya bakar ve katalogdaki dosyaya "anlar" yazar:
#   "anlar": [{"bas":0.0,"son":1.6,"ne":"kepçe pilavı tabağa döküyor","tur":"aksiyon","plan":"yakin","guc":5}, ...]
#   tur : aksiyon (bir şey oluyor: dökme, kesme, servis, buhar) · detay (durgun ürün güzelliği) · genis (mekânı kuran plan)
#         · insan (emek/tepki: aşçı, yiyen müşteri) · dolgu (hiçbir şey olmuyor: yürüyen adam, boş masa, kapı, savrulma)
#   plan: genis · orta · yakin · detay (çekim ölçeği → kurguda ölçek değişimi)
#   guc : 0–5 (bu an videoda ne kadar güçlü; 5 = kanca adayı)
# Kurgu: dolgu otomatik hariç; parçalar an sınırlarından bölünür; güç puanı, aksiyon önceliği, kanca ve ölçek dili kullanılır.
TURLER = ("aksiyon", "detay", "genis", "insan", "dolgu")
PLANLAR = ("genis", "orta", "yakin", "detay")


def anlar_klasoru(klasor):
    return os.path.join(os.path.abspath(klasor), ".vf_onbellek", "anlar")


def anlar_sayfasi(yol, adim=0.5, sutun=8, en=150, kare_maks=40):
    """Bir video için zaman damgalı yoğun kare sayfası + eğri → jpg yolu"""
    from . import cekim as C
    b = probe(yol)
    sure = max(0.1, b.get("sure") or 1)
    adim = max(adim, sure / kare_maks)
    boy = int(en * b["boy"] / max(1, b["en"]))
    p = subprocess.run([ffmpeg(), "-v", "error", "-i", b["dosya"], "-an", "-vf",
                        f"fps=1/{adim:.4f}:start_time=0,scale={en}:{boy}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    n = len(p.stdout) // (en * boy * 3)
    kareler = [np.frombuffer(p.stdout[i * en * boy * 3:(i + 1) * en * boy * 3], np.uint8).reshape(boy, en, 3) for i in range(n)]
    satir = (n + sutun - 1) // sutun
    hucre_h = boy + 22
    egri_h = 120
    im = Image.new("RGB", (sutun * en, 44 + satir * hucre_h + egri_h + 20), "#141414")
    d = ImageDraw.Draw(im)
    d.text((8, 10), f"{os.path.basename(yol)} · {sure:.1f} sn · {adim:.2f} sn'de bir kare (soldan sağa, satır satır)",
           fill="#ffd400", font=_font(17))
    for i, k in enumerate(kareler):
        x, y = (i % sutun) * en, 44 + (i // sutun) * hucre_h
        im.paste(Image.fromarray(k), (x, y))
        d.rectangle([x + 2, y + 2, x + 50, y + 20], fill="#000000")
        d.text((x + 5, y + 3), f"{i * adim:.1f}", fill="#fff", font=_font(15))
    # eğriler: hareket (mavi), ilgi = merkez renkliliği (turuncu), keskinlik (yeşil)
    try:
        e = C.cekimler(yol)["egri"]
        y0 = 44 + satir * hucre_h + 10
        W = sutun * en
        d.rectangle([0, y0, W, y0 + egri_h], outline="#333")
        for ad, renk in (("hareket", "#4aa3ff"), ("ilgi", "#ff9a3c"), ("keskinlik", "#3ddc84")):
            v = np.asarray(e.get(ad) or [], np.float32)
            if len(v) < 2:
                continue
            v = v / (np.percentile(v, 95) + 1e-6)
            pts = [(W * j / (len(v) - 1), y0 + egri_h - min(1.0, float(x)) * (egri_h - 8) - 4) for j, x in enumerate(v)]
            d.line(pts, fill=renk, width=2)
        for s in range(int(sure) + 1):
            xx = W * s / sure
            d.line([(xx, y0 + egri_h - 6), (xx, y0 + egri_h)], fill="#888")
            d.text((xx + 2, y0 + egri_h + 2), f"{s}", fill="#888", font=_font(12))
        d.text((6, y0 + 4), "hareket", fill="#4aa3ff", font=_font(13))
        d.text((70, y0 + 4), "ilgi", fill="#ff9a3c", font=_font(13))
        d.text((110, y0 + 4), "keskinlik", fill="#3ddc84", font=_font(13))
    except Exception:
        pass
    os.makedirs(anlar_klasoru(os.path.dirname(os.path.abspath(yol))), exist_ok=True)
    cikti = os.path.join(anlar_klasoru(os.path.dirname(os.path.abspath(yol))), os.path.splitext(os.path.basename(yol))[0] + ".jpg")
    im.save(cikti, quality=85)
    return cikti


def anlar_dogrula(an_listesi, sure):
    """Claude'un yazdığı anları temizle: sınırla, sırala, bilinmeyen tür/planı at → liste"""
    out = []
    for a in an_listesi or []:
        try:
            b_, s_ = max(0.0, float(a["bas"])), min(float(sure or 1e9), float(a["son"]))
        except (KeyError, TypeError, ValueError):
            continue
        if s_ - b_ < 0.1:
            continue
        x = {"bas": round(b_, 2), "son": round(s_, 2), "ne": a.get("ne", ""),
             "tur": a.get("tur") if a.get("tur") in TURLER else "detay",
             "plan": a.get("plan") if a.get("plan") in PLANLAR else "orta",
             "guc": max(0, min(5, int(a.get("guc", 3))))}
        if a.get("urun"):
            x["urun"] = a["urun"]
        out.append(x)
    return sorted(out, key=lambda a: a["bas"])


# ------------------------------------------------------------------ odak: her video neyi anlatıyor?
# Aynı çekimlerden seri üretirken videolar aynı sırayla aynı mekânları gezerse seri tek video gibi görünür. Her videoya bir
# ODAK verilir (büfe ve emek / dolu sofra / çorbalar / mekân…): odak konusundaki anlar öne çıkar, kanca odaktan seçilir,
# kurulum (dış cephe) ve final kalır, öteki konulardan yalnız birkaç tat planı girer.
# Katalogda:
#   dosyalar.<ad>.konu : "bufe" | "sofra" | "corba" | "mekan" … (yoksa sahne adının ilk parçası: corba_yakin → corba)
#   "kurulum": ["dis"]  · her videoda kalan, mekânı kuran konular
#   "odaklar": {"bufe": {"ad": "Büfe ve emek", "konular": ["bufe","tatli"], "baslik_onerisi": "TENCERE|BAŞINDA|USTALIK"}, …}
#   anlar[].urun : ekranda ürün etiketi olarak yazılabilecek ad ("Kuru Fasulye") — isteğe bağlı
ODAK_RAPOR = "vf_odak_raporu.md"


def konu_of(kb):
    return kb.get("konu") or ((kb.get("sahne") or kb.get("oto_sahne") or "").split("_")[0] or None)


def odak_coz(kat, odak):
    """plan'daki odak (ad ya da sözlük) → {"ad","konular":set,"kurulum":set,"diger_sahne":int,...} ya da None"""
    if not odak:
        return None
    kat = kat or {}
    if isinstance(odak, dict):
        d = dict(odak)
    else:
        d = dict((kat.get("odaklar") or {}).get(odak) or {"konular": [odak]})
        d.setdefault("ad", odak)
    d["konular"] = set(d.get("konular") or [d.get("ad")])
    d["kurulum"] = set(d.get("kurulum", kat.get("kurulum", [])))
    d.setdefault("diger_sahne", 2)
    return d


def odak_raporu(klasor):
    """Konu başına malzeme: dosya, sahne, güçlü an saniyesi (güç ≥ 3, dolgu hariç), aksiyon saniyesi, plan ölçekleri.
    → {"konular": {konu: {...}}, "eksik": [dosya], "odaklar": [ad...]}"""
    kat = yukle(klasor) or {}
    dos = kat.get("dosyalar", {})
    kon = {}
    eksik = []
    for ad, kb in dos.items():
        if kb.get("kalite") == 0:
            continue
        k = konu_of(kb) or "?"
        r = kon.setdefault(k, {"dosyalar": [], "sahneler": set(), "guclu_sn": 0.0, "aksiyon_sn": 0.0, "insan_sn": 0.0,
                               "planlar": {}, "tur": {}, "en_guclu": 0, "final": False})
        r["dosyalar"].append(ad)
        r["sahneler"].add(kb.get("sahne") or ad)
        r["final"] |= kb.get("rol") == "final"
        if not kb.get("anlar"):
            eksik.append(ad)
            r["guclu_sn"] += max(0.0, (kb.get("sure") or 0) * (kb.get("kalite", 3) - 2) / 3)
            continue
        for a in kb["anlar"]:
            sn = a["son"] - a["bas"]
            if a["tur"] == "dolgu":
                continue
            r["tur"][a["tur"]] = r["tur"].get(a["tur"], 0) + sn
            r["planlar"][a["plan"]] = r["planlar"].get(a["plan"], 0) + sn
            r["en_guclu"] = max(r["en_guclu"], a["guc"])
            if a["guc"] >= 3:
                r["guclu_sn"] += sn
                if a["tur"] == "aksiyon":
                    r["aksiyon_sn"] += sn
                if a["tur"] == "insan":
                    r["insan_sn"] += sn
    return {"konular": kon, "eksik": eksik, "odaklar": odak_listesi(kat, kon)}


def odak_listesi(kat, kon=None):
    """Serinin odak sırası: katalogdaki 'odaklar' (yazılış sırası) ya da malzemesi en çok olan konular
    (kurulum ve yalnız final konusu hariç)."""
    if kat.get("odaklar"):
        return list(kat["odaklar"])
    kon = kon or odak_raporu_ham(kat)
    kur = set(kat.get("kurulum", []))
    adaylar = [(k, r["guclu_sn"]) for k, r in kon.items() if k not in kur and k != "?" and not (r["final"] and len(kon) > 2)]
    return [k for k, sn in sorted(adaylar, key=lambda x: -x[1]) if sn >= 4.0]


def odak_raporu_ham(kat):
    kon = {}
    for ad, kb in kat.get("dosyalar", {}).items():
        k = konu_of(kb) or "?"
        r = kon.setdefault(k, {"guclu_sn": 0.0, "final": False})
        r["final"] |= kb.get("rol") == "final"
        r["guclu_sn"] += sum(a["son"] - a["bas"] for a in kb.get("anlar", []) if a.get("guc", 3) >= 3 and a.get("tur") != "dolgu") \
            if kb.get("anlar") else (kb.get("sure") or 0) * 0.5
    return kon


# bir 20 sn'lik videoda odak konusunun payı ~8 sn ekran; ham çekim 1,4× oynar → ~11 sn güçlü kaynak gerekir
ODAK_GEREK_SN = 11.0
ONERI = {
    "aksiyon": "aksiyon anı çek: kepçe/maşa ile servis, dökme, kesme, buhar yükselirken (3–5 sn, sabit el, yakın)",
    "genis": "mekânı kuran geniş plan çek: konuyu ilk kez gösteren 4–6 sn yavaş ilerleme",
    "yakin": "yakın/detay plan çek: ürün dokusu, parlaklık, buhar (telefon 10–20 cm, 2x değil 1x)",
    "insan": "insan/emek anı çek: aşçının elleri, müşterinin ilk lokması, servis eden garson (yüz şart değil)",
    "malzeme": "bu konudan daha çok güçlü an çek",
    "mekan_detay": "mekân detayı çek: tabela harfleri, lamba, kapı kolu, masa düzeni, vitrin camı (2–3 sn, yakın, sabit)",
    "mekan_insan": "dolu mekân çek: kapıdan giren müşteri, masada sohbet, servis trafiği (yüz şart değil, 4–6 sn)",
}


def cekim_onerisi(rapor, kurulum=()):
    """Konu başına eksikler → [(konu, öneri)] — bir sonraki çekim günü için çekim listesi. Mekân konuları (kurulum, final)
    ürün konularından farklı ele alınır: onlara aksiyon değil mekân detayı ve dolu mekân önerilir."""
    out = []
    for k, r in sorted(rapor["konular"].items(), key=lambda x: -x[1]["guclu_sn"]):
        if k == "?":
            continue
        p = r["planlar"]
        mekan = k in kurulum or r["final"]
        if mekan:
            if p and p.get("yakin", 0) + p.get("detay", 0) < 2.0:
                out.append((k, ONERI["mekan_detay"]))
            if r["insan_sn"] < 1.0:
                out.append((k, ONERI["mekan_insan"]))
            continue
        if r["guclu_sn"] < ODAK_GEREK_SN:
            out.append((k, f"{ONERI['malzeme']} (şu an {r['guclu_sn']:.0f} sn, odak videosu için ~{ODAK_GEREK_SN:.0f} sn)"))
        if r["aksiyon_sn"] < 2.0:
            out.append((k, ONERI["aksiyon"]))
        if p and p.get("genis", 0) < 1.0:
            out.append((k, ONERI["genis"]))
        if p and p.get("yakin", 0) + p.get("detay", 0) < 2.0:
            out.append((k, ONERI["yakin"]))
    if sum(r["insan_sn"] for r in rapor["konular"].values()) < 2.0:
        out.append(("genel", ONERI["insan"]))
    return out


def odak_raporu_yaz(klasor):
    """Raporu md olarak yaz → yol"""
    r = odak_raporu(klasor)
    sat = [f"# Odak raporu · {os.path.basename(os.path.abspath(klasor))}", "",
           "| konu | dosya | sahne | güçlü an (sn) | aksiyon (sn) | ölçekler | en güçlü | odak olur mu |",
           "|---|---|---|---|---|---|---|---|"]
    for k, x in sorted(r["konular"].items(), key=lambda z: -z[1]["guclu_sn"]):
        olcek = ", ".join(f"{p} {s:.0f}" for p, s in sorted(x["planlar"].items(), key=lambda z: -z[1]))
        hazir = "evet" if x["guclu_sn"] >= ODAK_GEREK_SN else ("kısa video / karma" if x["guclu_sn"] >= 5 else "hayır")
        if x["final"]:
            hazir += " (final konusu)"
        sat.append(f"| {k} | {len(x['dosyalar'])} | {len(x['sahneler'])} | {x['guclu_sn']:.1f} | {x['aksiyon_sn']:.1f} | "
                   f"{olcek} | {x['en_guclu']} | {hazir} |")
    sat += ["", f"**Seri odak sırası:** {', '.join(r['odaklar']) or '—'}", ""]
    if r["eksik"]:
        sat += [f"**An etiketi eksik:** {', '.join(sorted(r['eksik']))} → `vf.py anlar` ile etiketle", ""]
    sat += ["## Sonraki çekim için öneriler", ""]
    sat += [f"- **{k}**: {o}" for k, o in cekim_onerisi(r, set((yukle(klasor) or {}).get("kurulum", [])))] or ["- eksik yok"]
    yol = os.path.join(os.path.abspath(klasor), ODAK_RAPOR)
    with open(yol, "w", encoding="utf-8") as f:
        f.write("\n".join(sat) + "\n")
    return yol, r
