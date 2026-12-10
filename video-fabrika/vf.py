#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Video Fabrika — komut satırı.

  python vf.py liste                                   konseptler, stiller, geçişler, hareketler, renkler, SFX
  python vf.py yeni <müşteri_klasörü>                  marka.json şablonu + kurgu/ klasörü
  python vf.py analiz <müşteri_klasörü>                medya envanteri + kontak sayfaları (kurgu/analiz/)
  python vf.py ritim <müzik>                           BPM, vuruşlar, güçlü vuruşlar, bölümler
  python vf.py taslak <plan.json>                      konsept + stil → kurgu.json (+ doğrulama)
  python vf.py onizle <kurgu.json> [--kareler 0,45,..] seçili kareler + kontak sayfası (yarım çözünürlük)
  python vf.py render <kurgu.json> [--olcek 0.5] [--ad Başlık] [--isci 6]   bitmiş MP4 + kalite raporu
"""
import argparse
import os
import re
import sys
import tempfile
import time
import uuid

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def cmd_liste(a):
    import glob
    import konseptler
    from motor import gecis, hareket, katmanlar, renk, sentez
    from motor.temel import oku_json
    print("KONSEPTLER:")
    for ad, m in konseptler.KONSEPTLER.items():
        print(f"  {ad:12s} {m.AD}")
    print("STİLLER:")
    for p in sorted(glob.glob(os.path.join(KOK, "stiller", "*.json"))):
        s = oku_json(p)
        print(f"  {os.path.splitext(os.path.basename(p))[0]:8s} {s.get('ad')}: {s.get('aciklama', '')[:110]}")
    print("GEÇİŞLER:   " + ", ".join(gecis.GECISLER))
    print("HAREKETLER: " + ", ".join(hareket.HAREKETLER))
    print("KATMANLAR:  " + ", ".join(katmanlar.KATMANLAR))
    print("RENKLER:    " + ", ".join(renk.RENKLER) + "  ·  LUT (renkler/): " + ", ".join(renk.luts()))
    print("SFX:        " + ", ".join(sentez.SFX_FUNCS))
    print("YEDEK MÜZİK (muzik.uret.stil): " + ", ".join(sentez.STYLES))


def cmd_yeni(a):
    from motor.temel import yaz_json
    k = os.path.abspath(a.klasor)
    os.makedirs(os.path.join(k, "kurgu"), exist_ok=True)
    m = os.path.join(k, "marka.json")
    if os.path.exists(m):
        print("marka.json zaten var:", m)
    else:
        yaz_json(m, {"ad": os.path.basename(k), "kisa_ad": "", "slogan": "",
                     "renkler": {"ana": "#c0161c", "ikincil": "#f5c518", "koyu": "#8e0e12", "acik": "#ffffff"},
                     "logo": "", "adres": "", "saatler": "", "telefon": "", "instagram": "", "web": "",
                     "sehir": "", "sektor": "",
                     "anlatim": {"ton": "", "hitap": "siz", "kisilik": [], "ornek_cumleler": [], "yasak": [], "cta": "",
                                 "anahtar_urunler": []},
                     "yazi": {}, "varsayilan": {"stil": "afis", "muzik": ""}})
        print("oluşturuldu:", m, "→ 'vf.py marka-al <site|logo> --hedef ...' ile doldur ya da elle yaz (bilinmeyeni boş bırak, uydurma)")


def cmd_analiz(a):
    from motor import medya
    k = os.path.abspath(a.klasor)
    hedef = os.path.join(k, "kurgu", "analiz")
    t0 = time.time()
    liste = medya.envanter(k, hedef, a.aralik)
    print(f"{len(liste)} dosya analiz edildi ({time.time()-t0:.0f} sn) → {hedef}")
    for b in liste:
        if b["tur"] == "video":
            ok = sum(1 for o in b["ornekler"] if o["keskinlik"] > 0.15 * max(1, max(x["keskinlik"] for x in b["ornekler"])))
            print(f"  VİDEO {b['goreli']}: {b['en']}x{b['boy']} {b['yon']}, {b['sure']:.1f} sn, {b['fps']:.0f} fps"
                  f"{', HDR' if b.get('hdr') else ''}{', sesli' if b.get('ses') else ''} · sahne kesmeleri: "
                  f"{', '.join(map(str, b['kesmeler'][:30])) or 'yok'}{' …' if len(b['kesmeler']) > 30 else ''}")
            print(f"        sayfa: {b['sayfa']}")
        elif b["tur"] == "foto":
            print(f"  FOTO  {b['goreli']}: {b['en']}x{b['boy']} {b['yon']}")
        elif b["tur"] == "ses":
            print(f"  SES   {b['goreli']}: {b['sure']:.1f} sn")
        else:
            print(f"  ATLA  {b.get('goreli')}: {b.get('uyari', '')}")
    if any(b["tur"] == "foto" for b in liste):
        print(f"  foto sayfası: {os.path.join(hedef, 'sayfa_fotolar.jpg')}")


def cmd_ritim(a):
    from motor import ritim
    from motor.temel import yaz_json
    r = ritim.analiz(os.path.abspath(a.muzik))
    print(ritim.ozet(r))
    if a.json:
        yaz_json(a.json, r)
        print("→", a.json)


def cmd_taslak(a):
    import konseptler
    from motor.kompozit import Kurgu
    from motor.temel import oku_json, yaz_json
    plan_yol = os.path.abspath(a.plan)
    plan = oku_json(plan_yol)
    taban = os.path.dirname(plan_yol)
    k = konseptler.getir(plan.get("konsept", "ritim")).uret(plan, taban, taban)
    cikti = a.cikti or os.path.join(taban, "kurgu.json")
    if os.path.exists(cikti) and not a.uzerine:
        eski = oku_json(cikti)
        if eski.get("_elle_duzenlendi"):
            sys.exit(f"{cikti} elle düzenlenmiş (_elle_duzenlendi). Üzerine yazmak için --uzerine ver.")
    yaz_json(cikti, k)
    K = Kurgu(cikti)
    r = k.get("_ritim", {})
    print(f"kurgu → {cikti}")
    print(f"  konsept {k.get('konsept')} · stil {k.get('stil')} · {K.sure:.2f} sn · {len(K.klipler)} klip · "
          f"{len(K.katmanlar)} katman · {len(k.get('sfx', []))} SFX · BPM {r.get('bpm')} ({r.get('kaynak')})")
    for kl in K.klipler:
        print(f"  {kl['_i']+1:2d}. {kl['bas']:6.2f}-{kl['son']:6.2f}  {kl.get('rol', ''):9s} "
              f"{os.path.basename(kl['kaynak'])}@{kl['giris']:.2f}  {kl['gecis']['tip']:11s} "
              f"{(kl.get('hareket') or {}).get('tip', '')}")
    for L in k.get("katmanlar", []):
        ozet = L.get("metin") or " / ".join(L.get("satirlar", [])) or L.get("varyant", "")
        print(f"     katman {L['tip']:11s} {L['bas']:6.2f}-{L['son']:6.2f}  {ozet}")
    u = K.dogrula()
    print("doğrulama: " + ("sorun yok" if not u else "\n  - " + "\n  - ".join(u)))


def _otomatik_kareler(K):
    fps = K.fps
    zs = []
    for kl in K.klipler:
        zs.append((kl["bas"] + kl["son"]) / 2)
    for L in K.d.get("katmanlar", []):
        zs.append(min(L["son"] - 0.05, L["bas"] + 0.6))
        if L["tip"] in ("yazi_yigin", "marka_karti"):
            zs.append(L["son"] - 0.1)
    for kl in K.klipler[1:]:
        g = kl["gecis"]
        if g["sure"] > 0:
            zs.append(kl["bas"])
    zs = sorted(set(round(z * fps) for z in zs if 0 <= z < K.sure))
    return zs


def cmd_onizle(a):
    from motor import kompozit
    from motor.kompozit import Kurgu
    from PIL import Image, ImageDraw
    from motor.medya import _font
    yol = os.path.abspath(a.kurgu)
    K = Kurgu(yol, a.olcek)
    # --kareler: kare numarası (120) ya da saniye (4.8 / 4.8s)
    nums = ([int(round(float(x.rstrip("s")) * K.fps)) if ("." in x or x.endswith("s")) else int(x) for x in a.kareler.split(",")]
            if a.kareler else _otomatik_kareler(K))
    klasor = os.path.join(os.path.dirname(yol), "onizleme")
    t0 = time.time()
    dosyalar = kompozit.kareler(yol, nums, klasor, a.olcek)
    # kontak sayfası
    ims = [Image.open(p) for p in dosyalar]
    w, h = 270, 480
    sutun = 6
    satir = (len(ims) + sutun - 1) // sutun
    S = Image.new("RGB", (sutun * w, satir * (h + 22)), "#111")
    d = ImageDraw.Draw(S)
    for i, (im, n) in enumerate(zip(ims, nums)):
        x, y = (i % sutun) * w, (i // sutun) * (h + 22)
        S.paste(im.resize((w, h)), (x, y))
        d.text((x + 4, y + h + 3), f"#{n}  {n / K.fps:.2f} sn", fill="#ffd400", font=_font(14))
    sayfa = os.path.join(klasor, "sayfa.jpg")
    S.save(sayfa, quality=86)
    print(f"{len(dosyalar)} kare ({time.time()-t0:.0f} sn) → {sayfa}")


def cmd_render(a):
    sys.path.insert(0, os.path.join(os.path.dirname(KOK), "fabrika"))
    from guvenlik import dosya_kilidi

    cikti = os.path.join(os.path.dirname(os.path.abspath(a.kurgu)), "cikti")
    os.makedirs(cikti, exist_ok=True)
    with dosya_kilidi(os.path.join(cikti, ".render.lock")):
        # Aynı kurgu kopyası doğrulama, motor işçileri ve çıktı kaydı için kullanılır.
        from motor.temel import oku_json, yaz_json

        dosya = os.path.abspath(a.kurgu)
        fd, anlik = tempfile.mkstemp(dir=os.path.dirname(dosya), prefix=".render-", suffix=".json")
        os.close(fd)
        try:
            yaz_json(anlik, oku_json(dosya))
            return _render(a, anlik)
        finally:
            os.remove(anlik)


def _render(a, yol):
    from motor import kalite, kompozit, ses
    from motor.kompozit import Kurgu
    from motor.temel import yaz_json
    K = Kurgu(yol, a.olcek)
    u = K.dogrula()
    if u:
        print("doğrulama uyarıları:\n  - " + "\n  - ".join(u))
    klasor = os.path.join(os.path.dirname(yol), "cikti")
    os.makedirs(klasor, exist_ok=True)
    ad = a.ad or K.d.get("ad") or os.path.basename(os.path.dirname(yol)) or "video"
    slug = re.sub(r"[^\w\-]+", "_", ad).strip("_")[:60] or "video"
    if a.olcek < 1:
        slug += f"_onizleme{int(a.olcek * 100)}"
    sessiz = os.path.join(klasor, "_goruntu.mp4")
    wav = os.path.join(klasor, "_mix.wav")
    hedef = os.path.join(klasor, slug + ".mp4")
    for not_ in ses.miks(K, wav, K.taban):
        print("  " + not_)
    print(f"render: {K.W}x{K.H} @ {K.fps:g} fps · {K.n_kare} kare · {K.sure:.2f} sn")
    if getattr(a, "motor", "vf") == "ec":  # EffectCraft: proje (.ecproj) cikti/ yanında kalır, ajan açıp geliştirebilir
        from motor import ec_motor
        if not ec_motor.ec_yolu():
            sys.exit("EffectCraft bulunamadı (araclar/craft/effectcraft-*/ ya da VF_EC ortam değişkeni)")
        r = ec_motor.render_video_ec(yol, sessiz, a.olcek, proje=os.path.join(klasor, slug + ".ecproj"))
    else:
        r = kompozit.render_video(yol, sessiz, a.olcek, a.isci, crf=a.crf, preset="veryfast" if a.olcek < 1 else "fast")
    print(f"  görüntü: {r['sn']:.0f} sn ({r['kare'] / max(1, r['sn']):.1f} kare/sn)")
    with tempfile.TemporaryDirectory(dir=klasor, prefix=".render-") as gecici:
        mp4 = os.path.join(gecici, "video.mp4")
        anlik = mp4 + ".kurgu.json"
        ses.master_ve_birlestir(sessiz, wav, mp4)
        st = os.stat(mp4)
        yaz_json(anlik, {**K.d, "_vf_taban": os.path.relpath(K.taban, klasor),
                         "_vf_cikti_imzasi": [st.st_size, st.st_mtime_ns]})
        os.replace(mp4, hedef)
        os.replace(anlik, hedef + ".kurgu.json")
    os.remove(sessiz)
    if not a.wav_tut:
        os.remove(wav)
    m, ozet = kalite.rapor(hedef, K, klasor)
    try:  # panelin canlı görünümü: iş bitti, çıktı burada
        import json as _json
        with open(os.path.join(klasor, ".ilerleme.json"), "w", encoding="utf-8") as f:
            _json.dump({"asama": "bitti", "yuzde": 100, "cikti": os.path.abspath(hedef), "zaman": time.time()}, f, ensure_ascii=False)
    except OSError:
        pass
    print(f"bitti → {hedef}")
    print("  " + ozet.replace("\n", "\n  "))
    print(f"  kontrol sayfaları: {os.path.join(klasor, 'qa_saniyeler.jpg')} , {os.path.join(klasor, 'qa_kesmeler.jpg')}")
    return hedef


def cmd_fontlar(a):
    """Font kataloğu sayfası: her font Türkçe örnek cümleyle; Türkçe harfi eksik olanlar işaretli."""
    from PIL import Image, ImageDraw
    from motor import yazi as Y
    from motor.temel import KOK, oku_json
    kat = oku_json(os.path.join(KOK, "fontlar", "katalog.json"))["fontlar"]
    if a.ara:
        kat = [f for f in kat if a.ara.lower() in (f["ad"] + f["tur"]).lower()]
    satir_h, en = 92, 1500
    im = Image.new("RGB", (en, 60 + satir_h * len(kat)), "#141414")
    d = ImageDraw.Draw(im)
    etiket = {"aile": ["Inter"], "agirlik": 500}
    d.text((20, 16), f"video-fabrika font kataloğu · {len(kat)} font · kırmızı = Türkçe harf eksik (otomatik atlanır)",
           fill="#ffd400", font=Y.font(etiket, 22)[0])
    for i, f in enumerate(kat):
        y = 60 + i * satir_h
        d.text((20, y + 8), f["ad"], fill="#fff" if f["turkce"] else "#ff5a4a", font=Y.font(etiket, 20)[0])
        d.text((20, y + 36), f["tur"] + (" · değişken" if f["degisken"] else ""), fill="#888", font=Y.font(etiket, 16)[0])
        ornek = a.metin or "ÖRNEK LOKANTA · İzmir'in köftesi, ığüşöç"
        sp = Y.sprite(ornek, {"aile": [f["ad"]], "agirlik": 800, "renk": "#ffffff"}, 54)
        im.paste(sp, (440 - 6, y + 14 - sp.info.get("ust", 0)), sp)
        d.line((0, y + satir_h - 1, en, y + satir_h - 1), fill="#2a2a2a")
    cikti = a.cikti or os.path.join(KOK, "fontlar", "katalog.jpg")
    im.save(cikti, quality=88)
    print(f"{len(kat)} font → {cikti}")


def cmd_marka_al(a):
    """Web sitesi klasörü / logo / video → müşteri klasöründeki marka.json (renk, font, logo, iletişim, metinler)."""
    from motor import marka as MK
    m, yol = MK.al(a.kaynak, a.hedef, a.uzerine)
    print(f"marka → {yol}")
    print("  renkler:", m.get("renkler"))
    for alan in ("logo", "telefon", "adres", "saatler", "instagram", "web"):
        if m.get(alan):
            print(f"  {alan}: {m[alan]}")
    o = m.get("_oneriler", {})
    if o.get("web_fontlari"):
        print("  web fontları:", ", ".join(o["web_fontlari"]))
    print("  sonraki adım: 'anlatim' (ton, hitap, örnek cümleler, yasak kelimeler, CTA) alanını doldur.")


def cmd_stok(a):
    """Stok görüntü ara (Commons / Pexels / Pixabay); --indir ile seçilenleri künyesiyle indir."""
    from motor import stok as ST
    r = ST.ara(a.sorgu, a.tur, a.adet, a.kaynak.split(","))
    for i, x in enumerate(r, 1):
        print(f"{i:3d}. [{x['kaynak']}] {x['tur']:5s} {x.get('en')}x{x.get('boy')}  {x.get('lisans', '')[:22]:22s} {x['ad'][:70]}")
    if not a.indir:
        print("indirmek için: --indir --hedef <klasör> [--sec 1,3,5]")
        return
    if not a.hedef:
        raise SystemExit("--hedef gerekli")
    sec = [r[int(i) - 1] for i in a.sec.split(",")] if a.sec else r
    for x in ST.indir(sec, a.hedef):
        yol = os.path.join(a.hedef, x["dosya"])
        if x["tur"] == "video":
            yol = ST.video_mp4e(yol)
        print("  indirildi:", yol)
    print("künyeler:", os.path.join(a.hedef, "KAYNAKLAR.md"))


def _tr_buyuk(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def _muzik_bul(a, marka, musteri):
    from motor.medya import tara, tur_bul
    from motor.temel import coz_yol
    if a.muzik:
        return os.path.abspath(a.muzik)
    m = (marka.get("varsayilan") or {}).get("muzik")
    if m and os.path.exists(coz_yol(m, musteri)):
        return coz_yol(m, musteri)
    for kok in (os.path.join(musteri, "muzik"), musteri):
        if os.path.isdir(kok):
            for f in tara(kok):
                if tur_bul(f) == "ses":
                    return f
    return None


def _gorseller(musteri, marka):
    """marka.json 'gorseller' manifesti (müşteri klasörüne göre) → [{dosya(mutlak), rol, urun, odak, ...}] (kullan:false hariç)"""
    from motor.temel import oku_json
    m = marka.get("gorseller")
    if not m:
        return []
    yol = os.path.join(musteri, m) if isinstance(m, str) else None
    liste = oku_json(yol).get("gorseller", []) if yol and os.path.exists(yol) else (m if isinstance(m, list) else [])
    taban = os.path.dirname(yol) if yol else musteri
    out = []
    for g in liste:
        if g.get("kullan") is False:
            continue
        f = os.path.join(taban, g["dosya"])
        if os.path.exists(f):
            out.append(dict(g, dosya=os.path.abspath(f)))
    return out


def _ad_norm(s):
    return re.sub(r"[\W_]+", "", os.path.splitext(os.path.basename(s))[0].lower())


def _sehir_paketi(kod):
    from motor.temel import oku_json
    kod = re.sub(r"[^a-z0-9]+", "", (kod or "").lower().translate(str.maketrans("çğıöşüâî", "cgiosuai")))
    yol = os.path.join(KOK, "sehirler", f"{kod}.json")
    if not os.path.exists(yol):
        var = ", ".join(os.path.splitext(f)[0] for f in os.listdir(os.path.join(KOK, "sehirler")) if f.endswith(".json"))
        sys.exit(f"şehir paketi yok: sehirler/{kod}.json (var olanlar: {var}). ornek.json'u kopyalayıp doldur.")
    p = oku_json(yol)
    p["_kod"] = kod
    return p


def _sehir_stok(musteri, paket, indir=False):
    """Şehir paketinin stok listesi → müşteri/stok/<şehir>/ içindeki dosyalar (listedeki sırayla). Eksikler indir=True ise
    Commons'tan künyesiyle indirilir; webm → mp4."""
    from motor import stok as ST
    from motor.medya import tara, tur_bul
    st = paket.get("stok", {})
    hedef = os.path.normpath(os.path.join(musteri, st.get("klasor", f"stok/{paket['_kod']}")))
    def mevcut():
        d = {}
        for f in (tara(hedef) if os.path.isdir(hedef) else []):
            if tur_bul(f) in ("video", "foto"):
                n = _ad_norm(f)
                if n not in d or f.lower().endswith(".mp4"):
                    d[n] = f
        return d
    var = mevcut()
    eksik = [e for e in st.get("liste", []) if _ad_norm(e["ad"]) not in var]
    if eksik and indir:
        print(f"  stok: {len(eksik)} görsel Commons'tan indiriliyor → {hedef}")
        for e in eksik:
            try:
                r = ST.ara(e["sorgu"], "hepsi", 30, ["commons"])
                x = next((x for x in r if _ad_norm(x["ad"]) == _ad_norm(e["ad"])), None)
                if not x:
                    print(f"    bulunamadı: {e['ad']}")
                    continue
                for y in ST.indir([x], hedef):
                    if y["tur"] == "video":
                        ST.video_mp4e(os.path.join(hedef, y["dosya"]))
            except Exception as ex:
                print(f"    indirilemedi: {e['ad']} ({ex})")
        var = mevcut()
        eksik = [e for e in st.get("liste", []) if _ad_norm(e["ad"]) not in var]
    sira = [var[_ad_norm(e["ad"])] for e in st.get("liste", []) if _ad_norm(e["ad"]) in var]
    sira += [f for n, f in sorted(var.items()) if f not in sira and n not in {_ad_norm(e["ad"]) for e in st.get("yedek", [])}]
    return sira, eksik, hedef


def _gorsel_cekim(g, rel, etiket=True):
    c = {"kaynak": rel(g["dosya"]), "odak": g.get("odak", [0.5, 0.5])}
    if etiket and g.get("urun"):
        c["etiket"] = g["urun"]
    return c


def _gorsel_sirasi(gorseller, v=0):
    """mekân açılışı (acilis) önce, sonra ürünler (seri varyantına göre döndürülür), aralara insan/mekân"""
    ac = [g for g in gorseller if g.get("acilis")]
    ur = [g for g in gorseller if g.get("rol") == "urun" and not g.get("acilis")]
    insan = [g for g in gorseller if g.get("rol") == "insan"]
    yer = [g for g in gorseller if g.get("rol") in ("mekan", "atmosfer") and not g.get("acilis")]
    if ur:
        k = (v * 3) % len(ur)
        ur = ur[k:] + ur[:k]
    insan = insan[v % len(insan):] + insan[:v % len(insan)] if insan else []
    yer = yer[v % len(yer):] + yer[:v % len(yer)] if yer else []
    ins = [g for ikili in zip(insan, yer) for g in ikili] + insan[len(yer):] + yer[len(insan):]  # insan / mekân dönüşümlü
    out = list(ac)
    for i, g in enumerate(ur):
        out.append(g)
        if i % 2 == 1 and ins:
            out.append(ins.pop(0))
    return out + ins


def _sehir_plani(a, ek, plan, marka, musteri, videolar, gorseller, cek, rel):
    """'X'te ne …?' şehir kancası: kanca + şehir montajı (stok) + dönüş + mekân (çekimler ya da marka görselleri) + kapanış"""
    sv = marka.get("sehir_videosu") or {}
    paket = _sehir_paketi(getattr(a, "sehir", None) or marka.get("sehir_kodu") or marka.get("sehir"))
    v = int(ek.get("sahne_sirasi") or 0)
    sektor = (marka.get("sektor") or "").split()[0].lower() if marka.get("sektor") else "genel"
    kancalar = sv.get("kancalar") or []
    kanca = getattr(a, "kanca", None) or (kancalar[v % len(kancalar)] if kancalar else sv.get("kanca")) \
        or paket["kancalar"].get(sektor) or paket["kancalar"]["genel"]
    if getattr(a, "cumleler", None):
        cumleler = [c.strip() for c in a.cumleler.split("|") if c.strip()]
    else:
        cumleler = []
        for tur in sv.get("cumle_turleri") or ["tarih", "lezzet", "genel"]:
            havuz = paket.get("cumleler", {}).get(tur) or []
            if havuz:
                cumleler.append(havuz[v % len(havuz)])
    sehir_kay, eksik, hedef = _sehir_stok(musteri, paket, getattr(a, "stok_indir", False))
    if not sehir_kay:
        sys.exit(f"şehir görüntüsü yok: {hedef}\n'vf.py yap … --stok-indir' ile {paket['ad']} paketindeki "
                 f"{len(paket.get('stok', {}).get('liste', []))} görsel Commons'tan (serbest lisans, künyeli) indirilir")
    if eksik:
        print(f"  not: şehir paketinden {len(eksik)} görsel eksik (--stok-indir ile tamamlanır)")
    # şehir bölümü kısa ve vuruşlu: en çok cümle sayısı × 2 + 2 görüntü
    sehir_kay = sehir_kay[:max(5, 2 * len(cumleler) + 3)]
    satirlar = [s.strip() for s in a.baslik.split("|") if s.strip()] if a.baslik else None
    plan["kanca"] = kanca
    plan["sehir"] = {"kaynaklar": [rel(x) for x in sehir_kay], "cumleler": cumleler, "vurus": sv.get("vurus", 2)}
    plan["donus"] = satirlar or sv.get("donus") or [x for x in (marka.get("slogan"), (marka.get("kisa_ad") or marka.get("ad", "")) + "!") if x]
    mekan = {"cumleler": list(sv.get("mekan_cumleleri") or [])}
    if videolar:
        kay = [rel(x) for x in videolar] if a.haric else [rel(c) for c in cek]
        mekan["cekim_havuzu"] = {"kaynaklar": kay}
        if ek.get("kullanilan"):
            mekan["cekim_havuzu"]["kullanilan"] = ek["kullanilan"]
    else:
        mekan["cekimler"] = [_gorsel_cekim(g, rel, sv.get("etiket", True)) for g in _gorsel_sirasi(gorseller, v)]
    plan["mekan"] = mekan
    ses = getattr(a, "ses", False) and (marka.get("seslendirme") or (marka.get("varsayilan") or {}).get("seslendirme"))
    if ses:
        plan["seslendirme"] = ses


def _vitrin_plani(a, ek, plan, marka, videolar, gorseller, rel):
    """Ürün / hizmet vitrini: açılış (mekân) + ürünler (ad etiketiyle) + atmosfer + bilgi kartı + kapanış.
    Kaynak: marka görselleri (gorseller.json: urun adı olanlar ürün). --urunler 'A,B,C' ile seçilir/sıralanır."""
    v = int(ek.get("sahne_sirasi") or 0)
    sira = _gorsel_sirasi(gorseller, v)
    ac = next((g for g in sira if g.get("acilis")), None) or next((g for g in sira if g.get("rol") in ("mekan", "atmosfer")), None)
    urun_g = [g for g in sira if g.get("urun")]
    if getattr(a, "urunler", None):
        istek = [x.strip().lower() for x in a.urunler.split(",") if x.strip()]
        urun_g = sorted([g for g in urun_g if any(i in g["urun"].lower() for i in istek)],
                        key=lambda g: next(j for j, i in enumerate(istek) if i in g["urun"].lower()))
    n = max(3, min(len(urun_g), int((a.sure - 9) // 2.6)))
    urun_g = urun_g[:n]
    atm = [g for g in sira if not g.get("urun") and g is not ac and g.get("rol") in ("insan", "mekan", "atmosfer")]
    if not urun_g:
        sys.exit("vitrin için ürün görseli yok: gorseller.json'da 'urun' adı olan görsel ekle")
    satirlar = [s.strip() for s in a.baslik.split("|") if s.strip()] if a.baslik else None
    vt = marka.get("vitrin") or {}  # markaya özel: {"baslik": "Örnek Klinik ile tanışın", "alt": "Hizmetlerimiz", "konum": [x, y]}
    if ac:
        plan["acilis"] = dict(_gorsel_cekim(ac, rel, False),
                              baslik=" ".join(satirlar) if satirlar else vt.get("baslik") or marka.get("kisa_ad") or marka.get("ad", ""),
                              alt=vt.get("alt") or " · ".join(x for x in (marka.get("slogan"), marka.get("sehir")) if x))
        for k_ in ("konum", "boyut"):
            if vt.get(k_):
                plan["acilis"][k_] = vt[k_]
    bilgi = next((g for g in gorseller if g.get("bilgi")), None)         or next((g for g in atm[::-1] if g.get("rol") == "mekan"), None) or ac
    atm = [g for g in atm if g is not bilgi]
    plan["urunler"] = [{"ad": g["urun"], "cekimler": [_gorsel_cekim(g, rel, False)]} for g in urun_g]
    plan["atmosfer"] = [_gorsel_cekim(g, rel, False) for g in atm[:max(0, len(urun_g) // 2 - 1)]]
    if bilgi:
        plan["bilgi"] = dict(_gorsel_cekim(bilgi, rel, False), baslik=(marka.get("anlatim") or {}).get("bilgi_basligi", "Bizi ziyaret edin"))


def cmd_yap(a, ek=None):
    """Tek komut: müşteri klasörü + çekim klasörü + birkaç cevap → plan.json → kurgu.json → bitmiş MP4.
    Skill önce soruları sorar (konsept, stil, süre, başlık, müzik), sonra bunu çağırır.
    ek (seri üretim): {"slug_ek", "kullanilan": [[dosya, giris]], "muzik_giris"} → (kurgu_yol, kurgu, mp4)"""
    ek = ek or {}
    import konseptler
    from motor import vekil
    from motor.kompozit import Kurgu
    from motor.medya import tara, tur_bul
    from motor.temel import oku_json, yaz_json
    t0 = time.time()
    musteri = os.path.abspath(a.musteri)
    mj = os.path.join(musteri, "marka.json")
    if not os.path.exists(mj):
        sys.exit(f"marka.json yok: önce 'vf.py yeni {musteri}' ya da 'vf.py marka-al <site> --hedef {musteri}'")
    marka = oku_json(mj)
    vars_ = marka.get("varsayilan") or {}
    a.konsept = {"sehir_kanca": "sehir"}.get(a.konsept, a.konsept) or vars_.get("konsept") or "ritim"
    if getattr(a, "sure", None) is None:
        a.sure = {"ritim": 20, "sehir": 28, "vitrin": 26}.get(a.konsept, 20)
    cek = [os.path.abspath(c) for c in (a.cekimler or [musteri])]
    videolar = [f for k in cek for f in (tara(k) if os.path.isdir(k) else [k]) if tur_bul(f) == "video"]
    videolar = [v for v in videolar if os.path.basename(v).lower() not in {os.path.basename(x).lower() for x in a.haric or []}]
    gorseller = _gorseller(musteri, marka)
    if not videolar and (a.konsept == "ritim" or not gorseller):
        sys.exit("çekim bulunamadı: --cekimler <klasör> ver (telefon videoları)"
                 + ("" if a.konsept == "ritim" else " ya da marka.json 'gorseller' manifestine fotoğraf ekle"))
    muzik = _muzik_bul(a, marka, musteri)
    if not muzik:
        sys.exit("müzik yok: --muzik <dosya> ver ya da müşteri klasörüne muzik/ altına bir mp3 koy"
                 + (f" (tarif: {vars_['muzik_tarifi']})" if vars_.get("muzik_tarifi") else ""))
    print(f"[1/4] {len(videolar)} video, {len(gorseller)} görsel, müzik: {os.path.basename(muzik)}"
          + (" — vekiller hazırlanıyor (ilk sefer birkaç dk)" if videolar else ""))
    if videolar:
        vekil.hepsini_uret(videolar, isci=a.isci or 6)

    stil = a.stil or vars_.get("stil") or "afis"
    ad = a.ad or f"{marka.get('ad', 'Video')} - {a.konsept}"
    parti = ek.get("parti") or uuid.uuid4().hex[:8]
    slug = re.sub(r"[^\w\-]+", "_", f"{a.konsept}_{stil}_{time.strftime('%m%d_%H%M%S')}_{parti}{ek.get('slug_ek', '')}").strip("_")
    klasor = os.path.join(musteri, "kurgu", slug)
    rel = lambda p: os.path.relpath(p, klasor).replace("\\", "/") if os.path.splitdrive(p)[0] == os.path.splitdrive(klasor)[0] else p.replace("\\", "/")
    if a.baslik:
        satirlar = [s.strip() for s in a.baslik.split("|") if s.strip()]
    else:
        sl = marka.get("slogan") or marka.get("ad", "")
        satirlar = _tr_buyuk(sl).split()[:4] if len(sl.split()) <= 4 else [_tr_buyuk(marka.get("ad", ""))]
    plan = {"ad": ad, "konsept": a.konsept, "stil": stil, "marka": rel(mj),
            "muzik": {"dosya": rel(muzik), "giris": ek.get("muzik_giris", a.muzik_giris)}, "sure": a.sure}
    if a.konsept == "ritim":
        plan["baslik"] = satirlar
        # klasör olduğu gibi verilir (katalog klasör bazında); --haric varsa tek tek dosya listesi
        kay = [rel(v) for v in videolar] if a.haric else [rel(c) for c in cek]
        plan["cekim_havuzu"] = {"kaynaklar": kay}
        if ek.get("kullanilan"):
            plan["cekim_havuzu"]["kullanilan"] = ek["kullanilan"]
        if ek.get("sahne_sirasi"):
            plan["cekim_havuzu"]["sahne_sirasi"] = ek["sahne_sirasi"]
        if ek.get("kanca") is False:
            plan["cekim_havuzu"]["kanca"] = False
        if ek.get("kanca_haric"):
            plan["cekim_havuzu"]["kanca_haric"] = list(ek["kanca_haric"])
        odak = ek.get("odak") or getattr(a, "odak", None)
        if odak:
            plan["cekim_havuzu"]["odak"] = odak
        if getattr(a, "urun_etiketi", False):
            plan["cekim_havuzu"]["urun_etiketi"] = True
        if a.final:
            plan["cekimler"] = [{"kaynak": rel(os.path.abspath(a.final)), "rol": "final", "giris": a.final_giris}]
    elif a.konsept == "sehir":
        plan["konsept"] = "sehir_kanca"
        _sehir_plani(a, ek, plan, marka, musteri, videolar, gorseller, cek, rel)
    elif a.konsept == "vitrin":
        _vitrin_plani(a, ek, plan, marka, videolar, gorseller, rel)
    else:
        sys.exit(f"'yap' şu konseptleri tam otomatik kurar: ritim, sehir, vitrin; '{a.konsept}' için plan.json'u skill yazar "
                 f"(ornekler/ klasörüne bak) ve 'taslak' + 'render' çağrılır.")
    if a.renk:
        plan["renk"] = a.renk
    if marka.get("kapanis"):  # markaya özel kapanış ayarı (ör. logo sloganı zaten taşıyorsa "slogan": "")
        plan["kapanis"] = dict(marka["kapanis"], **plan.get("kapanis", {}))
    os.makedirs(klasor, exist_ok=True)
    plan_yol = os.path.join(klasor, "plan.json")
    yaz_json(plan_yol, plan)
    print(f"[2/4] plan → {plan_yol}")
    k = konseptler.getir(plan["konsept"]).uret(plan, klasor, klasor)
    kurgu_yol = os.path.join(klasor, "kurgu.json")
    yaz_json(kurgu_yol, k)
    K = Kurgu(kurgu_yol)
    u = K.dogrula()
    print(f"[3/4] kurgu: {K.sure:.1f} sn · {len(K.klipler)} klip · {len(K.katmanlar)} katman"
          + ("" if not u else " · uyarılar:\n  - " + "\n  - ".join(u)))
    for n in k.get("_uyarilar", []):
        print("  not:", n)
    ozet_yaz(kurgu_yol, k)
    if getattr(a, "sadece_taslak", False):
        print(ozet_metni(k, kurgu_yol))
        print(f"[4/4] render atlandı (--sadece-taslak) · sonra: vf.py render {kurgu_yol}")
        return kurgu_yol, k, None
    a2 = argparse.Namespace(kurgu=kurgu_yol, olcek=a.olcek, ad=ad, isci=a.isci, crf=18, wav_tut=False)
    print("[4/4] render")
    mp4 = cmd_render(a2)
    print(f"toplam {time.time() - t0:.0f} sn")
    return kurgu_yol, k, mp4


def _seri_odaklari(a):
    """--odaklar: 'yok' → [], liste → o sıra, 'oto' → ilk çekim klasörünün kataloğundan (odaklar ya da malzemesi bol konular)"""
    o = (getattr(a, "odaklar", "oto") or "oto").strip()
    if o == "yok":
        return []
    if o != "oto":
        return [x.strip() for x in o.split(",") if x.strip()]
    from motor import katalog as KT
    for c in a.cekimler or [a.musteri]:
        kat = KT.yukle(os.path.abspath(c)) if os.path.isdir(c) else None
        if kat:
            return KT.odak_listesi(kat)
    return []


def _odak_basligi(a, odak):
    from motor import katalog as KT
    for c in a.cekimler or [a.musteri]:
        kat = KT.yukle(os.path.abspath(c)) if os.path.isdir(c) else None
        if kat and (kat.get("odaklar") or {}).get(odak, {}).get("baslik_onerisi"):
            return kat["odaklar"][odak]["baslik_onerisi"]
    return None


def ozet_metni(k, kurgu_yol=None):
    """Kurgu özeti: her plan → zaman, süre, dosya, kaynak aralığı, hız, katalogdaki an (ne/tür/güç)"""
    from motor import katalog as KT
    from motor.temel import coz_yol
    taban = os.path.dirname(os.path.abspath(kurgu_yol)) if kurgu_yol else KOK
    sat = [f"{'zaman':>6} {'süre':>5}  {'dosya':<14} {'kaynak':>13}  {'hız':>5}  an"]
    etk = [(L["bas"], L.get("metin")) for L in k.get("katmanlar", []) if L.get("tip") == "etiket"]
    for c in k.get("klipler", []):
        c = dict(c, etiket=c.get("etiket") or next((m for b_, m in etk if c["bas"] <= b_ < c["son"]), None))
        y = coz_yol(c["kaynak"], taban)
        kb, _ = KT.dosya_bilgisi(y)
        g = float(c.get("giris", 0)); h = float(c.get("hiz", 1)); s_ = c["son"] - c["bas"]
        orta = g + min(s_ * h / 2, 1.0)
        an = next((a for a in kb.get("anlar", []) if a["bas"] <= orta < a["son"]), None)
        an_s = f"{an['tur']}/{an['plan']}/{an['guc']} {an['ne']}" if an else (kb.get("aciklama") or "-")
        sat.append(f"{c['bas']:6.2f} {s_:5.2f}  {os.path.basename(y):<14} {g:6.2f}-{g + s_ * h:6.2f}  x{h:4.2f}  "
                   f"[{KT.konu_of(kb) or '-'}] {an_s}" + (f"  «{c['etiket']}»" if c.get("etiket") else ""))
    return "\n".join(sat)


def ozet_yaz(kurgu_yol, k):
    with open(os.path.join(os.path.dirname(kurgu_yol), "ozet.txt"), "w", encoding="utf-8") as f:
        f.write(ozet_metni(k, kurgu_yol) + "\n")


def cmd_ozet(a):
    from motor.temel import oku_json
    print(ozet_metni(oku_json(a.kurgu), a.kurgu))


def cmd_odak(a):
    from motor import katalog as KT
    yol, r = KT.odak_raporu_yaz(a.klasor)
    with open(yol, encoding="utf-8") as f:
        print(f.read())
    print(f"→ {yol}")


def cmd_seri(a):
    """Seri üretim: aynı müşteri + çekimlerden N farklı video. Her video öncekilerde kullanılan anları cezalandırır
    (farklı çekimler), başlık/stil/müzik listeleri döner, müzik her videoda şarkının farklı yoğun bölümünden başlar."""
    from motor import ritim
    t0 = time.time()
    basliklar = [b for b in (a.basliklar or "").split(";") if b.strip()] or [None]
    stiller = [x for x in (a.stiller or "").split(",") if x] or [a.stil]
    muzikler = a.muzikler or [a.muzik]
    kullanilan, sonuc, kancalar = [], [], []
    parti = uuid.uuid4().hex[:8]
    odaklar = _seri_odaklari(a)
    if odaklar:
        print(f"odak sırası: {', '.join(odaklar)}  (her video bir odak; 'vf.py odak <klasör>' raporu)")
    for i in range(a.adet):
        a1 = argparse.Namespace(**vars(a))
        a1.baslik = basliklar[i % len(basliklar)]
        a1.stil = stiller[i % len(stiller)]
        a1.muzik = muzikler[i % len(muzikler)]
        mg = a.muzik_giris
        if a1.muzik and not a.sabit_muzik:  # şarkının i. yoğun bölümü (aynı şarkı tekrar edince farklı yer)
            r = ritim.analiz(os.path.abspath(a1.muzik))
            yog = [b["bas"] for b in r.get("bolumler", []) if b["tur"] == "yogun" and r["sure"] - b["bas"] > (a.sure or 28) + 2]
            sira = i // len(muzikler)
            if yog and sira > 0:
                mg = round(yog[(sira - 1) % len(yog)], 3)
        a1.ad = f"{a.ad or 'Video'} {i + 1:02d}"
        a1.odak = odaklar[i % len(odaklar)] if odaklar else None
        if a1.baslik is None and a1.odak:  # başlık verilmediyse odağın katalogdaki başlık önerisi
            a1.baslik = _odak_basligi(a, a1.odak)
        print()
        print(f"=== {i + 1}/{a.adet} · odak {a1.odak or '-'} · stil {a1.stil} · başlık {a1.baslik} · "
              f"müzik {os.path.basename(a1.muzik or '-')}@{mg}")
        # açılış çeşitliliği: 1., 3., 4. … video en güçlü anla (kanca) açılır, 2., 5. … video referans kurgudaki gibi
        # mekânı kuran planla (dış cephe) açılır; önceki videoların kanca dosyaları tekrar kanca olmaz
        kyol, k, mp4 = cmd_yap(a1, {"slug_ek": f"_s{i + 1:02d}", "parti": parti, "kullanilan": kullanilan, "muzik_giris": mg,
                                     "sahne_sirasi": i, "kanca": i % 3 != 1, "kanca_haric": kancalar, "odak": a1.odak})
        kl_ = [kl for kl in k.get("klipler", []) if kl.get("tur", "video") != "foto"]
        if kl_ and i % 3 != 1:
            kancalar.append(os.path.basename(kl_[0]["kaynak"]))
        for kl in k.get("klipler", []):
            g0 = float(kl.get("giris", 0))
            g1 = g0 + (kl["son"] - kl["bas"]) * float(kl.get("hiz", 1.0))
            kullanilan.append([os.path.basename(kl["kaynak"]), round(g0, 2), round(g1, 2)])
        sonuc.append(mp4 or kyol)
    print()
    print(f"SERİ BİTTİ: {len(sonuc)} video, {time.time() - t0:.0f} sn")
    for m in sonuc:
        print("  ", m)


def cmd_anlar(a):
    """Her video için zaman damgalı an sayfası → <klasör>/.vf_onbellek/anlar/<ad>.jpg (Claude bakıp kataloğa "anlar" yazar)."""
    from concurrent.futures import ThreadPoolExecutor
    from motor import katalog as KT
    from motor.medya import tara, tur_bul
    kl = os.path.abspath(a.klasor)
    vids = [f for f in tara(kl) if tur_bul(f) == "video" and os.path.dirname(f) == kl]
    if a.dosyalar:
        istek = {os.path.splitext(d)[0].lower() for d in a.dosyalar}
        vids = [v for v in vids if os.path.splitext(os.path.basename(v))[0].lower() in istek]
    with ThreadPoolExecutor(max_workers=6) as ex:
        for y in ex.map(KT.anlar_sayfasi, vids):
            print(y)
    print(f"{len(vids)} sayfa → {KT.anlar_klasoru(kl)}  ·  bak ve vf_katalog.json'da dosyalara 'anlar' yaz")


def cmd_katalog(a):
    """Çekim kataloğu: vekiller + otomatik sahne gruplama → <klasör>/vf_katalog.json + vf_katalog.jpg (Claude etiketler)."""
    from motor import katalog as KT
    from motor import vekil
    from motor.medya import tara, tur_bul
    k = os.path.abspath(a.klasor)
    vekil.hepsini_uret([f for f in tara(k) if tur_bul(f) == "video" and os.path.dirname(f) == k], isci=a.isci or 6)
    j, sayfa = KT.olustur(k, a.esik)
    if a.capcut:
        n = KT.capcut_ice_al(k, a.capcut)
        print(f"CapCut kurgusundan {n} dosyanın kullanılan aralıkları alındı (onayli + sonrası haric)")
    kat = __import__("motor.temel", fromlist=["oku_json"]).oku_json(j)
    sahneler = {}
    for ad, x in kat["dosyalar"].items():
        sahneler.setdefault(x.get("sahne"), []).append(ad)
    print(f"katalog → {j}")
    print(f"sayfa   → {sayfa}")
    for s_, ads in sahneler.items():
        print(f"  {s_:24s} {', '.join(ads)}")
    print("sonraki adım: sayfaya bak, her dosyaya anlamlı 'sahne' adı (aynı mekân = aynı ad), 'aciklama', 'kalite' (0-5), "
          "gerekirse 'haric' ve 'hikaye' sırası yaz.")


def cmd_renk_ogren(a):
    """CapCut taslağı + o taslağın dışa aktarılmış videosu → renkler/<ad>.cube (kullanıcının görünümü)."""
    from motor import renk_ogren as RO
    yol, rap = RO.ogren(a.taslak, os.path.abspath(a.video), a.ad, os.path.join(KOK, "renkler"))
    print(f"LUT → {yol}")
    print(f"  {rap.get('segment')} klipten {rap.get('piksel')} renk örneği · hata (0-255): öğrenmeden "
          f"{rap.get('kimlik_hata')} → LUT ile {rap.get('test_hata')} (eğitimde görülmemiş kliplerde)")
    print(f"  kullanım: stil/plan'da \"renk\": \"{a.ad}\"  (kısmi: \"{a.ad}@0.7\")")


def cmd_indir(a):
    from motor import stok as ST
    ST.url_indir(a.url, a.hedef)


def main():
    p = argparse.ArgumentParser(prog="vf", description="Video Fabrika")
    s = p.add_subparsers(dest="komut", required=True)
    s.add_parser("liste").set_defaults(f=cmd_liste)
    x = s.add_parser("stok"); x.add_argument("sorgu"); x.add_argument("--tur", default="hepsi", choices=["video", "foto", "hepsi"])
    x.add_argument("--adet", type=int, default=12); x.add_argument("--kaynak", default="commons,pexels,pixabay")
    x.add_argument("--indir", action="store_true"); x.add_argument("--hedef"); x.add_argument("--sec"); x.set_defaults(f=cmd_stok)
    x = s.add_parser("yap", help="tek komut: müşteri + çekimler → bitmiş video")
    x.add_argument("musteri"); x.add_argument("--cekimler", nargs="+")
    x.add_argument("--konsept", help="ritim | sehir (X'te ne …? şehir kancası) | vitrin (ürün/hizmet vitrini); boşsa marka varsayılanı")
    x.add_argument("--stil"); x.add_argument("--sure", type=float, help="sn (varsayılan: ritim 20, sehir 28, vitrin 26)")
    x.add_argument("--baslik", help="'BİR|ŞEHİR|EFSANESİ' (sehir: dönüş satırları, vitrin: açılış başlığı)")
    x.add_argument("--sehir", help="sehir: şehir paketi (sehirler/<kod>.json); boşsa marka.json sehir_kodu")
    x.add_argument("--kanca", help="sehir: kanca sorusu (boşsa marka/şehir paketinden)")
    x.add_argument("--cumleler", help="sehir: şehir cümleleri 'A|B|C' (boşsa şehir paketinden)")
    x.add_argument("--stok-indir", dest="stok_indir", action="store_true", help="sehir: eksik şehir görsellerini Commons'tan indir")
    x.add_argument("--urunler", help="vitrin: 'Dana Antrikot,Kuzu Pirzola' (gorseller.json ürün adlarından)")
    x.add_argument("--ses", action="store_true", help="sehir: marka.json 'seslendirme' ayarıyla seslendir")
    x.add_argument("--muzik"); x.add_argument("--muzik-giris", dest="muzik_giris", type=float, default=0.0)
    x.add_argument("--final"); x.add_argument("--final-giris", dest="final_giris", type=float, default=0.0)
    x.add_argument("--haric", nargs="+"); x.add_argument("--renk"); x.add_argument("--ad")
    x.add_argument("--olcek", type=float, default=1.0); x.add_argument("--isci", type=int)
    x.add_argument("--odak", help="videonun odağı: katalog 'odaklar' adı ya da konu (bufe, corba…)")
    x.add_argument("--urun-etiketi", dest="urun_etiketi", action="store_true", help="anlardaki 'urun' adlarını ekrana yaz")
    x.add_argument("--sadece-taslak", dest="sadece_taslak", action="store_true", help="render etme: plan + kurgu + özet")
    x.set_defaults(f=cmd_yap)
    x = s.add_parser("seri", help="seri üretim: N farklı video")
    x.add_argument("musteri"); x.add_argument("--adet", type=int, default=3); x.add_argument("--cekimler", nargs="+")
    x.add_argument("--konsept"); x.add_argument("--stil"); x.add_argument("--stiller", help="afis,zarif")
    x.add_argument("--sure", type=float); x.add_argument("--basliklar", help="'BİR|ŞEHİR|EFSANESİ;EV|YEMEĞİNİN|ADRESİ'")
    x.add_argument("--sehir"); x.add_argument("--stok-indir", dest="stok_indir", action="store_true")
    x.add_argument("--urunler"); x.add_argument("--ses", action="store_true")
    x.add_argument("--muzik"); x.add_argument("--muzikler", nargs="+"); x.add_argument("--muzik-giris", dest="muzik_giris", type=float, default=0.0)
    x.add_argument("--sabit-muzik", dest="sabit_muzik", action="store_true", help="müzik hep aynı yerden başlasın")
    x.add_argument("--final"); x.add_argument("--final-giris", dest="final_giris", type=float, default=0.0)
    x.add_argument("--haric", nargs="+"); x.add_argument("--renk"); x.add_argument("--ad")
    x.add_argument("--olcek", type=float, default=1.0); x.add_argument("--isci", type=int)
    x.add_argument("--odaklar", default="oto", help="'oto' (katalogdan) | 'bufe,corba,sofra' | 'yok'")
    x.add_argument("--urun-etiketi", dest="urun_etiketi", action="store_true")
    x.add_argument("--sadece-taslak", dest="sadece_taslak", action="store_true", help="render etme: planlar + özetler")
    x.set_defaults(f=cmd_seri)
    x = s.add_parser("odak", help="konu/odak raporu + sonraki çekim için öneriler (vf_odak_raporu.md)")
    x.add_argument("klasor"); x.set_defaults(f=cmd_odak)
    x = s.add_parser("ozet", help="kurgunun plan plan özeti (an etiketleriyle)")
    x.add_argument("kurgu"); x.set_defaults(f=cmd_ozet)
    x = s.add_parser("anlar", help="her videonun saniye saniye an sayfası (Claude 'anlar' etiketler)")
    x.add_argument("klasor")
    x.add_argument("dosyalar", nargs="*", help="yalnız bu dosyalar (ör. IMG_2921)")
    x.set_defaults(f=cmd_anlar)
    x = s.add_parser("katalog", help="çekim kataloğu: sahne gruplama + kontak sayfası")
    x.add_argument("klasor"); x.add_argument("--esik", type=float, default=0.68); x.add_argument("--isci", type=int)
    x.add_argument("--capcut", help="kullanıcının bu çekimlerle yaptığı CapCut taslağı: kullanılan aralıkları öğren")
    x.set_defaults(f=cmd_katalog)
    x = s.add_parser("renk-ogren", help="CapCut taslağı + çıktısı → LUT")
    x.add_argument("taslak"); x.add_argument("video"); x.add_argument("--ad", required=True); x.set_defaults(f=cmd_renk_ogren)
    x = s.add_parser("indir"); x.add_argument("url"); x.add_argument("--hedef", required=True); x.set_defaults(f=cmd_indir)
    x = s.add_parser("marka-al"); x.add_argument("kaynak", nargs="+"); x.add_argument("--hedef", required=True)
    x.add_argument("--uzerine", action="store_true"); x.set_defaults(f=cmd_marka_al)
    x = s.add_parser("fontlar"); x.add_argument("--ara"); x.add_argument("--metin"); x.add_argument("--cikti"); x.set_defaults(f=cmd_fontlar)
    x = s.add_parser("yeni"); x.add_argument("klasor"); x.set_defaults(f=cmd_yeni)
    x = s.add_parser("analiz"); x.add_argument("klasor"); x.add_argument("--aralik", type=float, default=0.5); x.set_defaults(f=cmd_analiz)
    x = s.add_parser("ritim"); x.add_argument("muzik"); x.add_argument("--json"); x.set_defaults(f=cmd_ritim)
    x = s.add_parser("taslak"); x.add_argument("plan"); x.add_argument("--cikti"); x.add_argument("--uzerine", action="store_true"); x.set_defaults(f=cmd_taslak)
    x = s.add_parser("onizle"); x.add_argument("kurgu"); x.add_argument("--kareler"); x.add_argument("--olcek", type=float, default=0.5); x.set_defaults(f=cmd_onizle)
    x = s.add_parser("render"); x.add_argument("kurgu"); x.add_argument("--olcek", type=float, default=1.0)
    x.add_argument("--ad"); x.add_argument("--isci", type=int); x.add_argument("--crf", type=int, default=18)
    x.add_argument("--wav-tut", dest="wav_tut", action="store_true")
    x.add_argument("--motor", choices=["vf", "ec"], default="vf", help="vf: yerleşik motor · ec: EffectCraft (düzenlenebilir proje)")
    x.set_defaults(f=cmd_render)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
