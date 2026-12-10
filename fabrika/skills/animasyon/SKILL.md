---
name: animasyon
description: Marka animasyonu: yapay zekâ ile üretilen karakterli/sahneli klipler (Google Flow, tarayıcıdan kullanıcının oturumuyla) ve hareketli grafik (logo animasyonu, kinetik yazı, bilgi grafiği; EffectCraft ya da vf katmanları). Karakter ve sahne tutarlılığını prompt kütüphanesiyle korur, klipleri kurgu skill'iyle birleştirir. "Animasyon yap", "Flow ile video", "karakterli anlatım", "logo animasyonu", "hareketli grafik", "bilgilendirme animasyonu" isteklerinde kullan.
---

# Animasyon

**Kural 0:** `istek_coz` / `fabrika.py ozet <marka>` → `<marka>/hafiza/stil.md › Animasyon`, `ilham/animasyon/`,
`kurallar.md`. Son adım **kalite** skill'i; birleştirme **kurgu** skill'i.

## İki yol

**Uçtan uca iş** (araştırmadan teslime, tam/yarı otomatik) `uretim` skill'iyle başlar; bu skill onun animasyon aşamasıdır.

**A) Yapay zekâ klipleri (Google Flow).** Kullanıcı Örnek Klinik animasyonlarını Flow ile üretip CapCut'ta birleştirdi; Claude
Flow'u tarayıcıdan kullanarak iyi sonuç aldı. API yok: Claude'un tarayıcısında, kullanıcının oturumunda çalışılır
(oturum açmayı kullanıcı yapar, ücretli işlem ve onay kullanıcıya sorulur).
1. Karakter/sahne kartı: her karakter için sabit tanım (yaş, saç, kıyafet, renk paleti markadan) + referans görsel.
   Kart `<marka>/ilham/animasyon/karakterler.md` ve görselleri yanında; her prompt kartı birebir tekrarlar.
2. Senaryo → sahne listesi (sahne başına 1 eylem, 4–8 sn), her sahnenin promptu ve ayarları (model, oran 9:16, süre).
3. Üret, her sahneden en az 2 aday; adayları kare kare incele (el, diş, yüz, yazı bozulması → ele).
4. Seçilenleri indir → `<marka>/kurgu/<iş>/klipler/`; promptları ve kullanılan ayarları `prompts.md` olarak yanına yaz.
   Araçlar: istemler `python fabrika/flow_plan.py istem <marka> senaryo.json` (karakter kartının `## Flow (EN)` bölümünden;
   kart: `<marka>/ilham/animasyon/karakterler.md` — üç markada var), aday seçimi `python fabrika/flow_plan.py sec <klipler>`.
   Altyazı zamanı: replikleri zamansız yaz, `fabrika.py altyazi-zamanla kurgu.json --yaz`. Bu komut zamanları günceller ve varsa tam satır vurgusunu korur. Hızlandırılmış klipte (1.1–2×)
   klibin sesi perde korunarak kalır (CapCut gibi). Seslendirme/karakter sesi: `marka.json › ses_profili`
   (Örnek Klinik: Oguz Ay anlatıcı, 0802'de Sam / Berkay Ozboler / Tessa — roller onay bekliyor; Kasap: Feronia kapanış anonsu,
   diyalog klibin kendi sesi). ElevenLabs'te ses ADIYLA çağrılır, kimlik kitaplıktan bulunur.
5. Kurgu skill'iyle birleştir, ses -14 LUFS. **Altyazı kullanıcının CapCut animasyonlarıyla BİREBİR** (aşağıda).

## Altyazı: CapCut'taki ile birebir (Örnek Klinik, Örnek Lokanta, Örnek Kasap)
Ölçüler kullanıcının kendi CapCut projelerinden alındı (font, boyut, renk, gölge, konum, altta siyah degrade, parça
süresi) ve markanın hafızasında: `marka.json › animasyon_altyazi` + `hafiza/stil.md › Animasyon`. Skill'de sayı yok;
değerleri her seferinde hafızadan oku. Markada `animasyon_altyazi` yoksa kullanıcıya sor, başka markanınkini kullanma.
- kurgu.json'a `"tur":"animasyon"` yaz; altyazı katmanı `{"tip":"altyazi","stil":"animasyon","parcalar":[[t0,t1,"metin"],…]}`.
  `stil:animasyon` font/boyut/renk/gölge/konum/satır genişliğini markadan alır; katmanda `aile`, `renk`, `golge`, `kontur`
  verme (kalite kapısı HATA verir). Kelime kelime vurgu ve giriş animasyonu yok, düz kesme.
- Altyazı arkası hafif siyah: `{"tip":"alt_karartma","bas":0,"son":<kapanış başı>}` (degrade değerleri markadan).
  Kapanış kartı/logo bölümünde karartma ve altyazı olmaz.
- Parçalar konuşmayla eşzamanlı, markadaki süre aralığında; küçük harfle cümle düzeni, nokta yok, konuşma dili korunur.
- Vurgu yalnız markada `vurgu_renk` varsa (Şehir: anahtar kelime sarı, `"*İzmir'de* ne yesek acaba ?"`; Örnek Kasap:
  marka adı, "Usta", ürün öbeği sarı, satırda ≤ 2 öbek, ek beyaz kalır `"tabii ki *Örnek Kasap*'den"`; Örnek Klinik: yok).
  Kural metni `animasyon_altyazi.vurgu_kurali`, öbek sınırı `vurgu_obek_maks`.
- fps, geçiş, klip hızı, müzik seviyesi, efekt sesleri ve kapanış: `animasyon_altyazi.kurgu`.
- Teslimden önce `python fabrika/kalite.py <mp4>`: "animasyon altyazısı" kontrolü bu kuralların hepsini denetler.

**B) Hareketli grafik.** Logo açılışı, kinetik yazı, ikonlu bilgi kartı: EffectCraft (şekil/yazı katmanı, anahtar kare,
maske, efektler; `.ecproj` düzenlenebilir kalır) ya da basit işler için vf katmanları (`yazi`, `etiket`, `marka_karti`).
Hareket eğrileri yumuşak (ease), süreler okunur; marka rengi ve fontu dışında öğe yok.

## Tutarlılık ve kalite
- Karakter sahneden sahneye aynı (yüz, saç, kıyafet, oran); değişirse sahne yeniden üretilir, kurguda saklanmaz.
- Fizik ve ışık sahneler arasında tutarlı; ani stil sıçraması yok.
- Sağlık markası: animasyonda da önce-sonra, sonuç vaadi, korku dili yok; tedavi gösterimi bilgilendirici ve doğru
  (hekim onayı gerekir).
- Öğrenilen her prompt kalıbı/ayar → `fabrika.py ogren <marka> "…"`; kalıcı stil kararı → `stil.md › Animasyon`.
