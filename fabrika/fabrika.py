#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Video Fabrika — marka hafızası komut satırı (MCP bağlanamayan ajanlar ve elle kullanım için).

  python fabrika/fabrika.py markalar
  python fabrika/fabrika.py ozet <marka>                       iş öncesi okunacak tek sayfa
  python fabrika/fabrika.py oku <marka|ortak> <dosya>          kimlik | stil | ton | kurallar | ogrenilenler | marka.json
  python fabrika/fabrika.py ogren <marka|ortak> "metin" [--kaynak ..] [--kim ..] [--konu ..]
  python fabrika/fabrika.py kural <marka|ortak> "metin" [--kaynak kullanıcı]
  python fabrika/fabrika.py alan <marka> renkler.ana "#6540a5" --kaynak "kullanıcı"
  python fabrika/fabrika.py bolum <marka> stil "Video" "yeni içerik…"
  python fabrika/fabrika.py analiz <marka> "Instagram analizi" dosya.md [--tur instagram]
  python fabrika/fabrika.py ilham <marka> [--tur video]
  python fabrika/fabrika.py ara "bozon" [--marka ornekklinik]
  python fabrika/fabrika.py yeni <kod> "Marka Adı"
  python fabrika/fabrika.py gecmis <marka> <dosya>
  python fabrika/fabrika.py istek "Güler yüz için animasyon oluşturacağım"   marka + bölüm + bilgi ağacı
  python fabrika/fabrika.py agac <marka> [--derinlik 3] [--json]           markanın bütün bilgisi ağaç halinde
  python fabrika/fabrika.py dugum <marka> "hafiza/stil.md#Video"            ağaçtaki bir yaprağı aç
  python fabrika/fabrika.py isaretle <marka> yazi "kullanıcı onayladı"      değeri değiştirmeden kaynağını yaz
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import bilgi_agaci as B  # noqa: E402
import hafiza as H  # noqa: E402


def main():
    p = argparse.ArgumentParser(description="Video Fabrika marka hafızası")
    s = p.add_subparsers(dest="k", required=True)
    s.add_parser("markalar")
    x = s.add_parser("ozet"); x.add_argument("marka")
    x = s.add_parser("oku"); x.add_argument("marka"); x.add_argument("dosya")
    x = s.add_parser("ogren"); x.add_argument("marka"); x.add_argument("metin"); x.add_argument("--kaynak", default="")
    x.add_argument("--kim", default="komut satırı"); x.add_argument("--konu", default="Genel")
    x = s.add_parser("kural"); x.add_argument("marka"); x.add_argument("metin"); x.add_argument("--kaynak", default="kullanıcı")
    x.add_argument("--kim", default="komut satırı")
    x = s.add_parser("alan"); x.add_argument("marka"); x.add_argument("alan"); x.add_argument("deger")
    x.add_argument("--kaynak", required=True); x.add_argument("--kim", default="komut satırı")
    x = s.add_parser("bolum"); x.add_argument("marka"); x.add_argument("dosya"); x.add_argument("baslik"); x.add_argument("icerik")
    x.add_argument("--kim", default="komut satırı")
    x = s.add_parser("analiz"); x.add_argument("marka"); x.add_argument("baslik"); x.add_argument("dosya")
    x.add_argument("--tur", default="genel"); x.add_argument("--kim", default="komut satırı")
    x = s.add_parser("ilham"); x.add_argument("marka"); x.add_argument("--tur")
    x = s.add_parser("ara"); x.add_argument("sorgu"); x.add_argument("--marka")
    x = s.add_parser("yeni"); x.add_argument("kod"); x.add_argument("ad")
    x = s.add_parser("kur", help="yeni marka + formdan gelen alanlar (JSON: {alan_yolu: değer})")
    x.add_argument("kod"); x.add_argument("ad"); x.add_argument("alanlar"); x.add_argument("--kim", default="panel")
    x = s.add_parser("sil", help="markayı .silinenler/ klasörüne taşı (geri alınabilir)"); x.add_argument("marka")
    x = s.add_parser("geri-al", help=".silinenler/ içinden markayı geri getir"); x.add_argument("klasor")
    s.add_parser("silinenler")
    x = s.add_parser("gecmis"); x.add_argument("marka"); x.add_argument("dosya")
    x = s.add_parser("istek"); x.add_argument("metin"); x.add_argument("--json", action="store_true")
    x = s.add_parser("agac"); x.add_argument("marka"); x.add_argument("--derinlik", type=int, default=3)
    x.add_argument("--json", action="store_true")
    x = s.add_parser("dugum"); x.add_argument("marka"); x.add_argument("yol")
    x = s.add_parser("isaretle"); x.add_argument("marka"); x.add_argument("alan"); x.add_argument("kaynak"); x.add_argument("--kim", default="komut satırı")
    x = s.add_parser("videolar", help="panel Video bölümü: konular, projeler, malzeme (JSON)"); x.add_argument("marka")
    x = s.add_parser("sahneler", help="kurgu.json → klip başına küçük kare (JSON)"); x.add_argument("kurgu")
    x = s.add_parser("kalite", help="kalite kapısı (JSON, <dosya>.kalite.json yazar)")
    x.add_argument("yol"); x.add_argument("--marka")
    x = s.add_parser("surumler", help="videonun önceki sürümleri (JSON)"); x.add_argument("yol")
    x = s.add_parser("uretim", help="uçtan uca üretim hattı: hazirlik|muzik|baslat|asama|onay|durum|otopilot|son-muzik|yayin|yayin-olcum (JSON)")
    x.add_argument("islem", choices=["hazirlik", "muzik", "baslat", "asama", "onay", "durum", "otopilot", "son-muzik", "yayin", "yayin-olcum"])
    x.add_argument("marka", help="marka kodu; asama/onay için iş kimliği")
    x.add_argument("istek", nargs="?", help="baslat: kullanıcının isteği")
    x.add_argument("asama", nargs="?", help="asama/onay: aşama adı")
    x.add_argument("durum", nargs="?", help="asama: durum · onay: onay|revize")
    x.add_argument("--tur", choices=["video", "animasyon", "otomatik"]); x.add_argument("--mod", choices=["tam", "yari"], default="yari")
    x.add_argument("--adet", type=int, default=8); x.add_argument("--ozet"); x.add_argument("--cikti", nargs="*")
    x.add_argument("--soru"); x.add_argument("--secenek", nargs="*"); x.add_argument("--not", dest="not_"); x.add_argument("--hizli", action="store_true")
    x.add_argument("--gun", default="pzt"); x.add_argument("--saat", default="09:00"); x.add_argument("--sil", action="store_true")
    x.add_argument("--url"); x.add_argument("--veri")
    x = s.add_parser("karsilastir", help="iki sürüm yan yana kareler + ekran yazısı farkı (JSON)"); x.add_argument("eski"); x.add_argument("yeni")
    x = s.add_parser("medya", help="medya bankası: dizinle <marka> | ara <marka> \"sorgu\" | durum <marka>")
    x.add_argument("eylem", choices=["dizinle", "ara", "durum"]); x.add_argument("marka"); x.add_argument("sorgu", nargs="?")
    x.add_argument("--n", type=int, default=8); x.add_argument("--tur", choices=["video", "gorsel"]); x.add_argument("--dikey", action="store_true")
    x.add_argument("--json", action="store_true")
    x = s.add_parser("kadraj", help="yatay videoyu öznede kalan dikey kadraja çevir (önbellekli; kurguda \"kadraj\": \"otomatik\")")
    x.add_argument("video"); x.add_argument("--oran", default="9:16")
    x = s.add_parser("konusma", help="yerel konuşma tanıma (Whisper): dok <dosya> | altyazi <dosya> | durum")
    x.add_argument("eylem", choices=["dok", "altyazi", "durum"]); x.add_argument("dosya", nargs="?"); x.add_argument("--json", action="store_true")
    x.add_argument("--kelime", type=int, default=3)
    x = s.add_parser("altyazi-zamanla", help="altyazı parçalarını konuşmaya oturt (kurgu.json; --yaz ile kaydeder)")
    x.add_argument("kurgu"); x.add_argument("--yaz", action="store_true"); x.add_argument("--katman", type=int); x.add_argument("--json", action="store_true")
    x = s.add_parser("site", help="panel Web sitesi bölümü (JSON)"); x.add_argument("marka")
    s.add_parser("ajan-durum", help="ChatGPT (Codex) / Gemini CLI kurulu ve oturum açık mı (JSON)")
    q = s.add_parser("ajan-giris", help="ChatGPT ya da Gemini girişini görünür pencerede başlat")
    q.add_argument("ad", choices=["chatgpt", "gemini"])
    q = s.add_parser("hesap", help="Claude hesapları: durum | sec <id> | ekle [ad] | giris [id] | sil <id> | otomatik 1|0 (JSON)")
    q.add_argument("islem", choices=["durum", "sec", "ekle", "giris", "sil", "otomatik"])
    q.add_argument("deger", nargs="?")
    q = s.add_parser("tarayici", help="Fabrika tarayıcısı (Claude hesabından bağımsız Chrome profili): durum | ac [url]")
    q.add_argument("islem", choices=["durum", "ac"])
    q.add_argument("url", nargs="?")
    for ad, yardim in (("tasarimlar", "panel Tasarım bölümü (JSON)"), ("animasyonlar", "panel Animasyon bölümü (JSON)"),
                       ("analiz-pano", "Pano analizi: üretim, hafıza sağlığı, kalite, site, görevler (JSON)")):
        s.add_parser(ad, help=yardim).add_argument("marka")
    x = s.add_parser("site-sun", help="sitenin yerel önizleme sunucusunu başlat"); x.add_argument("marka")
    x = s.add_parser("site-durdur", help="panelin başlattığı site sunucusunu durdur"); x.add_argument("marka")
    x = s.add_parser("yukle", help="dosyaları markanın ilgili klasörüne kopyala (JSON)"); x.add_argument("marka")
    x.add_argument("yollar", nargs="+"); x.add_argument("--bolum")
    x = s.add_parser("takvim", help="takvim: geçmiş işler + planlı görevler (JSON)"); x.add_argument("--marka"); x.add_argument("--gun", type=int, default=90)
    x = s.add_parser("gorev-planla", help="Claude görevi planla"); x.add_argument("marka"); x.add_argument("istem")
    x.add_argument("--zaman", required=True); x.add_argument("--baslik"); x.add_argument("--tekrar", choices=["gunluk", "haftalik"])
    x.add_argument("--model")
    for ad in ("gorev-iptal", "gorev-simdi", "gorev-sil"):
        s.add_parser(ad).add_argument("id")
    a = p.parse_args()
    try:
        if a.k == "markalar":
            for m in H.markalar():
                print(f"{m['kod']:<16} {m['ad']}  ·  {m['sehir']}  ·  {m['sektor']}")
        elif a.k == "ozet":
            print(H.ozet(a.marka))
        elif a.k == "oku":
            print(H.oku(a.marka, a.dosya))
        elif a.k == "ogren":
            print(H.ogrenilen_ekle(a.marka, a.metin, a.kaynak, a.kim, a.konu))
        elif a.k == "kural":
            print(H.kural_ekle(a.marka, a.metin, a.kaynak, a.kim))
        elif a.k == "alan":
            print(H.alan_guncelle(a.marka, a.alan, a.deger, a.kaynak, a.kim))
        elif a.k == "bolum":
            print(H.bolum_yaz(a.marka, a.dosya, a.baslik, a.icerik, a.kim))
        elif a.k == "analiz":
            with open(a.dosya, encoding="utf-8") as f:
                print(H.analiz_kaydet(a.marka, a.baslik, f.read(), a.tur, a.kim))
        elif a.k == "ilham":
            for i in H.ilham(a.marka, a.tur):
                print(f"[{i['tur']}] {i['dosya']}  {i['boyut_kb']} KB  {'✓ analiz' if i['analiz'] else '— analiz yok'}")
        elif a.k == "ara":
            for d, n, sat in H.ara(a.sorgu, a.marka):
                print(f"{d}:{n}: {sat}")
        elif a.k == "yeni":
            print(H.marka_olustur(a.kod, a.ad))
        elif a.k == "kur":
            k = H.marka_olustur(a.kod, a.ad)
            for alan, deger in json.loads(a.alanlar).items():
                if deger in (None, "", [], {}):
                    continue
                d = deger if isinstance(deger, str) else json.dumps(deger, ensure_ascii=False)
                H.alan_guncelle(a.kod, alan, d, "kullanıcı (panel: yeni marka formu)", a.kim)
            print(k)
        elif a.k == "sil":
            print(H.marka_sil(a.marka))
        elif a.k == "geri-al":
            print(H.marka_geri_al(a.klasor))
        elif a.k == "silinenler":
            print(json.dumps(H.silinenler(), ensure_ascii=False))
        elif a.k == "gecmis":
            for y in H.gecmis(a.marka, a.dosya):
                print(y)
        elif a.k == "istek":
            r = B.istek_coz(a.metin, ozet_ekle=not a.json)
            if a.json:
                print(json.dumps(r, ensure_ascii=False, indent=1))
            else:
                print(f"marka: {r['marka_adi'] or '?'}  ·  bölüm: {r['bolum'] or '?'}  ·  iş: {', '.join(r['isler']) or '-'}"
                      f"  ·  yönlendir: {r['yonlendir'] or '-'}")
                if r.get("sorulacak"):
                    print(r["sorulacak"])
                if r.get("bilgi_agaci"):
                    print()
                    print(r["bilgi_agaci"])
        elif a.k == "agac":
            if a.json:
                print(json.dumps(B.bilgi_agaci(a.marka), ensure_ascii=False, indent=1))
            else:
                print(B.agac_metni(a.marka, a.derinlik))
        elif a.k == "dugum":
            print(B.dugum_oku(a.marka, a.yol))
        elif a.k == "isaretle":
            print(H.kaynak_isaretle(a.marka, a.alan, a.kaynak, a.kim))
        elif a.k in ("videolar", "sahneler"):
            import json as _j
            import video_pano as VP
            r = VP.videolar(a.marka) if a.k == "videolar" else VP.sahneler(a.kurgu)
            print(_j.dumps(r, ensure_ascii=False))
        elif a.k in ("site", "site-sun", "site-durdur"):
            import json as _j
            import site_pano as SP
            print(_j.dumps({"site": SP.site, "site-sun": SP.sun, "site-durdur": SP.durdur}[a.k](a.marka), ensure_ascii=False))
        elif a.k == "hesap":
            import json as _j
            import hesap as HS
            f = {"durum": lambda: HS.durum(), "sec": lambda: HS.sec(a.deger), "ekle": lambda: HS.ekle(a.deger),
                 "giris": lambda: HS.giris(a.deger or HS.aktif()), "sil": lambda: HS.sil(a.deger),
                 "otomatik": lambda: HS.otomatik(a.deger in ("1", "acik", "true"))}[a.islem]
            print(_j.dumps(f(), ensure_ascii=False))
        elif a.k == "tarayici":
            import json as _j
            import tarayici_mcp as T
            print(_j.dumps(T.durum() if a.islem == "durum" else T.ac(*( [a.url] if a.url else [])), ensure_ascii=False))
        elif a.k == "ajan-giris":
            import json as _j
            import diger_ajanlar as DA
            print(_j.dumps(DA.giris(a.ad), ensure_ascii=False))
        elif a.k == "ajan-durum":
            import json as _j
            import diger_ajanlar as DA
            print(_j.dumps(DA.durum(), ensure_ascii=False))
        elif a.k in ("tasarimlar", "animasyonlar", "analiz-pano"):
            import json as _j
            import is_pano as IP
            print(_j.dumps({"tasarimlar": IP.tasarimlar, "animasyonlar": IP.animasyonlar, "analiz-pano": IP.analiz}[a.k](a.marka), ensure_ascii=False))
        elif a.k == "yukle":
            import json as _j
            import gelen
            print(_j.dumps(gelen.yerlestir(a.marka, a.yollar, a.bolum), ensure_ascii=False))
        elif a.k == "takvim" or a.k.startswith("gorev-"):
            import json as _j
            import takvim as TK
            if a.k == "takvim":
                r = {"gecmis": TK.gecmis(a.marka, a.gun), "gorevler": TK.liste(a.marka)}
            elif a.k == "gorev-planla":
                r = TK.planla(a.marka, a.istem, a.zaman, a.baslik, a.tekrar, a.model)
            else:
                r = {"gorev-iptal": TK.iptal, "gorev-simdi": TK.simdi, "gorev-sil": TK.sil}[a.k](a.id)
            print(_j.dumps(r, ensure_ascii=False))
        elif a.k == "uretim":
            import uretim as U
            if a.islem in ("asama", "onay"):  # konumsal: <id> <aşama> <durum> → istek alanına aşama düşer
                a.asama, a.durum = a.istek, a.asama
            print(json.dumps(U.cli(a), ensure_ascii=False))
        elif a.k == "surumler":
            import kalite_ek as KE
            print(json.dumps(KE.onceki_surumler(a.yol), ensure_ascii=False))
        elif a.k == "medya":
            import medya as MD
            if a.eylem == "ara":
                MD.main(["ara", "--n", str(a.n)] + (["--tur", a.tur] if a.tur else []) + (["--dikey"] if a.dikey else [])
                        + (["--json"] if a.json else []) + ["--", a.marka, a.sorgu or ""])
            else:
                MD.main([a.eylem, a.marka])
        elif a.k == "kadraj":
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "video-fabrika"))
            from motor import kadraj as KD
            en, boy = (float(x) for x in a.oran.split(":"))
            y = KD.dikey(os.path.abspath(a.video), en / boy)
            bilgi = {}
            try:
                bilgi = json.load(open(y + ".json", encoding="utf-8"))
            except Exception:
                pass
            print(json.dumps({"cikti": y, **{k: v for k, v in bilgi.items() if k != "kaynak"}}, ensure_ascii=False))
        elif a.k == "konusma":
            import konusma as KN
            KN.main([a.eylem] + ([a.dosya] if a.dosya else []) + (["--json"] if a.json and a.eylem == "dok" else [])
                    + (["--kelime", str(a.kelime)] if a.eylem == "altyazi" else []))
        elif a.k == "altyazi-zamanla":
            import altyazi_zamanla as AZ
            AZ.main([a.kurgu] + (["--yaz"] if a.yaz else []) + (["--katman", str(a.katman)] if a.katman is not None else []) + (["--json"] if a.json else []))
        elif a.k == "karsilastir":
            import kalite_ek as KE
            eski, yeni = os.path.abspath(a.eski), os.path.abspath(a.yeni)
            jpg, fark = KE.karsilastir(eski, yeni)
            print(json.dumps({"pano": os.path.abspath(jpg), "eski": eski, "yeni": yeni, **fark}, ensure_ascii=False))
        elif a.k == "kalite":
            import json as _j
            import kalite as KA
            bl = KA.denetle(a.yol, a.marka)
            durum = KA.ozet(bl)[0]
            from guvenlik import json_yaz
            json_yaz(a.yol + ".kalite.json", {"durum": durum, "bulgular": bl})
            print(_j.dumps({"durum": durum, "bulgular": bl}, ensure_ascii=False))
    except (H.HafizaHatasi, ValueError, OSError, RuntimeError) as e:
        from guvenlik import maskele
        sys.exit(maskele(f"hata: {e}"))


if __name__ == "__main__":
    main()
