# -*- coding: utf-8 -*-
"""KONSEPT: Ritmik Tanıtım (mekân / marka tanıtım kurgusu, müziğin vuruşlarına oturan hızlı kesmeler)

Yapı:  KANCA (en güçlü görüntü: tabela / imza ürün)  →  ATMOSFER + ÜRÜN + DETAY akışı (yarım vuruşlarda
       sert kesmeler)  →  FİNAL çekimi: arka plan bulanıklaşıp marka rengine boyanır, başlık satırları
       vuruşlarda tek tek patlar (BİR / ŞEHİR / EFSANESİ)  →  MARKA KARTI (kapanış).
Referans: Örnek Lokanta tanıtım videosu (23,8 sn, ~100 BPM, 29 çekim, hepsi yarım vuruşun katı).

Plan alanları:
  "cekimler": [{"kaynak","giris","rol":"kanca|atmosfer|urun|detay|insan|final","odak":[x,y],
                "vurus":n (isteğe bağlı süre), "etiket":"Kuru Fasulye", "etiket_ek":"120 ₺", "ses":-10}]
  "baslik": ["BİR","ŞEHİR","EFSANESİ"]   (final çekiminde vuruşlarda belirir)
  "acilis_yazi": "İstanbul'un en eski lokantası"  (isteğe bağlı, kanca üstünde)
  "sure": 24   (hedef süre, kapanış dahil)
  "kapanis": {"sure": 2.4, "varyant": "kayan_bant|merkez"}

İKİ ÇEKİM SEÇME YOLU
  a) Elle: "cekimler" listesi. Her video çekimi kaynakta TEK SAHNE içinde kalacak şekilde otomatik
     kaydırılır / kısaltılır (motor/cekim.py · sigdir); açılan süre diğer çekimlere dağıtılır.
  b) Otomatik: "cekim_havuzu": {"kaynaklar": ["a.mp4", {"dosya":"b.mp4","haric":[[0,2]]}], "haric": [[t1,t2]]}
     Videolar sahnelere bölünür; KESME OPTİMİZASYONU (dinamik programlama, motor/cekim.py · hizala)
     hangi sahnenin hangi vuruş diliminde, sahnenin hangi penceresiyle kullanılacağını seçer:
     vuruş gücü + görüntü kalitesi (keskinlik, canlılık, pozlama) − tempo sapması − sıra atlama.
     "cekimler" yine verilebilir; o zaman "final" oradan alınır, etiketler sırayla dağıtılır.
"""
import os

from motor import cekim as C
from motor.kompozit import stil_yukle
from motor.temel import coz_yol

from .ortak import (Izgara, SfxButce, cekim_havuzu, cekime_sigdir, dagit, gecis_sec, kaynak_turu, klip, muzik_alani,
                    muzik_analizi, temel_kurgu, vurus_gucu)

AD = "Ritmik Tanıtım"
ESNEK_NOT = "%12 yavaşlatmayla"


def _final_zamanlama(by, T, n_satir, tempo):
    """Başlık satırlarının çıkış anları (final kesmesine göre) ve final bölümünün süresi."""
    if not n_satir:
        return [], tempo.get("final", 2) * T
    if "ilk_gecikme" not in by:  # eski davranış: her vuruşta bir satır
        zs = [T * (1 + j) for j in range(n_satir)]
        return zs, zs[-1] + T * 1.5
    z0 = by["ilk_gecikme"]
    zs = [z0] + [z0 + T * (by.get("ilk_bosluk_vurus", 0.25) + (j + 1) * by.get("aralik_vurus", 1.0))
                 for j in range(n_satir - 1)]
    return zs, zs[-1] + T * by.get("son_bekleme_vurus", 1.0)


def _izgara_noktalari(izg, u, F_hedef):
    noktalar, j = [0.0], 0
    while True:
        t = izg.t0 + j * u
        if t > F_hedef + u * 0.5:
            break
        if t >= 0.2:
            noktalar.append(round(t, 4))
        j += 1
    return noktalar


def _kullanilan(ch):
    """Seri üretim: önceki videolarda kullanılan parçalar [[dosya_adı, parça_başı], ...] → küme (yeniden kullanım cezası)."""
    return {tuple([u[0]] + [round(float(x), 2) for x in u[1:]]) for u in ch.get("kullanilan", [])} or None


def uret(plan, taban, kurgu_klasor):
    stil_ad = plan.get("stil", "afis")
    stil = stil_yukle(stil_ad)
    analiz = muzik_analizi(plan, taban, kurgu_klasor)
    izg = Izgara(analiz, (plan.get("muzik") or {}).get("giris", 0.0))
    T = izg.T
    tempo = stil.get("tempo", {})
    birim = tempo.get("birim", 0.5)
    u = birim * T
    kap = dict(stil.get("kapanis", {}))
    kap.update(plan.get("kapanis", {}))
    kap_sure = kap.get("sure", 2.4)
    hedef = float(plan.get("sure", 22))
    by = dict(stil.get("baslik_yigin", {}))
    by.update(plan.get("baslik_yigin", {}))
    satirlar = plan.get("baslik") or []
    zs_rel, final_sure = _final_zamanlama(by, T, len(satirlar), tempo)
    uyarilar = []

    cekimler = [dict(c) for c in plan.get("cekimler", [])]
    final = None
    if cekimler:
        if not any(c.get("rol") == "final" for c in cekimler) and not plan.get("cekim_havuzu"):
            cekimler[-1]["rol"] = "final"
        fi = [i for i, c in enumerate(cekimler) if c.get("rol") == "final"]
        if fi:
            final = cekimler.pop(fi[-1])

    noktalar = _izgara_noktalari(izg, u, max(1.0, hedef - kap_sure - final_sure))
    F = noktalar[-1]

    if plan.get("cekim_havuzu"):
        ch = plan["cekim_havuzu"]
        haric = list(ch.get("haric", []))
        if final and kaynak_turu(final["kaynak"], taban) == "video":
            a = C.cekimler(coz_yol(final["kaynak"], taban))
            _, fc = C.cekim_bul(a, float(final.get("giris", 0)))
            haric.append([fc["bas"] + 1e-3, fc["son"] - 1e-3])
        havuz = cekim_havuzu(ch.get("kaynaklar", []), taban, haric, en_kisa=u * 0.98,
                             hiz=ch.get("hiz", tempo.get("video_hiz", 1.0)), parca_sn=ch.get("parca_sn", tempo.get("parca_sn")),
                             sahne_basina=ch.get("sahne_basina", tempo.get("sahne_basina")), kullanilan=_kullanilan(ch),
                             sahne_sirasi=ch.get("sahne_sirasi", 0), odak=ch.get("odak"))
        if final is None and havuz:
            # FİNAL: katalogda rol "final" olan dosyaların anları arasından en güçlüsü (bonus: an gücü, kullanıcı onayı,
            # seride kullanılmışsa ceza), eşitlikte net ve sakin olan. Kısa olabilir: başlık arkasında bulanıklaştığı için
            # yavaşlatılır (referans kurguda pencere/lamba anı ~0,3× oynar).
            ham = cekim_havuzu(ch.get("kaynaklar", []), taban, haric, en_kisa=u * 0.98,
                               sahne_basina=ch.get("sahne_basina", tempo.get("sahne_basina")), kullanilan=_kullanilan(ch),
                               sahne_sirasi=ch.get("sahne_sirasi", 0), odak=ch.get("odak"))
            gerek = final_sure + kap.get("giris_sure", 0.6) + 0.3
            adaylar = [i for i, x in enumerate(ham) if x.get("rol") == "final"] or list(range(len(ham)))  # katalogda rol: final
            # dosyanın ilerisindeki an tercih edilir: önünde hazırlık dizisi için yer kalır
            en = max(adaylar, key=lambda i: (round(ham[i]["bonus"] + 0.012 * min(ham[i]["cekim"]["bas"], 10), 3),
                                             min(ham[i]["cekim"]["sure"], gerek * 0.5),
                                             ham[i]["cekim"].get("keskinlik", 0) - 0.03 * ham[i]["cekim"]["hareket"]))
            h = ham[en]
            g0 = h["cekim"]["bas"] + C.kenar_payi(h["analiz"])
            final = {"kaynak": h["kaynak"], "giris": round(g0, 4), "rol": "final"}
            # finalin kullanacağı aralık montajda tekrar görünmesin
            havuz = [x for x in havuz if not (x["yol"] == h["yol"] and x["cekim"]["bas"] < g0 + gerek and x["cekim"]["son"] > g0)]
        if final is not None and havuz:
            # Finalin SAHNESİ montajın ortasında görünmez (final ona geri sıçramış gibi durmasın) AMA finalden hemen önce,
            # aynı dosyadan ileri giden bir HAZIRLIK dizisi olarak gelir: referans kurguda salon geniş → koltuklar →
            # pencere → lamba (final). Kamera hep ileri gider, atmosfer kurulur, başlık en güzel kareye oturur.
            fy = os.path.abspath(coz_yol(final["kaynak"], taban))
            fg = float(final.get("giris", 0))
            fs = {x["sahne"] for x in havuz if os.path.abspath(x["yol"]) == fy}
            hazirlik = [x for x in havuz if os.path.abspath(x["yol"]) == fy and x["cekim"]["son"] <= fg - 0.1]
            # odak mekânın kendisiyse (final konusu odakta) hazırlık dizisi uzar: mekân videosu
            n_ = ch.get("hazirlik_sayi", 5 if any(x.get("odakta") for x in hazirlik) else 3)
            if len(hazirlik) > n_:  # baştan sona yayılmış en çok n_ an (geniş → yakın ilerleme)
                hazirlik = [hazirlik[round(j * (len(hazirlik) - 1) / (n_ - 1))] for j in range(n_)] if n_ > 1 else hazirlik[-1:]
            hazirlik = [dict(x, bonus=x["bonus"] + 0.12, _hazirlik=True, cekim=dict(x["cekim"], kok=x["cekim"]["bas"]))
                        for x in hazirlik]
            havuz = ([x for x in havuz if x["sahne"] not in fs] or havuz) + hazirlik
        if havuz and ch.get("kanca", True):
            # KANCA: ilk saniye izleyiciyi tutar → katalog anlarından en güçlü an (güç, aksiyon, onay; seri üretimde
            # kullanılmışlar ve önceki videoların kanca dosyaları hariç) başa alınır; sahnesi hikâyede tekrar görünmez
            kh = set(ch.get("kanca_haric", []))
            adaylar = [x for x in havuz if x.get("an") and x["an"]["guc"] >= 4 and x["an"]["tur"] != "genis"
                       and not x.get("_hazirlik") and os.path.basename(x["yol"]) not in kh]
            if ch.get("odak"):  # odaklı videoda kanca odaktan; odakta güçlü an yoksa kanca yok (mekânı kuran planla açılır)
                adaylar = [x for x in adaylar if x.get("odakta")]
            if adaylar:
                adaylar = [x for x in adaylar if x["cekim"]["sure"] >= 1.2 * x.get("hiz", 1.0)] or adaylar  # ilk dilimi doldurmalı
                k_ = max(adaylar, key=lambda x: (round(x["bonus"], 3), x["an"]["tur"] == "aksiyon", x["cekim"]["sure"]))
                havuz = [dict(k_, bonus=k_["bonus"] + 0.6)] + [x for x in havuz if x["sahne"] != k_["sahne"]]
        izgara =[(t, vurus_gucu(izg, t)) for t in noktalar]
        cozum = C.hizala(havuz, izgara, tempo.get("hedef_sn", 0.6), tempo.get("uzunluklar", [1, 2, 3]),
                         **{**tempo.get("agirliklar", {}), **ch.get("agirliklar", {})})
        if not cozum:
            top = sum(h["cekim"]["sure"] for h in havuz)
            raise ValueError(f"Çekim havuzu bu süreyi dolduramıyor: havuzda {len(havuz)} sahne / {top:.1f} sn var, "
                             f"final öncesi {F:.1f} sn gerekiyor (sahneler bölünmeden, en çok {ESNEK_NOT}). "
                             "Daha çok kaynak ekle ya da 'sure'yi kısalt.")
        secilen = []
        for i, d in enumerate(cozum):
            h = havuz[d["havuz_i"]]
            c = {"kaynak": h["kaynak"], "giris": d["giris"], "rol": "kanca" if i == 0 else "atmosfer", "_sahne": h.get("sahne"),
                 "_an": h.get("an")}
            if abs(d["hiz"] - 1) > 1e-3:
                c["hiz"] = d["hiz"]
            secilen.append((c, d["bas"], d["son"]))
        # aynı çekimin kaynakta bitişik iki parçası art arda seçildiyse tek plan yap: aradaki 0,04 sn'lik boşluk
        # göze "takılma" (mikro atlama kesmesi) olarak görünür; kesintisiz kamera hareketi kesilmeden akmalı
        birlesik = []
        for c, b0, s0 in secilen:
            if birlesik:
                pc, pb, ps = birlesik[-1]
                p_son = pc["giris"] + (ps - pb) * pc.get("hiz", 1.0)
                c_son = c["giris"] + (s0 - b0) * c.get("hiz", 1.0)
                if (pc["kaynak"] == c["kaynak"] and -0.02 <= c["giris"] - p_son <= 0.45
                        and (c_son - pc["giris"]) / (s0 - pb) <= 1.8):
                    pc = dict(pc, hiz=round((c_son - pc["giris"]) / (s0 - pb), 4))
                    birlesik[-1] = (pc, pb, s0)
                    continue
            birlesik.append((c, b0, s0))
        secilen = birlesik
        etiketler = [c for c in cekimler if c.get("etiket")]
        for (c, _, _), e in zip(secilen[1:], etiketler):
            c["etiket"], c["etiket_ek"] = e["etiket"], e.get("etiket_ek")
        ue = ch.get("urun_etiketi")
        if ue and not etiketler:
            # ÜRÜN ETİKETİ: katalog anlarındaki 'urun' adı ekranda yazılır (menü/ürün tanıtımı). Yalnız ekranda yeterince
            # kalan (≥ 0,85 sn) planlara, her ürün bir kez, en çok 'en_cok' (4) etiket; kanca planına yazılmaz.
            en_cok = ue.get("en_cok", 4) if isinstance(ue, dict) else 4
            fiyat = (ue.get("fiyatlar") or {}) if isinstance(ue, dict) else {}
            yazilan, son_et = set(), -9.0
            for j, (c, b0, s0) in enumerate(secilen):
                an_ = c.get("_an") or {}
                ur = an_.get("urun")
                aralik = ue.get("aralik", 1.5) if isinstance(ue, dict) else 1.5
                if (j == 0 or not ur or ur in yazilan or s0 - b0 < 0.85 or len(yazilan) >= en_cok
                        or b0 - son_et < aralik):
                    continue  # etiketler arası en az 1,5 sn: ekran kalabalıklaşmasın
                son_et = s0
                c["etiket"] = ur
                if fiyat.get(ur):
                    c["etiket_ek"] = fiyat[ur]
                yazilan.add(ur)
    else:
        if not cekimler:
            raise ValueError("plan: 'cekimler' ya da 'cekim_havuzu' gerekli")
        butce = (F - izg.t0) / T
        istenen = [c.get("vurus") or tempo.get(c.get("rol", "varsayilan"), tempo.get("varsayilan", 1.5)) for c in cekimler]
        vuruslar = dagit(istenen, butce, birim, birim)
        sureler = [v * T for v in vuruslar]
        sureler[0] += izg.t0
        sureler = cekime_sigdir(cekimler, sureler, taban, u, uyarilar)
        secilen, t = [], 0.0
        for c, d in zip(cekimler, sureler):
            secilen.append((c, round(t, 4), round(t + d, 4)))
            t += d
        F = round(t, 4)

    kurgu = temel_kurgu(plan, stil_ad, taban)
    klipler, katman, sfx = [], [], SfxButce(stil.get("sfx", {}).get("azami", 8))
    sfx_stil = stil.get("sfx", {})
    # flaş kesmeleri: stilin istediği kesme numarasından itibaren, önceki klipten farklı sahneye geçilen ilk kesme
    flas_kesmeleri = set()
    for hedef_i in (stil.get("gecisler", {}).get("flas") or {}).get("kesmeler", []):
        for j in range(max(1, hedef_i), len(secilen)):
            s0, s1 = secilen[j - 1][0].get("_sahne"), secilen[j][0].get("_sahne")
            if s0 is None or s1 is None or s0 != s1:
                flas_kesmeleri.add(j)
                break
    for i, (c, bas, son) in enumerate(secilen):
        c = {x: y for x, y in c.items() if x not in ("_sahne", "_an")}
        k = klip(c, bas, son, stil, i, taban=taban)
        if i > 0:
            k["gecis"] = gecis_sec(stil, i)
            tip = k["gecis"]["tip"]
            ad = "kaydir" if tip.startswith("kaydir") else tip
            sfx.ekle(bas, (sfx_stil.get("vurgu_gecis") or {}).get(ad), -13, 1)
        klipler.append(k)
        fl = stil.get("gecisler", {}).get("flas")
        if fl and i in flas_kesmeleri:  # renkli flaş yalnız MEKÂN DEĞİŞEN kesmede (klip sınırına dokunmaz)
            yr = fl.get("sure", 0.3) / 2
            katman.append({"tip": "renk_flas", "bas": round(bas - yr, 4), "son": round(bas + yr, 4), "tepe": bas,
                           "renk": fl.get("renk", "marka.ana"), "guc": fl.get("guc", 0.8)})
        if c.get("etiket"):
            katman.append({"tip": "etiket", "bas": round(bas + 0.12, 3), "son": round(son - 0.04, 3), "metin": c["etiket"],
                           "ek": c.get("etiket_ek"), "konum": c.get("etiket_konum", [0.5, 0.8])})

    # final çekimi + başlık yığını
    if final is None:
        raise ValueError("final çekimi yok")
    son_final = F + final_sure
    gorunur = son_final + kap.get("giris_sure", 0.6) + 0.05
    if kaynak_turu(final["kaynak"], taban) == "video":
        a = C.cekimler(coz_yol(final["kaynak"], taban))
        gerek = (gorunur - F) * float(final.get("hiz", 1.0))
        g, ok, kapasite = C.sigdir(a, float(final.get("giris", 0.0)), gerek)
        final["giris"] = g
        if not ok:  # final sahnesi kısa: yavaşlat (arka plan bulanıklaştığı için ağır çekim göze batmaz)
            final["hiz"] = round(max(0.4, kapasite / (gorunur - F)) * 0.995, 4)
            uyarilar.append(f"final sahnesi {kapasite:.2f} sn, {gorunur - F:.2f} sn gerekiyor → hız {final['hiz']}")
    kf = klip(final, F, son_final + kap_sure, stil, len(secilen), "final", taban=taban)
    kf["gorunur_son"] = round(gorunur, 4)
    kf["gecis"] = gecis_sec(stil, len(secilen), vurgu=bool(stil.get("gecisler", {}).get("vurgu")))
    klipler.append(kf)
    if satirlar:
        zamanlar = [round(F + z, 4) for z in zs_rel]
        arka = dict(by.get("arka", {}))
        arka_bas = F if "ilk_gecikme" in by else zamanlar[0] - arka.get("gecis", 0.5) * 0.6
        arka.update({"tip": "arka_efekt", "bas": round(arka_bas, 4), "son": round(gorunur, 4)})
        katman.append(arka)
        yy = {"tip": "yazi_yigin", "bas": zamanlar[0], "son": round(gorunur, 4), "satirlar": satirlar,
              "zamanlar": zamanlar, "konum": plan.get("baslik_konum", by.get("konum", [0.5, 0.3])),
              "boyut": plan.get("baslik_boyut", by.get("boyut", 150)), "cikis_sure": 0.0}
        for a_ in ("satir_araligi", "anim_sure", "baslangic_olcek", "geri_tepme", "parilti"):
            if a_ in by:
                yy[a_] = by[a_]
        katman.append(yy)
        sfx.ekle(zamanlar[0], sfx_stil.get("baslik_ilk"), -12, 3)
        for z in zamanlar[1:]:
            sfx.ekle(z, sfx_stil.get("baslik_satir"), -14, 2)
    if final.get("etiket"):
        katman.append({"tip": "etiket", "bas": round(F + 0.12, 3), "son": round(son_final - 0.04, 3), "metin": final["etiket"],
                       "ek": final.get("etiket_ek"), "konum": final.get("etiket_konum", [0.5, 0.8])})

    if plan.get("acilis_yazi") and klipler:
        k0 = klipler[0]
        katman.insert(0, {"tip": "yazi", "bas": 0.15, "son": round(max(k0["son"], 1.2) - 0.05, 3), "metin": plan["acilis_yazi"],
                          "rol": "govde", "konum": plan.get("acilis_konum", [0.5, 0.72]), "anim": "pop", "boyut": 74})

    kapanis = {"tip": "marka_karti", "bas": round(son_final, 4), "son": round(son_final + kap_sure, 4)}
    for a_ in ("varyant", "metin", "slogan", "satir", "hiz", "giris", "giris_sure", "logo", "merkez"):
        if a_ in kap:
            kapanis[a_] = kap[a_]
    katman.append(kapanis)
    sfx.ekle(son_final, sfx_stil.get("kapanis_once"), -16, 2)
    sfx.ekle(son_final, sfx_stil.get("kapanis"), -10, 2)

    kurgu["sure"] = round(son_final + kap_sure, 4)
    kurgu["klipler"] = klipler
    kurgu["katmanlar"] = katman
    m = muzik_alani(plan, stil)
    if m:
        kurgu["muzik"] = m
    kurgu["sfx"] = sfx.sonuc()
    kurgu["_ritim"] = {"bpm": round(60 / T, 2), "T": round(T, 4), "ilk_vurus": round(izg.t0, 4),
                       "kaynak": "müzik analizi" if analiz else "sanal ızgara (müzik yok)",
                       "cekim_secimi": "kesme optimizasyonu (DP)" if plan.get("cekim_havuzu") else "elle + sahneye sığdırma"}
    if uyarilar:
        kurgu["_uyarilar"] = uyarilar
    return kurgu
