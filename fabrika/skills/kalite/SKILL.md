---
name: kalite
description: Video Fabrika'nın kalite kapısı. Her marka çıktısını (video, reels, broşür/PDF, afiş, sosyal medya görseli, animasyon, seslendirme metni, altyazı, gönderi metni) teslimden ÖNCE denetler; "AI slop"u (yapay zekâ kalıbı metin, anlamsız efekt, bulanık/titrek kare, uydurma bilgi, yanlış font/renk) ve marka/mevzuat ihlalini yakalar. Otomatik denetim (fabrika/kalite.py: -14 LUFS, siyah/donmuş kare, çözünürlük, gömülü ve markaya ait font, 300 dpi, taşma payı, sağlık mevzuatı, markada kayıtlı olmayan telefon) + göz kontrolü + kalite raporu. "Teslim et", "bitti mi", "kontrol et", "kaliteye bak", "yayına hazır mı", "gönder" anlarında ve tasarım / video-fabrika / animasyon / kurgu skill'lerinin son adımında MUTLAKA kullan.
---

# Kalite kapısı

Ölçüt kullanıcının kendi işleri: keskin, net, ayrıntılı, markaya sadık. Kullanıcı bir çıktıyı açtığında düzeltmesi
gereken bir şey görüyorsa kapı çalışmamıştır. **Kapıdan geçmeyen iş "bitti" diye sunulmaz**; sunulacaksa neyin
eksik kaldığı açıkça yazılır.

## 1. Otomatik denetim (her çıktıda)

```
python fabrika/kalite.py <dosya|klasör> [--marka <ad>] [--format 1080x1920] [--kaydet]
echo "metin" | python fabrika/kalite.py - --marka <ad>       # gönderi metni, seslendirme metni, altyazı
```
Windows: `PYTHONIOENCODING=utf-8`. Marka, dosya marka klasörünün altındaysa kendiliğinden bulunur. `--kaydet` panelin
okuduğu `<dosya>.kalite.json`'u yazar. **HATA → teslim yok, düzelt ve yeniden denetle. UYARI → tek tek bak, kararını
raporda yaz.**

Ne yakalar: çözünürlük/fps/pix_fmt, -14 LUFS ±1 ve tepe ≤ -1 dBTP, siyah ve donmuş kare, ses akışı; PDF'te gömülü olmayan
font, markanın fontu dışında font (`marka.json › yazi`), 300 dpi altı görsel (baskı), 3 mm altı taşma payı; metinde
(videonun kurgu.json'undaki bütün ekran yazıları dahil) yapay zekâ kalıpları, tekrar, Baş Harfleri Büyük başlık, uzun
tire, ünlem/emoji yığını, bozuk "i̇", sağlık mevzuatı (fiyat, kampanya, ücretsiz, en iyi/tek/lider, garanti, ağrısız,
önce-sonra), markada kayıtlı olmayan telefon/web/Instagram.

Ek kontroller (`fabrika/kalite_ek.py`, videoda kare örnekleyerek; `VF_KALITE_HIZLI=1` ile atlanır):
- **Animasyon altyazısı** (`"tur":"animasyon"`, `stil:animasyon` ya da `animasyon/` klasörü): markanın CapCut'tan ölçülen
  özelliğine (`marka.json › animasyon_altyazi`) birebir uyum: stil:animasyon, ezilmiş font/renk/gölge, boyut aralığı,
  yükseklik, alt_karartma var ve altyazıları kapsıyor mu, parça süresi, satır uzunluğu, nokta, BÜYÜK harf, vurgu kuralı, fps.
- **Reels güvenli alan:** yazının alt kenarı %88'in altında (HATA), %85'e yakın (UYARI), üst %6, sağ düğme sütunu.
- **Profil ızgarası:** 9:16 açılış yazısı %13.5–%86.5 içinde; 4:5 görselde 3:4 kırpılan kenar şeridinde ayrıntı yok.
- **Türkçe harf:** kullanılan fontta ı İ ğ Ğ ş Ş ç Ç ö Ö ü Ü ve metnin her harfi var mı; font bulunamıyorsa HATA (motor
  sessizce yedek fonta düşer).
- **Kontrast:** zemin kutusu olmayan yazıların arkasında zemin açık mı (kare örneği, oran < 2.2:1 UYARI, < 1.6:1 HATA).
- **Marka rengi kayması:** kapanış kartında / görselde markanın rengine yakın ama aynı olmayan baskın renk (ΔE 5–18).
- **Bulanık / titrek kare:** ≥ 1 sn süren netlik düşüşü (tek örneklik geçiş bulanıklığı sayılmaz); kare-kare yön değiştiren
  sarsıntı (düzgün kaydırma/zoom sayılmaz).
- **Seslendirme:** ortak yerel Whisper ile döküm yapılır. Model yoksa denetim UYARI olarak işaretlenir. ElevenLabs Speech-to-Text yalnız kullanıcı açıkça isterse `VF_KALITE_BULUT_STT=1` ile kullanılabilir. Döküm
  senaryo.txt / kurgu.json › seslendirme.metin / altyazı metniyle karşılaştırılır: uyum < %85 ya da yanlış duyulan isim HATA.
- **Yazım:** sık yapılan hatalar (herşey, yada, orjinal, tabiki…), marka adının Türkçe harfsiz ya da bir harf yanlış yazılışı.
- **Ses ve senkron:** kurgu.json'dan konuşma (seslendirme + sesi açık klipler) ve müzik ayrı yeniden kurulur. Başta
  > 0.5 sn sessizlik, son 80 ms'de hâlâ ses (kesik bitiş), clipping; konuşma müziğin < 6 dB üstündeyse HATA, < 10 dB UYARI.
  Altyazı her konuşma bölümü başlarken ±0.25 sn içinde açılmalı; konuşmasız altyazı ve altyazısız konuşma raporlanır.
  Hız değişiminde ses perdesi korunur. Animasyonda sesli klip susturulmuşsa UYARI verilir.
- **İlk saniye ve süre:** ilk kare siyahsa HATA. İlk kare düz renkse veya ilk saniyede hareket ve yazı yoksa UYARI. Süre < 6 sn ya da > 90 sn ise UYARI.
- **Dışa aktarım:** bit hızı (1080×1920'de ≥ ~5 Mbps), H.264/AAC 48 kHz, bt709 renk etiketi (primaries/transfer/matrix),
  tv aralığı, ≤ 60 fps, sabit kare hızı, faststart. vf motoru etiketi `ses.py › _renk_etiketi` ile yazar.
- **Logo:** `marka.json › logo/logolar` kapanış ve kartlarda SIFT ile aranır (beyaz zeminde beyaz logo görünmez, bu
  normaldir); logo beklenen yerde yoksa, eninin %18'inden küçükse ya da çevresi kalabalıksa UYARI.
- **Seride tekrar:** aynı üretim partisi (aynı konsept + gün, s01→s02→s03 ardışık, ≤ 20 dk) videolarıyla aynı açılış
  çekimi ya da %30'dan çok ortak çekim → UYARI. Aynı numaranın eski sürümleri kardeş sayılmaz.
- **YZ klip bozulması** (Flow/Veo klipleri): kaynak klipten 3 kare Windows OCR (Türkçe) ile okunur; aynı klipte ≥ 2
  karede tekrar eden anlamsız yazı UYARI. Hareket dengelendikten sonra bölgesel ani biçim/doku sıçraması (el, yüz, diş
  eriyor mu) UYARI; kesme ve klip başı/sonu sayılmaz. Bulgu çıkarsa kareye bakıp gerekirse sahneyi yeniden üret.
- **Revizyon karşılaştırma:** `python fabrika/kalite.py --karsilastir önceki.mp4 yeni.mp4` → yan yana kareler
  (`<yeni>.karsilastirma.jpg`) + her iki MP4’ün `.kurgu.json` sürüm kaydı varsa ekran yazısı farkı. Revizyon teslim edilirken kullanıcıya bu pano gösterilir.
  Panelde: Video › Çıktı › **Önceki sürümle karşılaştır** (önceki sürümler `fabrika.py surumler <video>` ile bulunur:
  aynı çıktı klasörü + aynı konsept/seri numarasının eski üretimleri; açılır listeden başka sürüm seçilebilir).
- **Gönderi metni:** videonun yanında `<video-adı>.gonderi.md` varsa kapı onu da denetler (`fabrika/gonderi.py`): 2200 karakter,
  ilk satır ≤125, 3–8 etiket (12 üstü uyarı, 30 üstü hata), tekrar eden etiket, başka markanın etiketi, kayıtlı olmayan
  telefon/hesap/web, yapay zekâ kalıpları, sağlık markasında mevzuat. Kapak: `gonderi.py kapak <mp4>`.
- **Altyazı metni ↔ söylenen** (Whisper, yerel): altyazı satırının yarısından azı konuşmada geçiyorsa UYARI "altyazı
  metni" — yazım hatası, değişmiş replik ya da yanlış satır. Kelime zamanlaması `altyazi-zamanla` ile yeniden oturtulur.
- **Açılış profili** (ilk 2.5 sn): ilk kesme, hareket, ilk yazının belirme anı, yüz sayısı BİLGİ olarak yazılır; kesme
  yok + hareket düşük + yazı 1 sn'den geç ise UYARI "ilk 2.5 sn durağan" (izleyici ilk saniyelerde kaydırır).
- **Önce-sonra görsel tespiti** kullanıcı kararıyla eklenmedi (2026-12-10); Örnek Klinik'de önce-sonra yasağı göz
  kontrolünde ve metin taramasında kalır.

## 2. Göz kontrolü (otomatik denetim bunları göremez)

Dosyayı gerçekten aç ve bak; "render bitti" kalite demek değildir.

**Video** — `cikti/qa_saniyeler.jpg` (her saniye) ve `qa_kesmeler.jpg` (her kesmenin iki yanı) sayfalarını oku; şüpheli
anı tam boy kare olarak çıkarıp bak.
- Her kesme ritimde mi, kaynakta istenmeyen ikinci çekim görünüyor mu, kesme bir hareketin ortasını mı bölüyor?
- Kadrajda kesilmiş kafa/ürün, odak dışı ya da titrek kare, siyah bant, yanlış yöne bakan ayna var mı?
- Yazı: her harf okunuyor mu (zemin kontrastı), Reels arayüzünün altında kalmıyor mu (otomatik kontrol alt %12'yi ve sağ
  düğme sütununu denetler; markanın CapCut altyazıları merkezde %78–79'dadır, bu ölçü geçerlidir), ekranda okumaya
  yetecek kadar kalıyor mu (≈ 0,3 sn/kelime, en az 1 sn)? Türkçe karakterler (ğ ü ş ı İ ö ç) doğru fontla mı?
- Renk: ten ve yemek doğal mı, klipler arası renk sıçraması var mı?
- Ses: müzik bitişi kesik mi, seslendirme yazıya dökülüp metinle karşılaştırıldı mı (yanlış okunan isim/sayı)?

**Tasarım / PDF / görsel** — 300 dpi PNG'ye çevir, metin bloklarına yakınlaşarak bak.
- Hizalar ızgaraya oturuyor mu, kenar boşlukları eşit mi, satır sonunda tek kalmış kelime ya da tirelenmiş kelime var mı?
- Aile tutarlılığı: aynı serinin önceki işleriyle başlık ölçüsü, kutu yüksekliği, ikon dili aynı mı (Örnek Klinik broşür
  sistemi: `ornekklinik/hafiza/stil.md › Tasarım`)?
- Baskı: CMYK'da sönükleşecek renk (ör. nane yeşili #60E0B0) uyarıldı mı, kesim işaretleri ve taşma payı var mı?

**Animasyon** — altyazı kullanıcının CapCut işiyle yan yana konunca aynı mı (font, boyut, gölge, altta hafif siyah
degrade, Şehir'de sarı anahtar kelime): `qa_saniyeler.jpg`'yi markanın eski animasyonundan bir kareyle karşılaştır. Karakter/nesne sahneler arasında aynı mı (biçim, renk, oran), hareket fiziği tutarlı mı, AI üretiminde
el/diş/yazı bozulması var mı? Bozuk kare tek bile olsa düzeltilir ya da kesilir.

## 3. "AI slop" yasakları (bütün markalar)

- Uydurma bilgi yok: ürün/hizmet adı, fiyat, unvan, tarih, telefon, adres yalnız `marka.json` ve hafızadan.
- Genel geçer reklam dili yok ("eşsiz deneyim", "hayalinizdeki", "uzman kadromuz sizi bekliyor"): her cümle o markaya özgü,
  somut bir şey söyler (yemeğin adı, tedavinin ne yaptığı, mahalle, saat).
- Sebepsiz efekt yok: her geçiş, parlama, zoom bir vuruşa ya da anlama bağlı. Kullanıcı istemedikçe stok "glitch",
  "lens flare", rastgele parçacık yok.
- Kullanıcının tarzı korunur: markanın stil.md'si ve beğenilen işler (`ilham/`) ölçüttür; şablon görünümü kabul edilmez.
- Bir markanın tarzı başka markaya taşınmaz.

## 4. Marka ve sektör

- Teslimden önce `<marka>/hafiza/kurallar.md` baştan sona okunur (yalnız mevzuat değil, kullanıcı kararları da).
- **Örnek Klinik (sağlık):** `kurallar.md › Mevzuat ve sektör` maddesi maddesine geçilir; risk raporu teslimle birlikte verilir,
  hukuki uygunluk kliniğin onayındadır. Terimler hekim onaylı yazımla (onley ve endokron, lamine, topikal flor).
- "Onay bekliyor" kaynaklı bilgi kullanıldıysa raporda söylenir.

## 5. Kalite raporu (teslim mesajının sonunda, kısa)

```
Kalite: GEÇTİ | BAK | GEÇMEDİ
- Otomatik: 0 hata, 2 uyarı (… ve neden kabul edildiği)
- Göz kontrolü: kesmeler, yazılar, renk, ses … (bakılan dosyalar)
- Marka/mevzuat: … (sağlık markasında madde madde)
- Açık kalan: … (yoksa "yok")
```

## 6. Öğren

Kullanıcı teslimden sonra bir hata bulduysa kapı onu kaçırmıştır: düzelt, sonra aynı hatayı bir daha yakalayacak şekilde
`fabrika/kalite.py`'a kontrol ekle ya da bu dosyaya madde yaz, ve hafızaya işle
(`python fabrika/fabrika.py ogren <marka|ortak> "…" --kaynak "kullanıcı" --kim "<ajan adı>"`).
