---
name: uretim
description: Tek istemle uçtan uca içerik üretimi — araştırma → konu → senaryo → müzik → malzeme (çekim, web'den stok video, Google Flow klipleri) → kurgu/animasyon → kalite kapısı → teslim. Diğer skill'leri (arastirma, tarayici, animasyon, video-fabrika, kurgu, kalite) en verimli sırayla zincirler; iki mod: TAM OTOMATİK (yalnız müziği sorar, sonuna kadar gider) ve YARI OTOMATİK (her aşamada durur, kullanıcı onaylar ya da revize ister). "Bu haftanın içeriğini yap", "Örnek Kasap için video çıkar", "araştır ve animasyon yap", "baştan sona", "tam otomatik", "yarı otomatik", "kendin karar ver, üret" isteklerinde ve markaya serbest bir üretim isteği geldiğinde kullan.
---

# Üretim hattı (orkestra)

Bu skill iş yapmaz, **işi sıraya koyar**: her aşamada ilgili skill'i açıp uygular, sonucu iş kaydına yazar. Marka bilgisi
skill'de değil hafızadadır (Kural 0). Kayıt: `python fabrika/fabrika.py uretim …` (panel aynı kaydı okuyup hattı,
kontrol noktalarını ve müzik sorusunu kart olarak gösterir).

## 0. Başlangıç (her işte)
1. `istek_coz` (yoksa `fabrika.py istek "<istek>"`) → marka, bölüm, özet. Markayı kullanıcıya yeniden anlattırma.
2. **Mod:** panel mesajındaki `[Panel bağlamı — … · mod: tam|yarı otomatik]`; yoksa istekten ("tam otomatik", "bana sorma"
   → tam; "her adımda göster", "kontrol edeyim" → yarı). Belirsizse **yarı**.
3. **Tür:** istekte "video" / "animasyon" yazıyorsa o; yazmıyorsa `otomatik` (karar §2'de, araştırmadan sonra).
4. `fabrika.py uretim baslat <marka> "<istek>" --mod tam|yari --tur video|animasyon|otomatik` → `id` (bundan sonra
   her aşama: `fabrika.py uretim asama <id> <aşama> surer|kontrol|tamam|atlandi|hata --ozet "…" [--cikti yol …]`).
5. `fabrika.py uretim hazirlik <marka> --tur <tür>` → eksikler. **Engel** (kim: kullanıcı, durum: eksik) varsa ve o aşamaya
   gerçekten gerekiyorsa: hangi aşamanın etkilendiğini söyle, **o aşamayı atla** (`atlandi`, nedeniyle) ve elindekiyle
   devam et; işi durdurma. Ör. Instagram girişi yok → Instagram analizi atlanır, Search Console/trend/önceki analizlerle
   gidilir. Şifre isteme, girişi kendin yapma; kullanıcıya hangi girişin eksik olduğunu teslimde tek satırla hatırlat.

## 1. Sıra ve verimlilik (aşamalar)
| # | Aşama | Skill | Verimli yol |
|---|---|---|---|
| 1 | arastirma | `arastirma` (+ `tarayici`) | Son 14 gün içinde aynı türde analiz varsa **yeniden araştırma**, üstüne yalnız yeni veriyi ekle. Instagram + Search Console + trend paralel düşünülür; rakipler `marka.json › rakipler`, yoksa 3 aday öner (yarıda sor, tamda yalnız analizde kullan, hafızaya yazma). |
| 2 | konu | `arastirma` | `kurgu/konular.json`'da `durum: öneri` olan iyi bir konu varsa onu kullan. Yeni konu: gerekçe (veri) + ilk 2 sn açılış. Yarıda 3 konu sun; tamda en yüksek öncelikliyi seç ve nedenini yaz. |
| 3 | senaryo | `kurgu` / `animasyon` | Video: sahne listesi + ekran yazıları + süre (markanın kurgu ölçüleri). Animasyon: markanın hikâye yapısı (`stil.md › Animasyon`), diyalog = altyazı parçaları, sahne başına 4–8 sn, Flow istemleri karakter kartıyla: senaryoyu `senaryo.json`'a yaz → `python fabrika/flow_plan.py istem <marka> senaryo.json` (kartın `## Flow (EN)` tarifleri her sahneye birebir; `prompts.md` + `flow_plan.json`). Seslendirme gerekiyorsa ses markanın `ses_profili`'nden (`"profil": "anlatici"`, `"marka": "<kod>"`). |
| 4 | muzik | bu skill | **Her iki modda da kullanıcıya sorulur** (§3). Tam otomatikte soru işin EN BAŞINDA sorulur ki cevap beklerken araştırma sürsün. |
| 5 | malzeme | `video-fabrika` / `tarayici` / `animasyon` | Önce markanın kendi çekimleri — senaryonun her sahnesi için `fabrika.py medya ara <marka> "<sahne>"` (sahne + saniye aralığı), sonra web stok (§4), en son Flow. Animasyonda Flow klipleri: sahne başına 2 aday (`klipler/s01_a.mp4`, `s01_b.mp4` …) → `python fabrika/flow_plan.py sec <klipler>` en iyisini seçer (bozuk yazı, el/yüz erimesi, netlik, replik varsa konuşma); `yeniden_uret` işaretli sahneyi bir kez daha üret. |
| 6 | kurgu | `video-fabrika` / `kurgu` | Önce yarım çözünürlük önizleme (`vf.py render kurgu.json --olcek 0.5`) + `VF_KALITE_HIZLI=1` ile `kalite.py <önizleme> --marka <kod> --format 540x960` (1080×1920 son çıktı için, diğer ölçülerde önizlemenin gerçek boyutunu ver); onaydan (ya da tamda hızlı kapı temizse) sonra son render (`--motor ec` gerekiyorsa). Animasyonda altyazı `stil:animasyon` + `alt_karartma` (markanın CapCut ölçüsü); replikleri zamansız yaz (`"parcalar": ["Usta!", …]`) → `python fabrika/fabrika.py altyazi-zamanla kurgu.json --yaz` konuşmaya oturtur. |
| 7 | kalite | `kalite` | Önce `python fabrika/gonderi.py taslak <mp4> --marka <kod>` ile açıklamayı hazırlayıp doldur, sonra `gonderi.py kapak <mp4>` ile kapağı ve 3:4 önizlemeyi hazırla. Tam kapı `python fabrika/kalite.py <mp4> --marka <marka> --kaydet` ile yanındaki gönderi metnini de denetler. HATA varsa düzelt → yeniden render → yeniden kapı (en çok 3 tur; olmazsa nedenini yaz ve dur). Revizyonsa `--karsilastir önceki yeni`. Göz kontrolü (qa sayfaları) atlanmaz. |
| 8 | teslim | bu skill | Denetlenen MP4, gönderi metni ve kapak. Çıktı yolu, kalite özeti, kullanılan müzik/stok lisansları, atlanan aşamalar ve eksik girişler. Konu `durum: üretimde → yayında` kullanıcı söyleyince. |

Aşama başında `surer`, bitince yarıda `kontrol`, tamda `tamam` yaz. Çıktısı olan aşamada `--cikti` ver (analiz .md,
konular.json, senaryo.md, kurgu.json, önizleme mp4, qa_saniyeler.jpg, son mp4): panel bunları kartta gösterir.

## 2. Video mu, animasyon mu? (tür: otomatik)
- **Animasyon:** konu bir hikâye/diyalog ise ("et nereden alınır?", "dişçiye gitmekten korkan…"), markanın kendi çekimi
  yoksa ya da konu çekilemeyecek bir şeyse; markada `animasyon_altyazi` ve karakter kartı varsa ilk tercih.
- **Video:** yer, ürün, mekân, menü, şehir konusu ("İzmir'de ne yenir?") ve markanın yeterli çekimi (≥ 6) ya da iyi web
  stoğu varsa. Daha hızlıdır (Flow yok); verimlilik eşitse videoyu seç.
- Araştırma açıkça birini gösteriyorsa (ör. markanın en çok izlenen 5 reels'inin 4'ü animasyon) veri kazanır. Kararı ve
  nedenini `konu` aşamasının özetine yaz.

## 3. Müzik sorusu (her iki modda)
1. `fabrika.py uretim muzik <marka> --tur <tür>` → numaralı seçenekler (markanın müzik klasörü, markada daha önce
   kullanılanlar, indirilenlerden benzerleri; süre ve BPM ile).
2. Kullanıcıya sor — kısa ve numaralı: `Hangi müziği kullanalım? 1) … (2:20, 115 BPM, 1120'de kullanıldı) 2) … 3) …
   · "kendin seç" · ya da yeni müzik yükle`. İş kaydına da yaz:
   `fabrika.py uretim asama <id> muzik kontrol --soru "Hangi müziği kullanalım?" --secenek '{"etiket":"…","yol":"…"}' …`
   (panel seçenekleri dinlenebilir kart olarak gösterir; kullanıcı seçince sohbete "Müzik: <yol>" gelir).
3. Cevap gelene kadar müziğe bağlı olmayan aşamalarla devam et (araştırma, konu, senaryo, malzeme). Kurguya müziksiz başlama.
4. "Kendin seç" → puanı en yüksek olan. Seçilen müzik markada yeni ise `muzik_gecmisi`ne ekle
   (`fabrika.py alan <marka> muzik_gecmisi '[…]' --kaynak "kullanıcı"` — eski listeyi koruyarak). Seviye markanın kurgu ölçüsünden
   (`animasyon_altyazi.kurgu.muzik` / stil.md › Video).

## 4. Web'den malzeme (stok video)
- `cd video-fabrika && python vf.py stok "<sorgu>" --tur video --adet 12` → aday listesi (Wikimedia Commons anahtarsız;
  Pexels/Pixabay anahtarı panel › Ayarlar › Bağlantılar'dan). Dikey ve ≥ 1080 olanı seç; sorguyu Türkçe + İngilizce dene
  ("Ankara", "Ankara city", "grilled meat close up").
- İndir: `python vf.py stok "<sorgu>" --tur video --indir --sec 1,3 --hedef ../<marka>/stok/<konu>` (her dosyanın yanına
  `<dosya>.lisans.json`, klasöre `KAYNAKLAR.md` künyesi yazılır; teslimde listelenir). Yalnız bu lisanslı kaynaklardan; başka sitelerden video indirme.
- Kullanıcının verdiği bir bağlantı varsa ve hakkı kendisindeyse `vf.py indir <url> --hedef …`.
- Markanın kendi çekimi her zaman stoktan önce gelir; stok yalnız şehir/doku/ara plan için, ürün ve mekân yerine geçmez
  (sahte "bizim dükkân" görüntüsü yok).

## 5. Kontrol noktaları (YARI OTOMATİK)
Her aşamanın sonunda: kaydı `kontrol` yap, kullanıcıya **tek ekranlık özet** ver ve dur (turu bitir):
- Ne yapıldı (2–4 madde), çıktı yolları (önizleme, kare sayfası), varsa seçenekler numaralı.
- Son satır: `Onaylıyor musun, yoksa neyi değiştireyim?`
Kullanıcı "onay / devam / tamam" derse sonraki aşama; "revize: …" derse aynı aşamayı nota göre yeniden yap ve yine
kontrolde dur (`fabrika.py uretim onay` kaydını panel yazar; sohbetten gelirse sen `asama … surer` ile devam et).
Hızlı aşamaları birleştirebilirsin (araştırma + konu tek kontrol; malzeme + önizleme tek kontrol) ama **konu, senaryo,
önizleme ve son render** ayrı ayrı onaylanır.

## 6. TAM OTOMATİK
- Yalnız müzik sorulur (en başta). Geri kalan kararları sen ver ve her kararın nedenini aşama özetine yaz.
- Yine de **durup sor:** sağlık markasında mevzuat şüphesi, ücretli işlem (Flow kredisi biterse vb.), kullanıcı girişi
  gereken ve atlanamayan aşama, kalite kapısı 3 turda geçmezse, hafızada "onay bekliyor" işaretli bilgiyi kullanmak gerekirse.
- Bitince tek teslim mesajı (§1 › teslim) + panelde hat kartı.

## 6b. Bildirim, haftalık otopilot, yayın ölçümü
- Bir aşama `kontrol`/`hata` olunca (ya da soru sorulunca) Windows bildirimi kendiliğinden gider (`uretim asama`); kullanıcı
  panelde değilken de haber alır. Kapatmak: `~/.videofabrika/ayar.json › "bildirim": false`.
- **Haftalık otopilot:** `fabrika.py uretim otopilot <marka> --gun pzt --saat 09:00 [--tur video|animasyon|otomatik]` (ya da Pano › Üretim hattı › "Her
  hafta otomatik üret"). Windows Görev Zamanlayıcısı'nda tam otomatik iş; müzik sorusu yerine **son onaylanan müzik**
  (her çalışmanın başında yeniden seçilir); o da yoksa müzik aşamasında durur ve bildirim gider. Hiçbir şey yayınlanmaz. Kurmak kullanıcının
  isteğiyle olur (kalıcı görev); `--sil` kapatır.
- **Yayın kaydı:** kullanıcı "paylaştım" deyince `fabrika.py uretim yayin <marka> <mp4> --url <gönderi>` → 3 gün sonra sonuçları
  fabrika tarayıcısıyla okuyup (`uretim yayin-olcum`) hafızaya öğrenilen yazan görev planlanır; sonraki konu seçimi bunu kullanır.
- Müzik aşaması bitince seçilen dosyayı `uretim asama <id> muzik tamam --cikti <dosya>` ile yaz (otopilot bunu "son müzik" sayar).

## 7. Kurallar
- Font, renk, tarz, altyazı ölçüsü, kapanış: yalnız hafızadan. Her marka kendi tarzında; başka markanın ölçüsünü kullanma.
- Örnek Klinik: fiyat, kampanya, üstünlük, sonuç vaadi, önce-sonra yok; senaryo aşamasında `kurallar.md › Mevzuat`tan geç.
- Kullanıcının kaynak dosyasını değiştirme; çıktılar `<marka>/kurgu/<iş>/`.
- Öğrendiğini yaz: kullanıcının revize notu kalıcı bir tercihse (`"altyazılar biraz daha büyük olsun"`) →
  `fabrika.py kural <marka> "…"` / `ogren`; tek seferlikse yalnız o işte uygula.
- `kim` alanına kendi adını yaz.
