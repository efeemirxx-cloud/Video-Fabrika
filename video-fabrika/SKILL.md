---
name: video-fabrika
description: Birkaç soru sorup tek komutla (vf.py yap) gerçek çekimlerden (telefon videoları, fotoğraflar, internetten stok şehir görüntüleri) profesyonel dikey tanıtım videosu kurgular — Reels, TikTok, Shorts. Müziğin vuruşuna oturan ve kaynaktaki sahne kesmelerini asla geçmeyen kesmeler (kesme optimizasyonu), doğal renk, kinetik yazılar (Bozon ve geniş font kütüphanesi), ürün etiketleri, kelime kelime altyazı, ElevenLabs seslendirme, marka kapanış kartı, -14 LUFS ses. Animasyon değil, kurgu fabrikası. Konseptler (ritmik tanıtım, ürün/hizmet vitrini, şehir tanıtımı + mekân "X'te ne yenir?") ve stiller (sokak afişi, sinematik zarif, altın gece lüks, ferah klinik) bağımsız seçilir; yeni marka web sitesinden/logosundan içe alınır (renk, font, iletişim, anlatım tonu, fotoğraflar); fotoğraftan bile tek komutla video. Hazır markalar: Örnek Lokanta (İzmir), Örnek Kasap / Et Haus (Ankara), Örnek Diş Kliniği (İzmir). "Tanıtım videosu yap", "reels kurgula", "bu çekimlerden video çıkar", "lokanta / kasap / kafe / diş kliniği videosu", "menü / hizmetler videosu", "İzmir'de ne yenir videosu", "Ankara videosu", "şehir tanıtımı + mekân", "yeni marka ekle", "video fikri ver" isteklerinde kullan.
---

# Video Fabrika: çekimler + müzik + marka → bitmiş dikey video

Motor `vf.py` (Python + ffmpeg). Kurgu bir JSON dosyasıdır (`kurgu.json`): hangi çekim, hangi saniyeden, ne kadar, hangi
hareket/geçiş/renk, hangi yazı ne zaman. Claude planı yazar, konsept kurguyu üretir, motor kare kare render eder.

**Skill klasörü:** bu dosyanın klasörü (`<skill>`). Komutlar: `python <skill>/vf.py <komut>` (Windows: `PYTHONIOENCODING=utf-8`).
Gereksinim: Panelle aynı Python 3.12 (NumPy, Pillow, fontTools), PATH'te ffmpeg/ffprobe. İsteğe bağlı: `edge-tts` (deneme sesi), `yt-dlp`.

## Kural 0: önce marka hafızası
Bir marka için iş yapmadan önce hafızasını oku. MCP (`video-fabrika`) varsa `istek_coz` / `marka_ozeti`; yoksa
`python <proje>/fabrika/fabrika.py ozet <marka>` (`<proje>` = <proje klasörü>). Font, renk, tarz, ton ve kurallar
oradan gelir; hafızada yoksa kullanıcıya sor, tahmin etme. Bir markanın tarzı (ör. Örnek Lokanta'nın `afis`'i) başka markaya
uygulanmaz. Kullanıcının verdiği her yeni bilgi/karar hemen hafızaya yazılır (`fabrika.py ogren|kural|alan`). Ayrıntı:
`<proje>/AGENTS.md`.

## Kurallar (sert)
- **Terim:** kullanıcıya "kanca" (İngilizce hook'un çevirisi) deme; "açılış" / "ilk 2 saniye" / "açılış sorusu" de. `sehir_kanca` konseptinin adı "Şehir tanıtımı + mekân". (`kanca`, `kancalar` yalnız iç alan adları.)
- **Önce bak, sonra kurgula.** Kontak sayfalarına ve `cekimler` analizine bak; görmediğin saniyeyi kurguya koyma.
- **Bir klip kaynakta tek sahnede kalır.** Kaynak videolar (özellikle başkasının kurguladığı / telefonda birleştirilmiş videolar) içinde
  sahne kesmesi olabilir. Motor bunu otomatik yapar (`motor/cekim.py`): giriş kaydırılır/kısaltılır, doğrulama "sahne kesmesinden geçiyor" der.
  Bu uyarı varken render etme.
- **Sahte hareket ve süs geçişi yok.** Gerçek çekimde kamera zaten hareketli: sabit kadraj + sert kesme. Zoom darbesi, hayalet çift görüntü,
  her 3 kesmede bir kaydırma gibi efektler amatör görünür. Tam ekran darbe (flaş) videoda en fazla 1–2 kez, anlam taşıyan yerde (dönüş anı).
- **Ham çekimle çalış.** Telefonun orijinal videoları (4K/HDR MOV) kullan, başkasının dışa aktardığı/sıkıştırılmış videoyu
  yeniden kurgulama (kalite kaybı). Motor 4K HDR'yi bir kez SDR 1080p vekile çevirir (`motor/vekil.py`, kaynağın yanında `.vf_onbellek/`).
- **Renk = kullanıcının görünümü.** `afis` → `capcut_sicak` LUT'u (kullanıcının kendi CapCut kurgusundan öğrenildi). Yeni görünüm:
  `vf.py renk-ogren <CapCut taslak klasörü> <o taslağın çıktısı.mp4> --ad <ad>` → `renkler/<ad>.cube`. Dışa aktarılmış (zaten renkli)
  video kaynak olarak kullanılırsa plana `"renk": "dogal"` yaz. `zarif` = `yumusak`.
- **Bilgi uydurma.** Adres, telefon, saat, fiyat, ürün adı yalnızca kullanıcıdan / markanın kendi sitesinden / görüntüden. Bilinmeyen boş kalır.
  Etiket, görüntüdeki yemekle eşleşmeli (sehir_kanca'da `kaynak_aralik` ile kaynağın o saniyesine bağlanır).
- **Ses:** -14 LUFS, tepe ≤ -1 dBTP; efekt az; seslendirme varsa müzik otomatik kısılır. Claude sesi duyamaz: ölçümle raporla.
- **Stok görüntüde künye.** Commons dosyaları CC-BY/BY-SA: `stok/.../KAYNAKLAR.md` oluşur; açıklamaya künye eklenmesini kullanıcıya hatırlat.
- Kullanıcının kaynak dosyalarına dokunma; çıktılar `<müşteri>/kurgu/<proje>/` altına.

## Hızlı mod (varsayılan): birkaç soru → bitmiş video

Kullanıcı "video yap / reels çıkar" dediğinde uzun brief isteme. **AskUserQuestion ile tek seferde en çok 4 soru sor**, cevapları al,
`vf.py yap` ile videoyu çıkar. Bilinenleri sorma (marka.json, önceki kararlar, klasörde ne olduğu): önce müşteri klasörüne ve
`marka.json`'a bak, cevabı belli olanı varsayılan yap.

1. **Marka / müşteri** — proje kökündeki müşteri klasörleri (marka.json olanlar) seçenek olur; yeni ise `marka-al` akışı (aşağıda 2).
2. **Çekimler nerede?** — müşteri klasörü, `D:/Downloads/...` gibi bir klasör ya da telefondan aktarılan klasör (ham MOV/MP4).
3. **Konsept + stil** — seçenekler: Ritmik tanıtım · afiş (önerilen, referans), Menü vitrini · zarif, Şehir tanıtımı + mekân · afiş.
   Marka.json'da `varsayilan.konsept/stil` varsa (Örnek Kasap: sehir · lux, Örnek Klinik: vitrin · klinik) onu önerilen yap.
4. **Başlık + süre** — varsayılan: slogan satırları (`BİR|ŞEHİR|EFSANESİ`), 20 sn. Müzik marka.json `varsayilan.muzik`ta ya da
   `<müşteri>/muzik/` altında yoksa müziği de sor.
   Çekim kataloğunda `odaklar` varsa marka sorusu yerine (marka belliyse) **"Video neyi anlatsın?"** diye sor: seçenekler katalogdaki
   odaklar (Büfe ve emek · Dolu sofra · Çorbalar · Mekân) + "Hepsinden biraz" → `yap --odak <ad>`; başlık boşsa odağın
   `baslik_onerisi`ni öner. "Birden çok video" isteniyorsa `seri` (her video bir odak).

**Çekim kataloğu (kaliteyi belirleyen adım, atlama):** yeni bir çekim klasöründe önce
`python <skill>/vf.py katalog <klasör>` → `<klasör>/vf_katalog.jpg` (her satır bir dosya) + `vf_katalog.json`. Sayfaya BAK ve
json'da her dosyaya yaz: `sahne` (aynı mekân = aynı ad: dis_cephe, bufe_pilav, ust_kat_salon, corba_yakin…; farklı yemek = farklı ad),
`aciklama`, `kalite` 0–5 (0 = bulanık/titrek/kullanma), gerekirse `haric` [[bas,son]], finale uygun geniş/sakin çekime `rol: "final"`,
ve en üste `hikaye` (sahnelerin videodaki sırası: dış cephe → giriş/insan → büfe/hazırlık → ürünler → atmosfer). Motor aynı sahneden
yalnız en iyi dosyayı alır (kamera bir dosyada ilerleyip öbüründe geri sıçramaz), aynı dosyadan anlar hep ileri gider, final sahnesi
montajda tekrar görünmez. Katalog bir kez yazılır, o çekimlerle yapılan tüm videolarda kullanılır. Çok klasör varsa her klasörü
paralel bir alt ajana etiketlet (Agent), sonuçları kontrol et.
**Anlar: her sahnede ne olduğunu anla (profesyonel kurgunun temeli, atlama):** katalogdan sonra
`python <skill>/vf.py anlar <klasör>` → her video için `<klasör>/.vf_onbellek/anlar/<ad>.jpg` (0,5 sn'de bir zaman damgalı kare +
hareket/ilgi/keskinlik eğrisi). Her sayfaya BAK, kataloğa dosya başına `anlar` yaz:
`[{"bas":0,"son":1.4,"ne":"mercimek çorbası yakın + biber","tur":"detay","plan":"yakin","guc":5}, ...]`
— `tur`: aksiyon (bir şey oluyor: kepçe, dökme, kesme, servis, buhar) · detay (durgun ürün) · genis (mekânı kuran plan) ·
insan (emek/tepki) · dolgu (hiçbir şey olmuyor) · `plan`: genis/orta/yakin/detay · `guc` 0–5 (5 = açılış adayı). Dosyanın tamamını
aralıklarla kapla; sınırları kamera hareketinin değiştiği/öznenin girip çıktığı saniyeye koy. 20 dosya için birkaç dakika: çok dosya
varsa alt ajanlara böl. Motor bunlarla şu profesyonel kuralları uygular:
- **Açılış planı:** en güçlü an (güç → aksiyon → kullanıcı onayı) videonun ilk planı olur, sahnesi hikâyede tekrar görünmez.
- **Dolgu atılır:** `dolgu` anları kurguya hiç girmez (yürüyen adam, boş masa, savrulma, kadraja giren direk).
- **An = kesme birimi:** parçalar an sınırlarından bölünür; bir plan iki farklı şeyi yarım yarım göstermez.
- **Ölçek dili:** art arda aynı plan ölçeği cezalı → geniş / orta / yakın arasında gidip gelir.
- **Aksiyon nefes alır:** güçlü aksiyon anları daha az hızlandırılır (kepçenin inişi görünür), durgun anlar ritimle hızlanır.
- **Mekân kurulur, final hazırlanır:** hikâye sırası dış cephe → giriş → ürünler → atmosfer. Final sahnesi montajın ortasında
  görünmez ama finalden hemen önce aynı dosyadan ileri giden 2–3 planlık bir hazırlık dizisi gelir (referans: salon geniş →
  koltuklar → pencere → lamba). Final, `rol: final` dosyalarının en güçlü anıdır (kısaysa başlık arkasında yavaşlatılır).
- **Seri çeşitliliği:** her video farklı bir planla açılır; her 3 videodan biri bu güçlü açılış olmadan, referanstaki gibi dış cepheyle
  açılır; önceki videolarda kullanılan kaynak aralıkları (tam aralık) cezalıdır, final anı da döner.
- **Etiketlerken:** kadrajda yürüyen/geçen insan (cam arkası dahil) anın gücünü düşürür (en çok 3); öznenin önünü kapatıyorsa dolgu.
**Özne kuralı (etiketlerken):** videonun öznesi ürün/mekân/emektir. Bir şey yapmadan yürüyen ya da kameraya bakan insan, boş masa,
boş tabak, yemek bittikten sonraki kare, kapı/koridor geçişi = dolgu → o aralığı `haric` yap (dosyanın tamamıysa `kalite` ≤ 1).
Hareketli kamera (whip-pan) ve bulanık geçiş anları da `haric`. Motor ayrıca karenin merkezindeki renkliliği ölçer (ilgi eğrisi):
boş masa/duvar gibi sönük anlar düşük puan alır ama etiket her zaman daha güvenilirdir.
**Kullanıcının kendi CapCut kurgusu varsa:** `vf.py katalog <klasör> --capcut "<taslak klasörü>"` → kullanıcının kullandığı aralıklar
`onayli` (tercih edilir), kullandığı son andan sonrası `haric` (ör. yürüyen adamın girişi iyi, yürüyüş kısmı kırpılır), hiç
kullanmadığı dosyalar bir kalite puanı düşer. Kullanıcının eliyle yaptığı kırpmaları öğrenmenin en hızlı yolu budur.

Sonra:
```
python <skill>/vf.py yap <müşteri> --cekimler <klasör> [--konsept ritim] [--stil afis] [--sure 20] [--baslik "BİR|ŞEHİR|EFSANESİ"] [--muzik x.mp3]
```
`yap` sırasıyla: vekilleri hazırlar (ilk sefer birkaç dk, sonra anında) → planı yazar (`kurgu/<konsept>_<stil>_<tarih>/plan.json`)
→ kesme optimizasyonuyla kurguyu kurar → render + kalite raporu. Uzun sürer (4K vekil + render): Bash'te `run_in_background` ile çalıştır.
Bitince `cikti/qa_kesmeler.jpg` ve `qa_saniyeler.jpg`ye **bak**, sorun yoksa videoyu SendUserFile ile gönder. Sorun varsa plan.json'u
düzelt (ör. `haric`, `final`, `baslik`), `taslak` + `render` ile yeniden çıkar. `vitrin` ve `sehir` de `yap` ile otomatik kurulur
(aşağıda "Tek prompt"); özel bir yapı gerekiyorsa plan.json'u elle yaz (ornekler/), sonra `taslak` + `render`.

### Tek prompt: marka hazırsa soru bile gerekmez (sehir / vitrin)
Markanın klasöründe `marka.json` + `gorseller/gorseller.json` (fotoğraf manifesti) + şehir paketi (`<skill>/sehirler/<kod>.json`)
varsa video çekimi olmadan da tek komut yeter; tek eksik **müzik** (`<müşteri>/muzik/`ye bir mp3 ya da `--muzik`):
```
python <skill>/vf.py yap <müşteri> --konsept sehir  [--stok-indir] [--kanca "…"] [--cumleler "A|B|C"] [--baslik "Dönüş|Satırları"]
python <skill>/vf.py yap <müşteri> --konsept vitrin [--urunler "Dana Antrikot,Kuzu Pirzola"] [--baslik "Açılış başlığı"]
```
- **sehir** (= sehir_kanca, varsayılan 28 sn): kanca `marka.sehir_videosu.kanca(lar)` ya da şehir paketinin sektör kancası →
  şehir montajı (`<müşteri>/stok/<şehir>/`, paketteki sırayla) + paketin `cumleler`inden `cumle_turleri` sırasıyla birer cümle →
  dönüş (`sehir_videosu.donus`) → mekân: `--cekimler`de video varsa kesme optimizasyonu, yoksa marka fotoğrafları (dükkân →
  ürünler, her ürün kendi adıyla etiketli, aralarda insan/mekân) → kapanış + CTA. Şehir görüntüsü yoksa komut durur ve
  `--stok-indir`i söyler: **indirmeden önce kullanıcıya sor** (paketteki Commons listesi, serbest lisans, künye `KAYNAKLAR.md`).
- **vitrin** (varsayılan 26 sn): açılış (`acilis: true` görsel + `marka.vitrin.baslik/alt/boyut`) → ürün/hizmet görselleri ad
  etiketiyle (sığan kadar, `--urunler` ile seç/sırala) → atmosfer → bilgi kartı (`bilgi: true` görsel; adres/telefon/instagram/saat)
  → logo kapanışı. Klinik: hizmetler (İmplant, Ortodonti…), kasap: ürünler (Antrikot, Kuzu Pirzola…).
- `seri` de bu konseptlerle çalışır: her video farklı açılış sorusu/cümle (`kancalar` listesi döner), farklı ürün sırası ve insan/mekân planı.
- Önce `--sadece-taslak` + `onizle --kareler` ile birkaç kareye bak (yazı okunuyor mu, kırpma yüzü kesiyor mu), sonra render.

**Hazır markalar:**
| Klasör | Marka | Varsayılan | Not |
|---|---|---|---|
| `ornekkasap/` | Örnek Kasap · Ankara · siyah + altın, Marcellus / Figtree | `sehir` · `lux` ("Ankara'da et nereden alınır?") | Şehir: `sehirler/ankara.json`; stok henüz indirilmedi; saatler sitede yok (boş) |
| `ornekklinik/` | Örnek Diş Kliniği · İzmir · renk ve font marka hafızasından | `vitrin` · `klinik` ("Örnek Klinik ile tanışın" + hizmetler) | `cekimler/klinik-tanitim.mp4` (sitenin gerçek klinik videosu) ritim/sehir için; sağlık tanıtım kuralları `anlatim.yasak` |
| `orneklokanta/` | Örnek Lokanta · İzmir | `ritim` · `afis` | referans kurgu |

**Sağlık kuruluşu (klinik) videosu:** fiyat, kampanya, "en iyi/garantili/ağrısız", sonuç vaadi ve önce-sonra görüntüsü yok;
hasta görüntüsü yalnız sitede yayımlı / rızası olan. Metin "biz/siz", sakin; kurum adına ek kesmesiz ("Örnek Diş Kliniğinde").
Hukuki uygunluk kliniğin onayındadır: teslimde bunu hatırlat.

### Seri üretim (aynı müşteriden çok video)
```
python <skill>/vf.py seri <müşteri> --adet 4 --cekimler <klasör> --muzik x.mp3 [--odaklar oto|bufe,corba,sofra|yok]
  [--basliklar "BİR|ŞEHİR|EFSANESİ;EV|YEMEĞİNİN|ADRESİ;..."] [--stiller afis,zarif] [--muzikler a.mp3 b.mp3] [--urun-etiketi]
  [--sadece-taslak]
```
**Her video farklı ODAK anlatır** (seri tek video gibi görünmesin). Seriden önce, katalog ve anlar yazıldıktan sonra:
1. Kataloğa dosya başına `konu` yaz (ürün grupları: bufe, sofra, corba, tatli…; mekân: dis, salon) ve en üste
   `"kurulum": ["dis"]` (her videoda kalan, mekânı kuran konu) ile `"odaklar"` ekle:
   `{"bufe": {"ad": "Büfe ve emek", "konular": ["bufe","tatli"], "baslik_onerisi": "TENCERE|BAŞINDA|USTALIK"}, ...}`
   (mekân odağına `"diger_sahne": 4`). Başlık önerilerini markanın `anlatim` tonundan, odağa uygun yaz (3 satır, kısa, BÜYÜK).
2. `python <skill>/vf.py odak <klasör>` → `<klasör>/vf_odak_raporu.md`: konu başına güçlü an saniyesi, hangi konunun tek başına
   video taşıyabileceği (~11 sn güçlü an gerekir) ve **sonraki çekim için çekim listesi**. Malzemesi yetmeyen odağı seriye koyma
   ya da kullanıcıya rapordaki çekim listesini ver.
3. `seri` odakları sırayla dağıtır (`--odaklar oto` = katalog sırası): odak konusu +0,18 bonus ve açılış planı odaktan; kurulum ve final
   hazırlığı kalır; öteki konulardan yalnız en güçlü 2 sahne "tat" olarak girer. `--basliklar` verilmezse odağın başlık önerisi
   kullanılır. Odakta güçlü an yoksa (mekân odağı) video dış cepheyle açılır.

**Ürün etiketi:** anlara `"urun": "Mercimek Çorbası"` yazarsan `--urun-etiketi` ekranda ürün adını yazar (plan ≥ 0,85 sn, her ürün
bir kez, en çok 4, aralarında ≥ 1,5 sn, açılış planına yazılmaz). Ürün adını görüntüden tahmin ediyorsan kullanıcıya ya da menüye
doğrulat; yanlış ürün adı yayında en kötü hatadır. Fiyat için plan.json'da `"urun_etiketi": {"fiyatlar": {"Mercimek Çorbası": "90 ₺"}}`.

**Önce taslak, sonra render:** `--sadece-taslak` (yap ve seri) render etmeden plan + kurgu + `ozet.txt` üretir (her plan: zaman,
dosya, kaynak aralığı, hız, konu, an, etiket). Özeti oku; sorun yoksa `vf.py render <kurgu.json>`. `vf.py ozet <kurgu.json>` aynı
tabloyu her zaman basar. Render dakikalar sürer, taslak saniyeler: kurguyu önce tabloda düzelt.

Her video: başlık/stil/müzik listesinden sıradakini alır, her sahnenin sıradaki dosyasını kullanır, önceki videolarda kullanılan anları
cezalandırır (farklı görüntüler), aynı şarkıyı farklı yoğun bölümünden başlatır. Her videonun `cikti/qa_kesmeler.jpg` sayfasına bak;
aynı yer art arda, geri sıçrama, bulanık kare, yanlış etiket görürsen kataloğu düzelt (`kalite: 0`, `haric`, `sahne`) ve seriyi
yeniden çalıştır (tek videoyu `taslak --uzerine` ile yeniden kurmak seri tekrar cezasını eski haliyle bırakır).
Geçiş efekti (renk flaşı) yalnız **sahne değişen** kesmeye konur; aynı sahnenin iki planı arasına flaş girmez.

**Render hızı:** render motoru kareyi Python'da birleştirir (yazı, etiket, geçiş); 20 sn / 60 fps ≈ 1200 kare. Makine boşken
~1–2 dk sürer; aynı bilgisayarda başka ağır iş (eğitim, değerlendirme betikleri) çalışıyorsa 3–5 kat uzar: render yavaşsa önce
CPU yükünü kontrol et. `pip install opencv-python-headless` kurulursa kırpma/yakınlaştırma adımı ~10× hızlanır (otomatik kullanılır).
Hızlı bakış için `render --olcek 0.5` (540×960, veryfast).

## Akış (ayrıntılı / özel istekler)

### 1. Brief + fikir
Kullanıcı yalnızca "video yap" dediyse önce **3 fikir** öner (aşağıdaki fikir motoru), birini seçtir. Sonra tek mesajda eksikleri sor:
müşteri klasörü · süre (20–30 sn) · müzik · başlık/slogan · ürün adları · seslendirme isteniyor mu.

| Konsept | Yapı |
|---|---|
| `ritim` — Ritmik Tanıtım | Güçlü açılış planı → yarım vuruşlarda sert kesmeli ürün/mekân akışı → final çekimi bulanıklaşıp marka rengine boyanır, başlık satırları vuruşta patlar (BİR / ŞEHİR / EFSANESİ) → boya lekesiyle `= MARKA` bandı. (Örnek Lokanta referansının birebir yapısı.) |
| `vitrin` — Menü Vitrini | Açılış başlığı → ürün çekimleri + ad/fiyat etiketleri → adres/saat/telefon kartı → logo kapanışı. |
| `sehir_kanca` — Şehir Tanıtımı + Mekân | "İzmir'de ne yenir?" (soru) → şehir montajı (stok) + anlatım altyazısı/seslendirme → güçlü vuruşta flaş + "…Örnek Lokanta'nda!" → mekân çekimleri + etiketler → kapanış + CTA. |

| Stil | Görünüm |
|---|---|
| `afis` — Sokak Afişi | 60 fps, doğal renk, sert kesme, Bozon Black Italic + marka renginde gölge, kırmızı boyamalı başlık, `= MARKA` bandı. Esnaf, kasap, fırın, sokak lezzeti. |
| `zarif` — Sinematik Zarif | 30 fps, 60 fps kaynaktan 0,5× pürüzsüz ağır çekim (sahne içinde), yumuşak film rengi, Playfair Display italik, cam efektli etiket, logo kapanışı. Restoran, kafe, butik, premium. |
| `lux` — Altın Gece | 30 fps, 0,8×, `koyu_altin` renk (derin siyah, dolgun kırmızı), hafif vinyet/gren, Marcellus/Cormorant büyük harf aralıklı açık altın başlık, koyu şerit + altın etiket, siyah zeminde logo kapanışı. Premium kasap, steakhouse, kuyumcu. |
| `klinik` — Ferah Klinik | 30 fps, 0,85×, `ferah` renk (açık, temiz, ten korunur), gren/vinyet yok, büyük harf yok (font marka hafızasından), beyaz hap etiket (ana renk yazı), yumuşak çapraz geçiş, beyaz zeminde renkli logo kapanışı. Diş kliniği, sağlık, güzellik. |

`python <skill>/vf.py liste` → tüm konsept/stil/geçiş/hareket/katman adları.

### 2. Marka (yeni müşteri)
```
python <skill>/vf.py yeni <müşteri>                                 # klasör + marka.json şablonu
python <skill>/vf.py marka-al <web-sitesi-klasörü|logo.png|video.mp4> --hedef <müşteri>
```
`marka-al`: CSS renk değişkenleri → `renkler{ana,ikincil,koyu,acik}`, logo (webp→png), telefon/adres/saat/instagram, web fontları,
sayfa başlıkları/açıklamaları (`_kaynak_metinler`). Var olan dolu alanı ezmez (`--uzerine`). Logo/videodan k-ortalamalar paleti `_oneriler`'e.
**Sonra Claude `anlatim` alanını doldurur** (`_kaynak_metinler`den + kullanıcıdan): `ton`, `hitap` (siz/sen), `kisilik`, `ornek_cumleler`,
`yasak` kelimeler, `cta`, `anahtar_urunler`. Tüm metinler (açılış sorusu, cümleler, dönüş, etiket, CTA) bu tona göre yazılır; `yasak` kelime kullanılmaz.
Markanın fontu stili ezebilir: `"yazi": {"baslik": {"aile": ["Bozon Black Italic"]}, "*": {...tüm roller}}`. Varsayılan
stil/konsept/müzik tarifi: `"varsayilan"`. Ayrıca: `logolar{acik_zemin,koyu_zemin}` (kapanış kartı zeminine göre seçer; açık zemin
için beyaz kısımları marka rengine boyanmış logo üret), `kapanis{slogan:""}` (logo sloganı taşıyorsa), `vitrin{baslik,alt,boyut}`,
`sehir_videosu{kanca,kancalar,cumle_turleri,donus,mekan_cumleleri}`, `sehir_kodu`, `gorseller` (manifest yolu).
**Fotoğraf manifesti** `<müşteri>/gorseller/gorseller.json`: sitenin/işletmenin fotoğraflarını anlamlı adlarla kopyala, her biri
`{dosya, rol: mekan|insan|urun, urun: "sitedeki ürün/hizmet adı", ne, odak:[x,y], acilis?, bilgi?, kullan?}`. **Her görselin 9:16
kırpmasına bak** (`odak` yüzü/ürünü ortalamalı); yazılı afiş, fiyatlı etiket, başka işletmenin görüntüsü → `kullan: false`.
Site şablonundan kalma stok görsel/video (başka mekân) markaya ait değildir: kullanma.
**Web sitesi Next/Node projesiyse** `out/` ya da `dist/` eski bir şablon kalıntısı olabilir (yanlış alan adı): iletişim bilgisini
sitenin kaynak verisinden (`content/*.json|ts`, `site.json`) doğrula.
**Şehir paketi** (`sehirler/<kod>.json`): `kancalar{sektör: soru}`, `cumleler{tarih,lezzet,et,yemek,genel: [...]}`, `stok.liste`
(Commons'ta `vf.py stok` ile bulunan dosya adları, sıra = videodaki sıra), `_dogrulama`. Yalnız doğrulanmış bilgi; yıl/rakam yazma.
Var olanlar: `ankara`, `izmir`. Yeni şehir: kopyala, `vf.py stok "<şehir>"` ile ara, cümleleri yaz.

### 3. Görüntü
Önce markanın malzeme bankasına sor (anlamsal arama, sahne + saniye aralığı döner; Türkçe yaz):
```
python fabrika/fabrika.py medya ara <marka> "ızgarada köfte" --n 8 [--tur video|gorsel] [--dikey]
python fabrika/fabrika.py medya dizinle <marka>          # yeni dosya geldiyse (artımlı)
```
Yatay (16:9) çekim dikey kurguya girecekse klibe `"kadraj": "otomatik"` (yüz/hareket takipli kırpma); tabela ya da
yazı kesiliyorsa elle `"kadraj"` vermeyip ölçek/konum ver. Doğal sesi gürültülü klipte `"ses_temizle": true` (RNNoise).
```
python <skill>/vf.py analiz <müşteri>                    # envanter + kontak sayfaları (KES = kaynaktaki sahne kesmesi)
python <skill>/vf.py stok "İzmir" --tur foto            # Commons (+ PEXELS_API_KEY / PIXABAY_API_KEY varsa onlar) ara
python <skill>/vf.py stok "Oylat" --tur video --indir --hedef <müşteri>/stok/izmir --sec 1,2
python <skill>/vf.py indir <url> --hedef <müşteri>/stok/x   # yt-dlp: yalnız hakkı kullanıcıda / izinli içerik
```
Stok ararken şehir için: genel görünüm, simge yapı (cami, çarşı, saat kulesi), doğa (şelale, mağara, yayla), yerel yemek, sokak hayatı.
İndirmeden önce listeyi kullanıcıya göster. webm otomatik mp4'e çevrilir. Pexels/Pixabay anahtarı ücretsizdir (dikey video için en iyisi).

### 4. Müzik
`vf.py ritim <müzik>` → BPM, vuruşlar, ölçü başları, güçlü vuruşlar. Konseptler kendisi çağırır. Müzik videodan kısaysa daha uzun parça iste
ya da `sure`yi kısalt. `"muzik": {"dosya": ..., "giris": 12.3}` → müziğin güçlü bir yerinden başla.

### 5. Seslendirme (isteğe bağlı)
Plan: `"seslendirme": {"saglayici": "elevenlabs", "ses_id": "<voice id>", "kisma_db": -14}` + ortam değişkeni `ELEVENLABS_API_KEY`.
Cümle cümle üretilir, `<kurgu>/seslendirme/` önbelleğine yazılır (aynı metin = tekrar kredi harcanmaz). Kelime zamanları → kelime kelime
altyazı (konuşulan kelime marka renginde). Deneme için `"saglayici": "edge", "ses": "tr-TR-AhmetNeural"`. Hazır kayıt: `"saglayici": "dosya"`.
Seslendirme yoksa cümleler ~2,6 kelime/sn ile zamanlanır ve parça parça altyazı olur. `*yıldızlı*` kelime vurgu renginde.

### 6. Plan → taslak
`<müşteri>/kurgu/<proje>/plan.json` (yollar plana göre görelidir). Örnekler: `<skill>/ornekler/orneklokanta/`.

**Çekim seçme — iki yol:**
- **Otomatik (önerilen):** `"cekim_havuzu": {"kaynaklar": ["../../a.mp4", {"dosya": "../../b.mp4", "haric": [[19.2, 99]]}]}`.
  Videolar sahnelere bölünür; *kesme optimizasyonu* (dinamik programlama) her vuruş dilimine en uygun sahneyi ve sahnenin en net penceresini seçer.
  `haric`: istenmeyen aralıklar (yazılı kapanış, bulanık kısım).
- **Elle:** `"cekimler": [{"kaynak", "giris", "rol", "odak", "vurus", "etiket", "hiz", "ses"}]` — motor yine sahneye sığdırır.

ritim: `baslik` satırları, `sure`. vitrin: `acilis{kaynak,baslik,alt}`, `urunler[{ad,fiyat,cekimler}]`, `atmosfer`, `bilgi`.
sehir_kanca: `kanca`, `sehir{kaynaklar,cumleler,vurus}`, `donus[satırlar]`, `mekan{cekim_havuzu,etiketler[{metin,kaynak_aralik}],cumleler}`, `cta`.
```
python <skill>/vf.py taslak <plan.json>     # → kurgu.json + çizelge + doğrulama + konsept notları
```

### 7. Önizle → render → kontrol
```
python <skill>/vf.py onizle <kurgu.json>
python <skill>/vf.py render <kurgu.json> [--olcek 0.5] [--ad "Başlık"] [--motor vf|ec]
```
`--motor ec`: EffectCraft ile birleştirir, `cikti/<ad>.ecproj` düzenlenebilir proje kalır (karmaşık kurgu, son render,
revizyon: `fabrika/skills/kurgu/SKILL.md`). Önizleme her zaman vf ile.
Önizleme ve `qa_saniyeler.jpg` / `qa_kesmeler.jpg` sayfalarına **bak**: yazı taşıyor mu, etiket doğru yemekte mi, kesme öncesi/sonrası
istenmeyen sahne var mı. Rapor: LUFS, donma (fotoğraf ve kapanış kartı beklenen sayılır), siyah kare. En fazla 3 düzeltme turu.

### 8. Teslim
Önce kalite kapısı: `python fabrika/kalite.py <mp4>` (HATA → teslim yok) + göz kontrolü (`fabrika/skills/kalite/SKILL.md`).
Her render, MP4’ün yanına `<video>.mp4.kurgu.json` sürüm kaydını bırakır. Karşılaştırma ve gönderi taslağı bu kaydı kullanır.
MP4 yolu + 3–6 satırlık özet + doğrulanmamış bilgiler + künyeler (stok varsa) + kalite raporu. Notları `kurgu/<proje>/notlar.md`'ye yaz.

## Fikir motoru (her istekte 3 farklı fikir üret)
Markanın `anlatim`'ı, sektörü, şehri ve eldeki görüntüyle eşleştir; her fikir: başlık + açılış cümlesi + konsept/stil + neden işler.
1. **"X'te ne yenir?"** (sehir_kanca) — şehir merakı → mekân cevabı. Yerel aramalarda çok izlenir.
2. **"Sabah 6, gece 2"** — açık saatleri hikâye: sabah çorbası / öğle tenceresi / gece çorbası (ritim, üç bölüm başlığı).
3. **"Bir tabakta 5 yemek"** — aşçı tabağı / karışık tabak, her yemek bir vuruş + etiket (vitrin, afis).
4. **"Mutfaktan masaya 15 saniye"** — kazan → servis → masa → ilk kaşık (ritim).
5. **"Ustanın 3 sırrı"** — usta/aşçı yakın planları + 3 kısa altyazı (sehir_kanca yapısı, şehir yerine mutfak).
6. **"Yerel bilmece"** — "Bu çorbanın adını bilen var mı?" diye açılır, cevap sonda (yorum çeker).
7. **"Günün menüsü"** — günlük tekrar edilebilir şablon: aynı stil, değişen ürünler (vitrin; seri içerik).
8. **"Şehrin klasiği"** — tarihi yerler + "40 yıldır aynı lezzet" (sehir_kanca, zarif).
9. **"Gece açık tek yer"** — gece sokak → sıcak çorba kontrastı (renk: soğuk şehir → sıcak mekân).
10. **"Müşterinin ilk kaşığı"** — tepki odaklı; yalnız izinli/kullanıcının çektiği insan görüntüsüyle.
Hook kuralları: ilk 1 sn'de soru ya da güçlü görüntü; ilk 3 sn'de konu belli; dönüş/cevap güçlü vuruşta; sonda tek net CTA.

## Kurgu sanatı
- Referans ritim: ~100 BPM'de çekimler 0,3 / 0,6 / 0,9 / 1,5 sn (yarım vuruşun katları), toplam 25–30 sahne / 20 sn.
- Kilit bilgi (başlık, marka) oturduktan sonra en az 1 sn nefes. Yazı ≥ 1 sn (kısa) / ≥ 2 sn (cümle). Aynı anda iki yeni şey belirmez.
- Fotoğraf uzun süre ekranda kalmaz (video sahneleri kısaysa konsept videoyu kısaltır, fotoğrafı 1,6 kattan fazla uzatmaz).

## Fontlar
`<skill>/fontlar/`: Bozon ailesi (20 ağırlık), Avant Garde, Montserrat, Poppins, Playfair, DM Serif, Anton, Bebas, Archivo Black,
Unbounded, Bricolage, Caveat, Dancing Script… `vf.py fontlar` → `fontlar/katalog.jpg` (Türkçe deneme). Stil/markada `"aile"` listesine
katalog adı ("Bozon Black Italic") ya da dosya adı yazılır; Türkçe harfi olmayan font (Avant Garde, Akira, Permanent Marker) Türkçe
metinde otomatik atlanır, sıradaki aile kullanılır. Yeni font: klasöre bırak + `katalog.json`'a satır (ya da yalnız dosya adıyla kullan).
**Web’den içe alınan örnek fontlar** `fontlar/marka/`: Marcellus, Figtree, Avenir Next Cyr, Frutiger Next. Kurgu için marka hafızasındaki fontu kullan. Sitelerden gelen
woff2 doğrudan kullanılır; Google Fonts gibi alt kümelere bölünmüş fontlarda (latin + latin-ext) katalogda `"dosya": [latin, latin-ext]`
listesi yaz → motor harf harf doğru dosyayı seçer (Türkçe ş/ğ/İ latin-ext'te).

## Genişletme
Yeni stil = `stiller/<ad>.json`. Yeni konsept = `konseptler/<ad>.py` + `konseptler/__init__.py` kaydı. Geçiş/hareket/katman/renk = ilgili
modülde fonksiyon + sözlük. Kurgu şeması, kesme optimizasyonu formülleri ve masaüstü arayüz yol haritası: `README.md`.

Krediler: ses sentezi cizgi-short (MIT); kurgu kuralları browser-use/video-use; ritim yöntemi video-shotcraft fikirleri; fontların lisansları `fontlar/katalog.json`.
