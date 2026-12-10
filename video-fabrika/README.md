# Video Fabrika — motor ve geliştirici kılavuzu

Gerçek çekimlerden profesyonel dikey tanıtım videosu kurgulayan, Claude skill'i olarak çalışan ve genişletilebilir kurgu motoru.
Kullanım akışı için `SKILL.md`, bu dosya mimari, kurgu şeması ve genişletme içindir.

## Mimari

```
plan.json ──(konsept + stil + müzik ritmi)──▶ kurgu.json ──(motor)──▶ kareler ──▶ H.264  ┐
                                                         └─(ses)──▶ mix.wav ──▶ -14 LUFS ┴─▶ cikti/<ad>.mp4 + QA
```

| Katman | Dosya | Görev |
|---|---|---|
| CLI | `vf.py` | `liste, yeni, analiz, ritim, taslak, onizle, render, fontlar, marka-al, stok, indir` |
| Çekim analizi | `motor/cekim.py` | sahne bölme (scdet), 10 Hz kalite eğrileri, sahneye sığdırma, **kesme optimizasyonu (DP)** |
| Marka | `motor/marka.py` | web sitesi / logo / video → marka.json (renk rolleri, font, logo, iletişim, metinler, k-ortalamalar paleti) |
| Stok | `motor/stok.py` | Wikimedia Commons (anahtarsız), Pexels, Pixabay arama/indirme + künye; yt-dlp |
| Seslendirme | `motor/seslendirme.py` | ElevenLabs (with-timestamps) / Edge TTS / hazır kayıt → mp3 + kelime zamanları (önbellekli) |
| Konseptler | `konseptler/*.py` | plan → kurgu (yapı, süre dağılımı, vuruşa oturtma, katmanlar, SFX) |
| Stiller | `stiller/*.json` | yalnızca veri: fontlar, renk, efektler, geçiş paleti, hareketler, tempo, kapanış, SFX haritası |
| Medya | `motor/medya.py` | ffprobe, envanter, kontak sayfaları (netlik/hareket ölçümü, sahne kesmeleri), video/foto çözücüler, HDR→SDR |
| Ritim | `motor/ritim.py` | spektral akı + otokorelasyon + en küçük kareler ızgara oturtma (yalnızca numpy) |
| Kompozitör | `motor/kompozit.py` | kurgu yükleme/doğrulama, kare üretimi, paralel render, önizleme kareleri |
| Hareket | `motor/hareket.py` | kamera hareketleri: (ölçek, odak kayması) = f(u, t) |
| Geçiş | `motor/gecis.py` | geçişler: f(A, B, u) → kare |
| Katmanlar | `motor/katmanlar.py` | yazı/grafik katmanları: ciz(tuval, t) |
| Yazı | `motor/yazi.py` | font bulma (fontlar/ + sistem), metin sprite'ı (gölge, kontur, sahte italik, harf aralığı, hale) |
| Renk | `motor/renk.py` | renk ayarları (ffmpeg filtreleri, çözerken uygulanır) + vinyet/gren/bant |
| Ses | `motor/ses.py`, `motor/sentez.py` | müzik + seslendirme (otomatik kısma) + doğal ses + SFX, loudnorm mastering |
| Kalite | `motor/kalite.py` | donma/siyah kare, LUFS/tepe, kesme kontrol sayfaları |

İlkeler:
- **Her kare saf bir zaman fonksiyonudur** (aynı t → aynı kare; rastgelelik yok, sabit tohum). Bu sayede render parçalara bölünüp paralel çalışır
  ve önizleme kareleri tam render ile birebir aynıdır.
- **Kurgu = veri.** Konseptler ve ileride masaüstü arayüz yalnızca `kurgu.json` üretir/düzenler; motor tek doğruluk kaynağıdır.
- **Tek kodlama:** renk ayarı ve ölçekleme kaynak çözülürken ffmpeg'de yapılır; kareler bir kez H.264'e kodlanır.
- Tüm ölçüler 1080 genişliğe göre yazılır; `--olcek 0.5` önizlemede her şey orantılı küçülür.

## kurgu.json şeması

```jsonc
{
  "surum": 1,
  "ad": "Örnek Lokanta Tanıtım",          // çıktı dosya adı (isteğe bağlı)
  "konsept": "ritim", "stil": "afis",        // stil: stiller/<ad>.json ya da sözlük
  "marka": "../../marka.json",               // ya da sözlük
  "format": {"en": 1080, "boy": 1920, "fps": 30},
  "sure": 15.04,                             // yoksa son klip/katmanın sonu
  "renk": "sicak",                           // varsayılan renk ayarı (stilinkini ezer)
  "efektler": {"vinyet": 0.16, "gren": 0, "sinema_bandi": 0, "karartma_son": 0},
  "klipler": [{
    "kaynak": "../../IMG_01.MOV",            // video ya da fotoğraf; göreli yol kurgu.json'a göre
    "giris": 2.4,                            // kaynakta başlangıç (sn)
    "bas": 0.0, "son": 1.2,                  // çıktı zaman çizgisinde (ardışık klipler bitişik)
    "hiz": 1.0,                              // 0.5 ağır çekim, 2 hızlı
    "odak": [0.5, 0.45],                     // kadraj merkezi (0..1)
    "hareket": {"tip": "itme", "guc": 0.1},  // hareket.HAREKETLER
    "gecis": {"tip": "flas", "sure": 0.2},   // BU klibe giriş geçişi; kesme anı = bas
    "renk": null, "ses": null, "ayna": false
  }],
  "katmanlar": [ {"tip": "yazi", "bas": 0.2, "son": 1.1, "metin": "...", "rol": "baslik", "konum": [0.5, 0.3], "anim": "pop"} ],
  "muzik": {"dosya": "../../muzik.mp3", "giris": 0.0, "db": 0, "giris_fade": 0, "bitis_fade": 1.0},
  "seslendirme": {"dosya": "ses.wav", "bas": 0.0, "db": 0, "kisma_db": -12},
  "sfx": [{"t": 3.0, "tur": "whoosh", "db": -12}, {"t": 5.0, "dosya": "kapi.wav", "db": -8, "vurus": 0.05}]
}
```

Geçiş zamanlaması: süre `d` olan geçiş, kesmenin (`bas`) ±d/2 penceresinde iki klibi birlikte gösterir; giden klip `son + d/2`'ye, gelen klip
`bas - d/2`'den itibaren kaynaktan okunur. `taslak`/`render` doğrulaması kaynağın yetmediği durumları bildirir (son kare donar).

### Katmanlar
| tip | alanlar |
|---|---|
| `yazi` | `metin` (\n ile satır), `rol` (stil yazı rolü), `boyut`, `konum[x,y]`, `anim` pop/dusus/kay/fade/zarif/zoom/daktilo/kelime, `anim_sure`, `cikis` fade/yok, `cikis_sure`, `hiza`, `renk`, `maks_en`, `satir_gecikme` |
| `yazi_yigin` | `satirlar[]`, `zamanlar[]` (her satırın belirme anı; vuruşlar), `konum`, `boyut`, `parilti`, `cikis_sure` |
| `etiket` | `metin`, `ek` (fiyat vb.), `konum`, `hiza` — stil `etiket` bölümü renk/animasyonu belirler |
| `alt_bant` | `baslik`, `alt`, `konum` (sol üst köşe), `boyut` |
| `bilgi` | `satirlar[[ikon, metin]]` (ikon: konum/saat/telefon/instagram), `marka_alanlari: true` (marka.json'dan doldur), `konum` |
| `altyazi` | `parcalar[[t0, t1, "metin"]]`, `konum`, `boyut`; `"stil":"animasyon"` → markanın CapCut altyazısı birebir (`marka.json › animasyon_altyazi`) |
| `alt_karartma` | altyazı arkası hafif siyah degrade; değerler `animasyon_altyazi.alt_karartma`'dan (`bas_y`, `alt_opaklik`, `giris`, `cikis`) |
| `logo` | `dosya` (yoksa marka.logo), `konum`, `en`, `anim` |
| `arka_efekt` | `bulanik` (px), `renk`, `opaklik`, `karart`, `gecis`, `cikis` |
| `golge_bant` | `merkez` (0..1 dikey), `yukseklik`, `guc`, `gecis` |
| `marka_karti` | `varyant` kayan_bant/merkez, `zemin`, `giris` boya/cakisma/kesme, `giris_sure`, `metin`, `slogan`, `alt`, `satir`, `hiz`, `logo`, `merkez` (boya lekesinin başladığı köşe) |

Renkler her yerde `"#rrggbb"` ya da `"marka.ana"` gibi marka referansı olabilir.

### Geçişler, hareketler, renkler
- Geçişler: `kesme, cakisma, flas, karartma, zoom_vurus, kaydir_sol/sag/yukari/asagi, isik, silme, boya`
- Hareketler: `sabit, itme, cekme, vurgu, nefes, el, zoom_giris, kaydir_sol/sag/yukari/asagi` (`guc` = yakınlaşma payı)
- Renkler: `yok, dogal, sicak, canli, sinematik, altin, temiz, siyahbeyaz` ya da ham ffmpeg filtre dizesi
- SFX (kodla üretilir): `whoosh, swish, pop, impact, riser, thud, stamp, ding, cash, ...` (`vf.py liste`)

## Stil dosyası (stiller/<ad>.json)
Hazır: `afis` (sokak afişi), `zarif` (sinematik), `lux` (altın gece: koyu_altin renk, Marcellus, siyah logo kartı), `klinik`
(ferah renk, büyük harfsiz grotesk, beyaz hap etiket, beyaz logo kartı; `kapanis_kucuk` rolü = açık kartta koyu küçük yazı).
```jsonc
{
  "ad": "...", "aciklama": "...", "fps": 30, "renk": "sicak", "efektler": {"vinyet": 0.16},
  "yazi": {                       // roller: baslik, bant, govde, etiket, etiket_ek, kucuk, bilgi, altyazi, kapanis_baslik, alt_bant_baslik
    "baslik": {"aile": ["Montserrat-BlackItalic.ttf", "Nunito.ttf"], "agirlik": 1000, "italik": 0.21, "renk": "#fff",
               "buyuk": true, "boyut": 150, "aralik": 0.0,
               "golge": {"renk": "marka.ana", "ofset": [4, 6], "yayilma": 0, "opaklik": 1},
               "kontur": {"renk": "#000", "kalinlik": 0}, "parilti": {"renk": "marka.ana", "opaklik": 0.35, "yaricap": 0.09}}
  },                              // ofset/yayilma/kalinlik: font boyutunun yüzdesi
  "etiket": {"dolgu": "marka.ana", "ek_dolgu": "marka.ikincil", "anim": "pop", "yaricap": null, "opaklik": 1},
  "gecisler": {"normal": "kesme", "vurgu": ["flas", "zoom_vurus"], "vurgu_her": 3},
  "hareket": {"kanca": {...}, "atmosfer": {...}, "urun": {...}, "detay": {...}, "insan": {...}, "final": {...}, "varsayilan": {...}},
  "tempo": {"birim": 0.5, "kanca": 2, "urun": 1.5, ...},          // vuruş cinsinden çekim süreleri; birim = yuvarlama adımı
  "baslik_yigin": {"konum": [0.5, 0.3], "boyut": 150, "arka": {"bulanik": 26, "renk": "marka.ana", "opaklik": 0.42}},
  "kapanis": {"varyant": "kayan_bant", "zemin": "marka.ana", "giris": "boya", "giris_sure": 0.55, "golge": "marka.koyu", "sure": 2.4},
  "sfx": {"vurgu_gecis": {"kaydir": "whoosh"}, "baslik_ilk": {...}, "baslik_satir": {...}, "kapanis_once": {...}, "kapanis": {...}, "azami": 9},
  "muzik": {"bitis_fade": 0.9}
}
```
Font `aile` listesi sırayla aranır: `fontlar/` → sistem fontları. Değişken fontlarda `agirlik` eksene uygulanır; italik olmayan fonta `italik`
eğimi sahte italik olarak uygulanır. Daha iyi tipografi için `fontlar/` klasörüne OFL lisanslı Montserrat (BlackItalic, ExtraBold, Bold, Medium)
ve Playfair Display (Regular, Italic) eklemek yeterli; stiller onları otomatik seçer.

## Kesme optimizasyonu (motor/cekim.py)

Sorun: kaynak videolar (özellikle telefonda birleştirilmiş ya da başkasının kurguladığı videolar) birçok sahne içerir. Klip bir sahne
sınırını geçerse ekranda istenmeyen ikinci çekim "yanıp söner" — ilk sürümdeki en bariz hata buydu. Çözüm iki adımlı:

**1. Sahne bölme + kalite eğrileri.** `scdet` (tam kare hızında, 240 px) sahne skorları → eşik 8 ve en kısa sahne 0,15 sn.
Her sahne için 10 Hz'de: keskinlik k(t) = Var(∇²I) (Laplace varyansı, videonun 90. yüzdeliğine bölünür), hareket h(t) = E|I_t − I_{t−1}|,
pozlama p(t) = E[I]. Siyah bant (letterbox) `cropdetect` ile bulunur ve çözücüde kırpılır.

**2. Hizalama (dinamik programlama).** Izgara g_0 = 0, g_i = t0 + i·u (u = ½ vuruş). Durum F[i][m]: g_i'ye kadar dolu, son sahne m.
```
F[j][m'] = max_{i<j, m<m'}  F[i][m] + P(i, j, m')
P = w_v·(V(g_j) − V̄)  +  w_k·Q(m', d)·d/d*  −  w_s·((d − d*)/d*)²  −  c  −  w_a·(m' − m − 1)
     d = g_j − g_i,   V = vuruş gücü (ölçü başı 1, vuruş 0.7, yarım 0.35, + müzikte vurgu 0.3),  V̄ = 0.6
Q(m, d) = max_pencere [ 0.55·min(1.2, k₁₀) + 0.25·h̄/(h̄ + 4) + 0.20·(1 − |p̄ − 120|/110) ]   (k₁₀: penceredeki 10. yüzdelik keskinlik)
kısıt:  d·hız ≤ sahne − 2·(1 kare)   — taşma ≤ %12 ise klip o oranda yavaşlatılır (göz fark etmez), küçük ceza
```
- V − V̄: kesme *sayısını* değil kesmenin vuruşa *isabetini* ödüllendirir (yoksa DP her yarım vuruşta keser).
- Q·d/d*: uzun iyi pencere iki kısa pencereden değerli; 10. yüzdelik keskinlik pencerede tek bulanık kareyi bile cezalandırır.
- m' > m: kaynak sırası korunur (çekimin anlatı sırası), atlama hafif cezalı. O(N·M²·K), 20 sn için anında.
Referans videoda (29 sahne, 0,3–1,5 sn) çıkan dağılım 0,3 / 0,6 / 0,9 / 1,5 sn — referansın kendi ritmi.

Elle verilen çekimlerde (`cekime_sigdir`) aynı kısıt uygulanır: giriş sahne içine kaydırılır, sığmazsa önce ≤%12 yavaşlatma,
sonra yarım vuruş katına kısaltma; açılan süre önce kapasitesi olan videolara, sonra fotoğraflara (en çok 1,6×) dağıtılır, yine artarsa
video kısalır. `Kurgu.dogrula()` her klibin ekranda görünen kısmını (`gorunur_son`) sahne kesmelerine karşı denetler.

**Ağır çekim kuralı:** 60 fps kaynak + 30 fps çıktı + hız 0,5 → her çıktı karesi gerçek bir kaynak karesi (kare uydurma yok, pürüzsüz).
`zarif` stili bu yüzden 30 fps + `video_hiz: 0.5`; `afis` referans gibi 60 fps + gerçek hız.

## Ham çekim, vekil ve öğrenilmiş renk

**Tek komut:** `vf.py yap <müşteri> --cekimler <klasör> [--konsept ritim --stil afis --sure 20 --baslik "BİR|ŞEHİR|EFSANESİ" --muzik x.mp3]`
→ vekiller → plan.json → kurgu.json → render + kalite raporu (`kurgu/<konsept>_<stil>_<tarih>/cikti/`).

**Vekil (motor/vekil.py).** iPhone çekimi 3840×2160 HEVC 10-bit HLG/Dolby Vision, 60 fps. `medya.probe` her videoda vekili
kendiliğinden kullanır: kısa kenar 1080, kaynak fps korunur, x264 crf 14, anahtar kare 30. Ton eşleme doğrusal ışıkta ve
küçültmeyle aynı adımda: `zscale(w,h,t=linear,npl=100) → tonemap=hable → bt709`. Vekil nötrdür; görünüm render'da eklenir.

**Renk öğrenme (motor/renk_ogren.py, `vf.py renk-ogren`).** CapCut taslağı (`draft_content.json`) her segment için ham dosyayı,
kaynak başlangıcını, hızı ve ölçeği verir → çıktıdaki t anı için ham kare: `t_ham = kaynak_başı + (t − hedef_başı)·hız`, merkezden
`1/ölçek` kırpma. Kareler bulanıklaştırılıp ±16 px kaydırma aramasıyla hizalanır (korelasyon > 0,93). Model 3. derece kanallar arası
polinom, `M = (ΦᵀΦ + λI)⁻¹ΦᵀY`; 33³ `.cube` LUT olarak yazılır ve `lut3d` ile uygulanır (`"renk": "ad"` ya da `"ad@0.7"`).
0905 kurgusunda hata (0–255) 20,5 → 6,5 (eğitimde görülmemiş kliplerde) → `renkler/capcut_sicak.cube`.

**Çekim kataloğu (motor/katalog.py, `vf.py katalog`).** Her dosyadan 5 kare; benzerlik = 0,5·max NCC(gri küçük kareler) +
0,5·histogram kesişimi (8³ renk kutusu); ≥ 0,68 olanlar birleşim-bul ile aynı sahne (0905 çekimlerinde aynı mekân 0,66–0,78,
farklı mekân ≤ 0,64). Claude `vf_katalog.json`'a anlamlı sahne, kalite, hariç aralık, `rol: final` ve `hikaye` sırası yazar.
Havuz: sahne başına en iyi dosya (`tempo.sahne_basina`), hikâye sırası, kalite bonusu 0,06·(k−3), seri üretimde önceden kullanılmış
ana −0,25. DP'de grup = kesintisiz çekim; aynı grubu art arda kullanmak w_t, atlanan grup w_a, aynı dilim uzunluğunu art arda
kullanmak w_r (0,12) cezası → 0,6 / 0,9 sn karışık ritim. Durum F[i, m, k_önceki], m2 üzerinden numpy ile vektörlü (~1 sn).

**Anlar (`vf.py anlar`, katalogda `anlar`).** Dosya içi zaman aralıkları: `ne`, `tur` (aksiyon/detay/genis/insan/dolgu),
`plan` (genis/orta/yakin/detay), `guc` 0–5. Havuz parçaları an sınırlarından bölünür (`kok` korunur → aynı çekim grubu), `dolgu`
hariç tutulur, parça bonusu 0,07·(güç−3) + aksiyon 0,05 (dosya kalitesinin yerine), güç ≥ 4 aksiyon `hiz·0,85` (en az 1,0).
DP'de ölçek dili: art arda aynı plan ölçeği w_p (0,08) cezası. Kanca: güç ≥ 4 an içinden en yüksek bonuslu olan havuzun başına
(+0,6) alınır, sahnesi montajdan çıkar. Flaş yalnız sahne değişen kesmede. Hariç aralığa değen parça atılmaz, kırpılır.
DP sonrası aynı çekimin kaynakta bitişik (boşluk ≤ 0,45 sn, birleşik hız ≤ 1,8) iki seçimi tek plana birleşir: kesintisiz kamera
hareketinde mikro atlama kesmesi olmaz. afis'te aynı çekimi art arda kullanma cezası w_t = 0,5. İlgi eğrisi: merkez renkliliği (Hasler–Süsstrunk),
pencere puanında %10'luk dilim (boş masa / sönük an düşük puan).

**Odak (motor/katalog.py `odak_*`, `vf.py odak`, `seri --odaklar`).** Dosya `konu` (yoksa sahne adının ilk parçası), katalog
`kurulum` ve `odaklar` {ad: {konular, baslik_onerisi, diger_sahne, bonus}}. `cekim_havuzu(odak=…)`: odak konusu +0,18, kurulum ve
`rol: final` dokunulmaz, öteki sahnelerden en güçlü `diger_sahne` (2) tanesi −0,10 ile kalır, gerisi çıkar. Kanca yalnız odaktan
(yoksa kanca yok). Final konusu odaktaysa hazırlık dizisi 5 plan. Rapor: konu başına güçlü an sn (güç ≥ 3, dolgu hariç), aksiyon sn,
ölçek dağılımı; odak eşiği ~11 sn; eksiklerden çekim listesi (ürün konusu: aksiyon/geniş/yakın; mekân konusu: detay/dolu mekân).
**Ürün etiketi:** an `urun` → `etiket` katmanı (≥ 0,85 sn plan, tekil, ≤ 4, ≥ 1,5 sn aralık, kanca hariç). **Taslak modu:**
`--sadece-taslak` + `ozet.txt` / `vf.py ozet` (plan tablosu: kaynak aralığı, hız, konu, an, etiket).

**Render hızı.** Kare kare Python birleştirici (PIL katmanlar + numpy efektler), parçalar paralel işçilerde (çekirdek/2, en çok 12),
her ffmpeg çözücü/kodlayıcı 2–3 iş parçacığıyla sınırlı (aşırı abonelik olmasın). Kare başına en büyük maliyetler: kırpma/
yakınlaştırma (PIL ~60 ms → OpenCV varsa ~5 ms, otomatik), çözücü + LUT, altyazı sprite'ları. `render_video(..., renk_onbellek=True)`
LUT'u dosya başına bir kez uygular (aynı çekimlerle çok render yapılacaksa). Makine başka ağır işle doluysa render 3–5 kat uzar.

**Seri üretim (`vf.py seri`).** N video; başlık/stil/müzik listeleri döner, `sahne_sirasi` her sahnenin sıradaki dosyasını seçer,
`kullanilan` önceki videoların anlarını cezalandırır, aynı şarkı farklı yoğun bölümden başlar.

**Ham çekim temposu.** Stil `tempo.video_hiz` (afis: 1,4) ham çekimi hızlandırır, `tempo.parca_sn` (2,0) uzun tek çekimi parçalara
böler: DP aynı çekimden birkaç an seçebilir. Final sahnesi bölünmemiş sahnelerden seçilir. `gecisler.flas` seçili kesmelerde
kaynak karesi gerektirmeyen renkli flaş katmanı (`renk_flas`) ekler.

## Marka şeması (marka.json)
`ad, kisa_ad, slogan, sehir, sektor, renkler{ana, ikincil, koyu, acik}, web_renkleri, logo, adres, saatler, telefon, instagram, web,
anlatim{ton, hitap, kisilik[], ornek_cumleler[], yasak[], cta, anahtar_urunler[]}, yazi{<rol>: font tanımı}, varsayilan{stil, muzik},
_kaynak_metinler, _oneriler`. `yazi` stili ezer (rol bazında ya da `"*"` hepsi). `anlatim` metin yazarken Claude'un rehberidir.
Ek alanlar: `sehir_kodu` (→ `sehirler/<kod>.json`), `logolar{acik_zemin, koyu_zemin, …}` (MarkaKarti zemin parlaklığına göre
seçer), `kapanis{…}` (plana `kapanis` olarak kopyalanır; ör. `"slogan": ""`), `vitrin{baslik, alt, boyut, konum}`,
`sehir_videosu{kanca, kancalar[], cumle_turleri[], donus[], mekan_cumleleri[], etiket}`, `gorseller` (manifest yolu),
`varsayilan{stil, konsept, muzik, muzik_tarifi}`.

### Fotoğraf manifesti (`<müşteri>/gorseller/gorseller.json`)
`{"gorseller": [{"dosya", "rol": "mekan|insan|urun|atmosfer", "urun"?, "ne", "odak": [x, y], "acilis"?, "bilgi"?, "kullan"?, "guc"?}]}`.
`vf.py yap` sehir/vitrin konseptlerinde video yoksa bunu kullanır (`_gorsel_sirasi`: açılış → ürünler, iki üründe bir
insan/mekân dönüşümlü; seri varyantı ürün ve insan sırasını döndürür). `urun` olan görsel kendi adıyla etiketlenir.

### Şehir paketi (`sehirler/<kod>.json`)
`ad, ekler{de,in,e,den}, kancalar{genel, lokanta, kasap, klinik, …}, cumleler{tarih, lezzet, et, yemek, genel}, stok{klasor,
liste[{sorgu, ad, konu}], yedek[]}, _dogrulama`. `yap --konsept sehir --stok-indir` eksik görselleri `stok.ara(sorgu, commons)`
sonucunda adı eşleşeni (`_ad_norm`) künyesiyle indirir, webm → mp4. Var olan: `ankara`, `izmir`.

### Alt küme fontları
`fontlar/katalog.json`'da `"dosya": ["x-latin.woff2", "x-latin-ext.woff2"]` → `yazi.Karma`: her harf onu içeren ilk dosyayla çizilir
(getmetrics/getlength/parça parça çizim). woff2 kapsamı brotli yoksa FreeType yoklamasıyla (.notdef karşılaştırması) bulunur.

## Genişletme
- **Yeni stil:** `stiller/afis.json`'u kopyala, değerleri değiştir. Kod gerekmez.
- **Yeni konsept:** `konseptler/<ad>.py` → `AD = "..."` ve `uret(plan, taban, kurgu_klasor) -> kurgu sözlüğü`; `konseptler/__init__.py`'de kaydet.
  Ortak yardımcılar `konseptler/ortak.py`: `Izgara` (vuruş ↔ saniye), `dagit` (süre bütçesi), `klip`, `gecis_sec`, `hareket_sec`, `SfxButce`.
  Fikirler: *önce/sonra* (ham ürün → pişmiş), *bir gün* (sabah açılış → akşam), *usta elinden* (süreç adımları + alt bantlar),
  *müşteri yorumu* (seslendirme + altyazı), *kampanya* (fiyat/indirim vurgusu + geri sayım).
- **Yeni geçiş:** `motor/gecis.py` → `def x(A, B, u, p)` + `GECISLER` + `SURELER`.
- **Yeni hareket:** `motor/hareket.py` → `def x(u, t, p) -> (olcek, dx, dy)` + `HAREKETLER`.
- **Yeni katman:** `motor/katmanlar.py` → `class X(Katman)` + `ciz(im, t)` + `KATMANLAR`.
- **Yeni renk:** `motor/renk.py` → `RENKLER["ad"] = "ffmpeg filtre dizesi"` (ya da `lut3d=dosya.cube`).
- **Yeni seslendirme sağlayıcısı:** `motor/seslendirme.py` → `def _x(metin, ayar, cikti) -> [[t0,t1,kelime]]` + `SAGLAYICILAR`.
- **Yeni stok kaynağı:** `motor/stok.py` → `def x_ara(sorgu, tur, adet) -> [sonuç]` + `ARAYICILAR`.

## Masaüstü arayüz yol haritası
Motor zaten arayüzden bağımsız: arayüz yalnızca JSON okur/yazar ve CLI'yi (ya da `motor.kompozit.kareler()` / `render_video()`) çağırır.
1. Proje paneli: müşteri klasörü seç → `analiz` → kontak sayfalarını göster, çekime tıklayıp giriş noktası seç.
2. Plan sihirbazı: konsept + stil + müzik + başlık → `taslak`.
3. Zaman çizelgesi: `kurgu.json` klipleri/katmanları sürükle-bırak; kare önizlemesi `kompozit.kareler()` (yarım çözünürlük, ~0,7 sn/kare).
4. Render kuyruğu + QA sayfaları.
Önerilen teknoloji: PySide6 (tek Python süreci, motoru doğrudan içe aktarır) ya da Tauri/Electron + yerel Python sunucusu.
Remotion Editor Starter ($600, React) incelendi: zaman çizelgesi bileşenleri hazır ama render'ı tarayıcı/Lambda tabanlı; çekim
analizi, DP kesme, HDR→SDR ve -14 LUFS zinciri bizde zaten var. Arayüz için yalnız `kurgu.json` okuyup yazan hafif bir web/PySide
zaman çizelgesi yeterli; Remotion Player ileride önizleme bileşeni olarak eklenebilir (kişisel kullanımda lisans ücretsiz).

## Bilinen sınırlar
- HEIC fotoğraflar desteklenmez (JPG'ye çevir). Değişken hız (rampa) yok, sabit `hiz` var.
- Altyazı için konuşma tanıma yok; zamanlar seslendirme sağlayıcısından (ElevenLabs/Edge) gelir ya da ~2,6 kelime/sn tahmin edilir.
- Render CPU'dadır; 1080x1920'de 5–8 kare/sn (28 çekirdek; bulanık arka planlı bölümler yavaş). 60 fps 20 sn ≈ 3–4 dk.
- Commons görüntüleri CC-BY/BY-SA: yayınlarken künye ver (`stok/.../KAYNAKLAR.md`). Bazı stok videolarda filigran olabilir — bak.

## Krediler
- `motor/sentez.py`: cizgi-short ses motoru — Burak Özer (@burakozerweb), MIT.
- Kurgu kuralları (kesme sınırında 30 ms fade, altyazı en son, kendi çıktısını denetleme): github.com/browser-use/video-use.
- Ritim ızgarası oturtma ve estetik kurallar (nefes, tam ekran darbe ≤ 3): github.com/Vincentwei1021/video-shotcraft.
- Fontlar: Google Fonts (OFL/Apache) `fontlar/google/`; Bozon, ITC Avant Garde ve `ozel/` kullanıcının kendi dosyaları (kişisel kullanım;
  Akira Expanded = demo). Lisans bilgisi `fontlar/katalog.json`.
