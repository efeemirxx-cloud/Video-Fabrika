# -*- coding: utf-8 -*-
"""KONSEPT: Ürün / Menü Vitrini (ürünleri adı ve fiyatıyla tek tek sunan, bilgi kartıyla biten kurgu)

Yapı:  AÇILIŞ (mekân/kahraman çekimi + marka adı + alt başlık)  →  ÜRÜNLER (her ürün 1-2 çekim, etiket: ad + fiyat;
       her 2 üründen sonra bir atmosfer çekimi)  →  BİLGİ KARTI (adres / saat / telefon / instagram, bulanık arka plan)
       →  MARKA KARTI.  Kesmeler müziğin vuruşlarında; ürün etiketleri kesmeden hemen sonra girer.
Kasap vitrini, menü tanıtımı, fırın ürünleri, günün yemekleri, yeni sezon ürünleri için.

Plan alanları:
  "acilis": {"kaynak","giris","odak","baslik":"Örnek Lokanta","alt":"Ev yemekleri · 1987"}
  "urunler": [{"ad":"Kuru Fasulye","fiyat":"120 ₺","cekimler":[{"kaynak","giris","odak"}]}]
  "atmosfer": [{"kaynak","giris","odak"}]
  "bilgi": {"kaynak","giris","odak","baslik":"Bizi ziyaret edin"}   (marka.json'daki adres/saat/telefon/instagram kullanılır)
  "sure": 30,  "kapanis": {...}
"""
from motor.kompozit import stil_yukle, marka_yukle
from motor.temel import coz_yol

from .ortak import Izgara, SfxButce, cekime_sigdir, dagit, gecis_sec, kaynak_turu, klip, muzik_alani, muzik_analizi, temel_kurgu

AD = "Ürün / Menü Vitrini"


def uret(plan, taban, kurgu_klasor):
    stil_ad = plan.get("stil", "zarif")
    stil = stil_yukle(stil_ad)
    marka = marka_yukle(plan.get("marka"), taban) if plan.get("marka") else {}
    analiz = muzik_analizi(plan, taban, kurgu_klasor)
    izg = Izgara(analiz, (plan.get("muzik") or {}).get("giris", 0.0))
    T = izg.T
    tempo = stil.get("tempo", {})
    birim = tempo.get("birim", 1)
    kap = dict(stil.get("kapanis", {}))
    kap.update(plan.get("kapanis", {}))
    kap_sure = kap.get("sure", 3.0)
    hedef = float(plan.get("sure", 30))

    # sıralı çekim listesi: (çekim, rol, katmanlar-fonksiyonu)
    sira = []
    ac = plan.get("acilis")
    if ac:
        sira.append((ac, "kanca", "acilis"))
    atm = list(plan.get("atmosfer", []))
    for n, u in enumerate(plan.get("urunler", [])):
        for j, c in enumerate(u.get("cekimler", [])):
            sira.append((c, c.get("rol", "urun" if j == 0 else "detay"), ("urun", u) if j == 0 else ("urun_devam", u)))
        if n % 2 == 1 and atm:
            sira.append((atm.pop(0), "atmosfer", None))
    for c in atm:
        sira.append((c, "atmosfer", None))
    bilgi = plan.get("bilgi")
    bilgi_var = bilgi and any(marka.get(a) for a in ("adres", "saatler", "telefon", "instagram"))
    if bilgi_var:
        sira.append((bilgi, "final", "bilgi"))

    istenen = []
    for c, rol, tur in sira:
        v = c.get("vurus") or tempo.get(rol, tempo.get("varsayilan", 4))
        if tur == "acilis":
            v = max(v, 5)
        if tur == "bilgi":
            v = max(v, 6)
        istenen.append(v)
    butce = (hedef - kap_sure - izg.t0) / T
    vuruslar = dagit(istenen, max(butce, len(sira) * birim), birim, max(2, birim))
    # videolara stilin ağır çekimi (60 fps kaynak + 0.5 hız = pürüzsüz), sonra kaynak sahnesine sığdır
    sira = [(dict(c), rol, tur) for c, rol, tur in sira]
    vh = stil.get("video_hiz")
    for c, _, _ in sira:
        if vh and "hiz" not in c and kaynak_turu(c["kaynak"], taban) == "video":
            c["hiz"] = vh
    uyarilar = []
    sureler = [v * T for v in vuruslar]
    sureler[0] += izg.t0
    sureler = cekime_sigdir([c for c, _, _ in sira], sureler, taban, birim * T, uyarilar)
    sinir = [0.0]
    for d in sureler:
        sinir.append(round(sinir[-1] + d, 4))

    kurgu = temel_kurgu(plan, stil_ad, taban)
    klipler, katman = [], []
    sfx = SfxButce(stil.get("sfx", {}).get("azami", 3))
    bas = 0.0
    for i, (c, rol, tur) in enumerate(sira):
        son = sinir[i + 1]
        k = klip(c, bas, son, stil, i, rol, taban=taban)
        if i > 0:
            k["gecis"] = gecis_sec(stil, i, vurgu=(tur == "bilgi"))
        klipler.append(k)
        gp = k.get("gecis", {}).get("sure", 0) / 2
        if tur == "acilis":
            kz = ac.get("konum", [0.5, 0.42])
            if stil.get("okunurluk_bandi", True):
                katman.append({"tip": "golge_bant", "bas": 0.0, "son": round(son, 3), "merkez": kz[1] + 0.03,
                               "yukseklik": 0.32, "guc": stil.get("okunurluk_bandi_guc", 0.5)})
            katman.append({"tip": "yazi", "bas": round(0.35, 3), "son": round(son - 0.1, 3), "rol": "baslik",
                           "metin": ac.get("baslik", marka.get("ad", "")), "konum": ac.get("konum", [0.5, 0.42]),
                           "anim": "zarif", "anim_sure": 1.1, "cikis_sure": 0.4,
                           **({"boyut": ac["boyut"]} if ac.get("boyut") else {})})
            if ac.get("alt") or marka.get("slogan"):
                katman.append({"tip": "yazi", "bas": round(0.95, 3), "son": round(son - 0.1, 3), "rol": "kucuk",
                               "metin": ac.get("alt") or marka.get("slogan"), "konum": [ac.get("konum", [0.5, 0.42])[0],
                                                                                       ac.get("konum", [0.5, 0.42])[1] + 0.07],
                               "anim": "zarif", "anim_sure": 1.0, "cikis_sure": 0.4})
        elif isinstance(tur, tuple) and tur[0] == "urun":
            u = tur[1]
            # ürünün tüm çekimleri boyunca etiket (son çekimin sonuna kadar)
            n_cek = len(u.get("cekimler", []))
            uson = sinir[min(len(sinir) - 1, i + n_cek)]
            katman.append({"tip": "etiket", "bas": round(bas + gp + 0.1, 3), "son": round(uson - 0.1, 3),
                           "metin": u.get("ad", ""), "ek": u.get("fiyat"), "konum": u.get("konum", [0.5, 0.78])})
        elif tur == "bilgi":
            katman.append({"tip": "arka_efekt", "bas": round(bas, 3), "son": round(son + kap_sure, 3),
                           "bulanik": 22, "karart": 0.45, "gecis": 0.8})
            if c.get("baslik", "Bizi ziyaret edin"):
                katman.append({"tip": "yazi", "bas": round(bas + 0.3, 3), "son": round(son, 3), "rol": "baslik",
                               "metin": c.get("baslik", "Bizi ziyaret edin"), "konum": [0.5, 0.36], "anim": "zarif",
                               "anim_sure": 0.9, "boyut": 84, "cikis": "yok"})
            katman.append({"tip": "bilgi", "bas": round(bas + 0.7, 3), "son": round(son, 3), "marka_alanlari": True,
                           "konum": [0.5, 0.55]})
        bas = son
    # son klip kapanış boyunca sürsün
    klipler[-1]["son"] = round(bas + kap_sure, 4)
    klipler[-1]["gorunur_son"] = round(bas + kap.get("giris_sure", 0.6) + 0.05, 4)
    kapanis = {"tip": "marka_karti", "bas": round(bas, 4), "son": round(bas + kap_sure, 4)}
    for a in ("varyant", "metin", "slogan", "satir", "hiz", "giris", "giris_sure", "logo", "alt"):
        if a in kap:
            kapanis[a] = kap[a]
    katman.append(kapanis)
    sfx.ekle(bas, (stil.get("sfx", {}) or {}).get("kapanis"), -10, 2)
    kurgu["sure"] = round(bas + kap_sure, 4)
    kurgu["klipler"] = klipler
    kurgu["katmanlar"] = katman
    m = muzik_alani(plan, stil)
    if m:
        kurgu["muzik"] = m
    kurgu["sfx"] = sfx.sonuc()
    kurgu["_ritim"] = {"bpm": round(60 / T, 2), "T": round(T, 4), "ilk_vurus": round(izg.t0, 4),
                       "kaynak": "müzik analizi" if analiz else "sanal ızgara (müzik yok)"}
    if uyarilar:
        kurgu["_uyarilar"] = uyarilar
    return kurgu
