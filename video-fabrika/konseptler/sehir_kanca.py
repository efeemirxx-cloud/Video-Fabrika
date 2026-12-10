# -*- coding: utf-8 -*-
"""KONSEPT: Şehir tanıtımı + mekân  (iç kimlik: sehir_kanca;  "İzmir'de ne yenir?" → şehir montajı → "…Örnek Lokanta'nda!" → mekân)

Hikâye yapısı (yerel keşif / "nerede yenir" reels'i):
  1. AÇILIŞ    (0–~2,5 sn) : şehir görüntüsü üstünde büyük soru  →  izleyiciyi durdurur
  2. ŞEHİR     : stok/şehir görüntüleri vuruşlarda akar, anlatım cümleleri altyazı (+ seslendirme) olarak
  3. DÖNÜŞ     : güçlü vuruşta flaş + vurucu cevap satırları ("En güzel yemekler" / "Örnek Lokanta'nda!")
  4. MEKÂN     : mekânın kendi çekimleri (kesme optimizasyonu ile), ürün etiketleri, isteğe bağlı cümleler
  5. KAPANIŞ   : marka kartı (+ CTA: adres / saat)

Plan alanları:
  "kanca": "İzmir'de ne yenir?"
  "sehir": {"kaynaklar": ["stok/izmir/a.mp4", "stok/izmir/b.jpg", ...] ya da klasör,
            "cumleler": ["İzmir, Uludağ'ın eteğinde…", "…"],  "vurus": 2  (görüntü başına vuruş)}
  "donus": ["En güzel yemekler", "Örnek Lokanta'nda!"]
  "mekan": {"cekim_havuzu": {...ritim konseptindeki gibi...}  ya da "cekimler": [...],
            "cumleler": [...], "etiketler": ["Bulgur Pilavı", ...]}
  "seslendirme": {"saglayici": "elevenlabs|edge", "ses_id"|"ses": "...", "kisma_db": -14}   (yoksa yalnız altyazı)
  "sure": 30   (yalnız mekân bölümünün uzunluğunu ayarlar; şehir bölümü cümlelere göre uzar)
Altyazılarda *yıldızlı* kelime marka vurgu renginde yazılır.
"""
import glob
import os

from motor import cekim as C
from motor import seslendirme as SS
from motor.kompozit import stil_yukle, marka_yukle
from motor.temel import coz_yol

from .ortak import (Izgara, SfxButce, cekim_havuzu, kaynak_turu, klip, muzik_alani, muzik_analizi, temel_kurgu,
                    vurus_gucu)

AD = "Şehir Tanıtımı + Mekân"
FOTO_HAREKET = [{"tip": "itme", "guc": 0.09}, {"tip": "kaydir_sag", "guc": 0.1}, {"tip": "cekme", "guc": 0.08},
                {"tip": "kaydir_sol", "guc": 0.1}]


def _kaynaklari_ac(liste, taban):
    out = []
    for k in liste:
        if isinstance(k, dict):  # {"dosya": "...", "giris": 12.0} → giriş elle seçilmiş
            out.append(k)
            continue
        yol = coz_yol(k, taban)
        if os.path.isdir(yol):
            for f in sorted(glob.glob(os.path.join(yol, "*"))):
                if kaynak_turu(f, taban) in ("video", "foto"):
                    if f.lower().endswith(".webm") and os.path.exists(f[:-5] + ".mp4"):
                        continue
                    out.append(os.path.relpath(f, taban).replace("\\", "/"))
        else:
            out.append(k)
    return out


def _video_pencere(yol, sure, kullanilan):
    """Videodaki en iyi (henüz kullanılmamış) sahne penceresi → (giris, hiz)"""
    a = C.cekimler(yol)
    adaylar = []
    for i, c in enumerate(a["cekimler"]):
        if (yol, i) in kullanilan:
            continue
        q, g, e = C.pencere_kalite(a, c, sure)
        if q is None:  # sahne kısa: yavaşlatarak sığdır (en çok 2 kat)
            kap = c["sure"] - 2 * C.kenar_payi(a)
            if kap >= sure * 0.5:
                q, g, e = 0.3, c["bas"] + C.kenar_payi(a), kap / sure
        if q is not None:
            adaylar.append((q, i, g, e))
    if not adaylar:
        return None
    q, i, g, e = max(adaylar)
    kullanilan.add((yol, i))
    return g, round(e, 4)


def _cumle_seslendir(cumleler, ayar, klasor):
    if not ayar:
        return [None] * len(cumleler)
    return [SS.cumle_uret(c.replace("*", ""), ayar, klasor) for c in cumleler]


def uret(plan, taban, kurgu_klasor):
    stil_ad = plan.get("stil", "afis")
    stil = stil_yukle(stil_ad)
    marka = marka_yukle(plan.get("marka"), taban) if plan.get("marka") else {}
    analiz = muzik_analizi(plan, taban, kurgu_klasor)
    izg = Izgara(analiz, (plan.get("muzik") or {}).get("giris", 0.0))
    T = izg.T
    u = 0.5 * T
    kap = dict(stil.get("kapanis", {}))
    kap.update(plan.get("kapanis", {}))
    kap_sure = kap.get("sure", 2.4)
    ses_ayar = plan.get("seslendirme")
    ses_klasor = os.path.join(kurgu_klasor, "seslendirme")

    def izgaraya(t, yukari=True):
        """t'yi yarım-vuruş ızgarasına oturt."""
        n = (t - izg.t0) / u
        n = int(n + (0.999 if yukari else 0.5))
        return max(0.0, izg.t0 + n * u)

    kurgu = temel_kurgu(plan, stil_ad, taban)
    klipler, katman = [], []
    sfx = SfxButce(stil.get("sfx", {}).get("azami", 6) + 3)
    ses_parca, altyazi_kel, altyazi_par = [], [], []
    uyarilar = []

    # ---------------- 1-2) KANCA + ŞEHİR
    sehir = plan.get("sehir", {})
    kaynaklar = _kaynaklari_ac(sehir.get("kaynaklar", []), taban)
    if not kaynaklar:
        raise ValueError("plan.sehir.kaynaklar boş: 'vf.py stok' ile şehir görüntüsü indir ya da klasör ver")
    kanca = plan.get("kanca", "")
    cumleler = list(sehir.get("cumleler", []))
    sesler = _cumle_seslendir([kanca] + cumleler if kanca else cumleler, ses_ayar, ses_klasor)
    kanca_ses = sesler.pop(0) if kanca else None

    # bölüm sınırları: kanca en az 4 vuruş; her cümle kendi süresi + nefes payı, ızgaraya yuvarlanır
    t = 0.0
    kanca_son = izgaraya(max(4 * T, (kanca_ses["sure"] + 0.35) if kanca_ses else SS.tahmini_sure(kanca) + 0.6))
    bolumler = [("kanca", kanca, kanca_ses, 0.0, kanca_son)]
    t = kanca_son
    for c, s in zip(cumleler, sesler):
        d = (s["sure"] + 0.3) if s else SS.tahmini_sure(c.replace("*", ""))
        son = izgaraya(t + max(d, 4 * T))
        bolumler.append(("cumle", c, s, t, son))
        t = son
    # dönüş güçlü vuruşa: bir sonraki ölçü başı (en çok 2 vuruş beklet)
    donus_t = izg.sonraki_olcu(t)
    if donus_t - t > 2 * T + 1e-3:
        donus_t = t
    bolumler[-1] = bolumler[-1][:4] + (donus_t,)

    # şehir görüntüleri: her biri 'vurus' vuruş (varsayılan 2), bölümlere bakmadan akar
    vg = sehir.get("vurus", 2) * T
    kullanilan, i, t = set(), 0, 0.0
    while t < donus_t - 1e-3:
        son = min(donus_t, izgaraya(t + vg))
        if donus_t - son < u * 1.5:  # kuyrukta minik parça kalmasın
            son = donus_t
        kay = kaynaklar[i % len(kaynaklar)]
        elle = kay if isinstance(kay, dict) else None
        kay = elle["dosya"] if elle else kay
        c = {"kaynak": kay, "rol": "atmosfer"}
        if elle and "giris" in elle:
            c["giris"] = elle["giris"]
            c["hareket"] = {"tip": "itme", "guc": 0.03}
            if elle.get("hiz"):
                c["hiz"] = elle["hiz"]
        elif kaynak_turu(kay, taban) == "video":
            p = _video_pencere(coz_yol(kay, taban), son - t, kullanilan)
            if p is None:
                kullanilan.clear()
                p = _video_pencere(coz_yol(kay, taban), son - t, kullanilan) or (0.0, 1.0)
            c["giris"], h = p
            if abs(h - 1) > 1e-3:
                c["hiz"] = h
            c["hareket"] = {"tip": "itme", "guc": 0.03}
        else:
            c["hareket"] = dict(FOTO_HAREKET[i % len(FOTO_HAREKET)])
        k = klip(c, t, son, stil, i, taban=taban)
        if i > 0:
            k["gecis"] = {"tip": "kesme"}
        klipler.append(k)
        t, i = son, i + 1

    # kanca yazısı + şehir cümleleri (altyazı) + seslendirme
    katman.append({"tip": "golge_bant", "bas": 0.0, "son": round(kanca_son, 3), "merkez": 0.36, "yukseklik": 0.36,
                   "guc": stil.get("okunurluk_bandi_guc", 0.5), "gecis": 0.25})
    katman.append({"tip": "yazi", "bas": 0.08, "son": round(kanca_son - 0.04, 3), "metin": kanca, "rol": "baslik",
                   "konum": plan.get("kanca_konum", [0.5, 0.36]), "anim": "pop", "anim_sure": 0.18,
                   "boyut": plan.get("kanca_boyut", 132), "cikis": "yok", "maks_en": 0.86})
    sfx.ekle(0.08, (stil.get("sfx", {}) or {}).get("baslik_ilk") or {"tur": "pop", "db": -15}, -15, 3)
    for tur, metin, s, b0, b1 in bolumler:
        if s:
            ses_parca.append({"dosya": os.path.relpath(s["dosya"], taban).replace("\\", "/"), "bas": round(b0 + 0.12, 3)})
        if tur != "cumle":
            continue
        if s and s.get("kelimeler"):
            vurgular = {w.strip("*.,!?").lower() for w in metin.split() if w.startswith("*")}
            for k0, k1, w in s["kelimeler"]:
                altyazi_kel.append([round(b0 + 0.12 + k0, 3), round(b0 + 0.12 + k1, 3),
                                    ("*" + w + "*") if w.strip(".,!?").lower() in vurgular else w])
        else:
            altyazi_par.append([round(b0 + 0.1, 3), round(b1 - 0.05, 3), metin])

    # ---------------- 3) DÖNÜŞ
    donus = plan.get("donus") or [f"{marka.get('ad', '')}'nda!"]
    donus_sure = max(4 * T, (len(donus) + 1.5) * T)
    donus_ses = None
    if ses_ayar and plan.get("donus_seslendir", True):
        donus_ses = SS.cumle_uret(" ".join(donus).replace("*", ""), ses_ayar, ses_klasor)
        donus_sure = max(donus_sure, donus_ses["sure"] + 0.5)
        ses_parca.append({"dosya": os.path.relpath(donus_ses["dosya"], taban).replace("\\", "/"), "bas": round(donus_t + 0.05, 3)})
    donus_son = izgaraya(donus_t + donus_sure)

    # ---------------- 4) MEKÂN
    mekan = plan.get("mekan", {})
    m_cumleler = list(mekan.get("cumleler", []))
    m_sesler = _cumle_seslendir(m_cumleler, ses_ayar, ses_klasor)
    m_sure_cumle = sum((s["sure"] + 0.3) if s else SS.tahmini_sure(c.replace("*", "")) for c, s in zip(m_cumleler, m_sesler))
    hedef = float(plan.get("sure", 0) or 0)
    m_sure = max(m_sure_cumle, (hedef - kap_sure - donus_son) if hedef else 0, 8 * T)
    mekan_son = izgaraya(donus_son + m_sure)

    secilen = []
    if mekan.get("cekim_havuzu"):
        ch = mekan["cekim_havuzu"]
        tp = stil.get("tempo", {})
        havuz = cekim_havuzu(ch.get("kaynaklar", []), taban, ch.get("haric", []), en_kisa=u * 0.98,
                             hiz=ch.get("hiz", tp.get("video_hiz", 1.0)), parca_sn=ch.get("parca_sn", tp.get("parca_sn")),
                             sahne_basina=ch.get("sahne_basina", tp.get("sahne_basina")))
        # dönüş yazısının arkası TEK sakin çekim (en uzun sahne, gerekirse ağır çekim): yazı okunur, göz yorulmaz
        dl = donus_son - donus_t
        en = max(range(len(havuz)), key=lambda i: havuz[i]["cekim"]["sure"] - 0.01 * havuz[i]["cekim"]["hareket"])
        h = havuz.pop(en)
        pay = C.kenar_payi(h["analiz"])
        kap_ = h["cekim"]["sure"] - 2 * pay
        c = {"kaynak": h["kaynak"], "giris": round(h["cekim"]["bas"] + pay, 4), "rol": "urun"}
        if kap_ < dl:
            c["hiz"] = round(max(0.5, kap_ / dl) * 0.999, 4)
        secilen.append((c, donus_t, donus_son))
        noktalar = [round(donus_son + j * u, 4) for j in range(int(round((mekan_son - donus_son) / u)) + 1)]
        izgara = [(x, vurus_gucu(izg, x)) for x in noktalar]
        tempo = dict(stil.get("tempo", {}))
        tempo.update(mekan.get("tempo", {}))
        cozum = C.hizala(havuz, izgara, tempo.get("hedef_sn", 0.6), tempo.get("uzunluklar", [1, 2, 3]), **ch.get("agirliklar", {}))
        if not cozum:
            raise ValueError("Mekân çekim havuzu süreyi dolduramıyor: 'sure'yi kısalt ya da çekim ekle")
        for d in cozum:
            h = havuz[d["havuz_i"]]
            c = {"kaynak": h["kaynak"], "giris": d["giris"], "rol": "urun"}
            if abs(d["hiz"] - 1) > 1e-3:
                c["hiz"] = d["hiz"]
            secilen.append((c, d["bas"], d["son"]))
    else:
        cs = mekan.get("cekimler", [])
        if not cs:
            raise ValueError("plan.mekan: 'cekim_havuzu' ya da 'cekimler' gerekli")
        # her görsel en az ~2 vuruş (fotoğraf okunsun); sığmayanlar sondan düşer (liste öncelik sırasında gelir)
        en_az = float(mekan.get("en_az_sn", max(2 * T, 1.1)))
        n = max(1, min(len(cs), int((mekan_son - donus_t) / en_az)))
        if n < len(cs):
            uyarilar.append(f"mekân: {len(cs)} görselden {n} tanesi sığdı (sure'yi uzat ya da görsel azalt)")
            cs = cs[:n]
        adim = (mekan_son - donus_t) / len(cs)
        t = donus_t
        for j, c in enumerate(cs):
            son = mekan_son if j == len(cs) - 1 else izgaraya(t + adim)
            secilen.append((dict(c), t, son))
            t = son
    ozel_etiket = {}  # cekimler'de {"etiket": "Dana Antrikot"} → o dilime etiket (fotoğraf/çekim kendi ürün adıyla)
    for j, (c, b0, b1) in enumerate(secilen):
        if c.get("etiket"):
            ozel_etiket[j] = c.pop("etiket")
    for j, (c, b0, b1) in enumerate(secilen):
        k = klip(c, b0, b1, stil, len(klipler), taban=taban)
        k["gecis"] = {"tip": "flas", "sure": 0.22} if j == 0 else {"tip": "kesme"}
        klipler.append(k)
    # etiketler: {"metin","kaynak_aralik":[t0,t1]} → kaynağı o aralıktan gelen dilime (görüntüyle eşleşir);
    # düz metin → dönüşten sonraki dilimlere sırayla
    et = list(mekan.get("etiketler", []))
    kullanildi = set()
    for j, metin in ozel_etiket.items():
        c, b0, b1 = secilen[j]
        if b0 < donus_son - 1e-3 or b1 - b0 < 0.85:  # dönüş yazısının arkası etiketsiz
            continue
        kullanildi.add(j)
        katman.append({"tip": "etiket", "bas": round(b0 + 0.08, 3), "son": round(b1 - 0.04, 3), "metin": metin,
                       "konum": [0.5, 0.8]})
    for e in et:
        e = {"metin": e} if isinstance(e, str) else e
        for j, (c, b0, b1) in enumerate(secilen):
            if j in kullanildi or b0 < donus_son - 1e-3 or b1 - b0 < 0.85:
                continue
            ar = e.get("kaynak_aralik")
            if ar and not (ar[0] <= float(c.get("giris", 0)) < ar[1]):
                continue
            kullanildi.add(j)
            katman.append({"tip": "etiket", "bas": round(b0 + 0.08, 3), "son": round(b1 - 0.04, 3), "metin": e["metin"],
                           "ek": e.get("ek"), "konum": [0.5, 0.8]})
            break
    # dönüş yazısı: satırlar vuruşlarda patlar
    zam = [round(donus_t + 0.06 + j * T, 4) for j in range(len(donus))]
    katman.append({"tip": "golge_bant", "bas": round(donus_t, 3), "son": round(donus_son, 3), "merkez": 0.42,
                   "yukseklik": 0.42, "guc": 0.55, "gecis": 0.15})
    katman.append({"tip": "yazi_yigin", "bas": zam[0], "son": round(donus_son, 4), "satirlar": donus, "zamanlar": zam,
                   "konum": plan.get("donus_konum", [0.5, 0.38]), "boyut": plan.get("donus_boyut", 120),
                   "anim_sure": 0.14, "baslangic_olcek": 0.7, "geri_tepme": 2.0, "cikis_sure": 0.15})
    sfx.ekle(donus_t, {"tur": "whoosh", "db": -14}, -14, 3)
    sfx.ekle(donus_t + 0.06, {"tur": "impact", "db": -12}, -12, 3)
    # mekân cümleleri (dönüşten sonra)
    t = donus_son
    for c, s in zip(m_cumleler, m_sesler):
        d = (s["sure"] + 0.3) if s else SS.tahmini_sure(c.replace("*", ""))
        if s:
            ses_parca.append({"dosya": os.path.relpath(s["dosya"], taban).replace("\\", "/"), "bas": round(t + 0.1, 3)})
            vurgular = {w.strip("*.,!?").lower() for w in c.split() if w.startswith("*")}
            for k0, k1, w in s["kelimeler"]:
                altyazi_kel.append([round(t + 0.1 + k0, 3), round(t + 0.1 + k1, 3),
                                    ("*" + w + "*") if w.strip(".,!?").lower() in vurgular else w])
        else:
            altyazi_par.append([round(t + 0.1, 3), round(min(mekan_son, t + d) - 0.05, 3), c])
        t += d

    if altyazi_kel:
        katman.append({"tip": "altyazi", "kelimeler": altyazi_kel, "grup": 3, "konum": [0.5, 0.7],
                       "bas": altyazi_kel[0][0], "son": round(altyazi_kel[-1][1] + 0.25, 3)})
    if altyazi_par:
        katman.append({"tip": "altyazi", "parcalar": altyazi_par, "konum": [0.5, 0.7],
                       "bas": altyazi_par[0][0], "son": altyazi_par[-1][1]})

    # ---------------- 5) KAPANIŞ
    son_klip = klipler[-1]
    son_klip["son"] = round(mekan_son + kap_sure, 4)
    son_klip["gorunur_son"] = round(mekan_son + kap.get("giris_sure", 0.6) + 0.05, 4)
    if kaynak_turu(son_klip["kaynak"], taban) == "video":  # kapanış silmesi sürerken sahne bitmesin: gerekirse hafif yavaşlat
        a = C.cekimler(coz_yol(son_klip["kaynak"], taban))
        _, ck = C.cekim_bul(a, son_klip["giris"])
        kap_src = ck["son"] - C.kenar_payi(a) - son_klip["giris"]
        gerek = son_klip["gorunur_son"] - son_klip["bas"]
        hz = float(son_klip.get("hiz", 1.0))
        if gerek * hz > kap_src > 0:
            son_klip["hiz"] = round(kap_src / gerek * 0.999, 4)
    kapanis = {"tip": "marka_karti", "bas": round(mekan_son, 4), "son": round(mekan_son + kap_sure, 4)}
    for a_ in ("varyant", "metin", "slogan", "satir", "hiz", "giris", "giris_sure", "logo", "merkez", "alt"):
        if a_ in kap:
            kapanis[a_] = kap[a_]
    katman.append(kapanis)
    sfx.ekle(mekan_son, (stil.get("sfx", {}) or {}).get("kapanis"), -12, 2)
    cta = plan.get("cta", (marka.get("anlatim") or {}).get("cta"))
    if cta:
        katman.append({"tip": "yazi", "bas": round(mekan_son + 0.45, 3), "son": round(mekan_son + kap_sure, 3), "metin": cta,
                       "rol": "kapanis_kucuk" if (stil.get("yazi") or {}).get("kapanis_kucuk") else "kucuk",
                       "konum": plan.get("cta_konum", [0.5, 0.72]), "anim": "kay", "cikis": "yok", "boyut": 40})

    kurgu["sure"] = round(mekan_son + kap_sure, 4)
    kurgu["klipler"] = klipler
    kurgu["katmanlar"] = katman
    m = muzik_alani(plan, stil)
    if m:
        m.setdefault("db", -4 if ses_parca else 0)
        kurgu["muzik"] = m
    if ses_parca:
        kurgu["seslendirme"] = {"parcalar": ses_parca, "db": ses_ayar.get("db", 0), "kisma_db": ses_ayar.get("kisma_db", -14)}
    kurgu["sfx"] = sfx.sonuc()
    kurgu["_ritim"] = {"bpm": round(60 / T, 2), "T": round(T, 4), "ilk_vurus": round(izg.t0, 4),
                       "bolumler": {"kanca": [0, kanca_son], "sehir": [kanca_son, donus_t], "donus": [donus_t, donus_son],
                                    "mekan": [donus_son, mekan_son], "kapanis": [mekan_son, mekan_son + kap_sure]}}
    if uyarilar:
        kurgu["_uyarilar"] = uyarilar
    return kurgu
