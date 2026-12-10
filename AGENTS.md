# Video Fabrika — bütün ajanlar için çalışma kuralları

Bu klasör, markaların için tasarım, video ve animasyon üreten "Video Fabrika"dır. Claude Code, Claude Desktop, Codex,
Antigravity ve yerel ajanlar AYNI marka hafızasını kullanır.

## 1. Önce hafıza (Kural 0)
Kullanıcı bir markayı andığında markayı ona yeniden anlattırma. İşe başlamadan önce markanın hafızasını oku:

- MCP bağlıysa (sunucu adı `video-fabrika`): `istek_coz` → marka, bölüm, tam özet ve bilgi ağacı gelir.
  Ayrıntı için `dugum_oku` (ör. `hafiza/stil.md#Animasyon`, `marka.json#renkler`). Tek marka için `marka_ozeti`.
- MCP yoksa komut satırı:
  ```
  python fabrika/fabrika.py istek "kullanıcının isteği"
  python fabrika/fabrika.py ozet <marka>
  python fabrika/fabrika.py agac <marka>
  python fabrika/fabrika.py dugum <marka> "hafiza/stil.md#Video"
  ```

Her marka proje kökünde kendi klasöründedir: `marka.json` (kesin bilgiler) + `hafiza/` (kimlik, stil, ton, kurallar,
öğrenilenler, analizler) + `ilham/` + `fontlar/`. Örnek: `ornekmarka/`. Yeni marka: panelde **Marka ekle** ya da
`python fabrika/fabrika.py yeni <kod> "<Marka adı>"`. Ortak kurallar: `fabrika/ortak/`.

## 2. Kesin kurallar
- **Font, renk, tarz hafızadan.** Hafızada yoksa kullanıcıya sor; TAHMİN ETME. Kaynağı "onay bekliyor" olan bilgiyi
  kullanmadan önce sor.
- **Her marka kendi tarzında.** Bir markanın tarzı başka markaya uygulanmaz.
- **Sağlık markaları** (sektörü klinik, diş, hastane…): fiyat, kampanya, üstünlük, sonuç vaadi, önce-sonra yok; kalite kapısı
  bunu sektörden anlar. Teslimden önce markanın `hafiza/kurallar.md` › Mevzuat listesi üzerinden geç.
- Kullanıcının kaynak dosyalarını değiştirme; çıktılar `<marka>/kurgu/` ya da ilgili çıktı klasörüne.
- "AI slop" yok: her çıktı kullanıcının kendi işi kadar keskin olmalı; teslimden önce kendin kontrol et.

## 3. Öğrendiğini hemen yaz
Kullanıcı yeni bir bilgi, karar ya da düzeltme verdiğinde aynı anda hafızaya işle (eski sürüm otomatik saklanır):
- kesin bilgi → `marka_alani_guncelle` / `fabrika.py alan <marka> <alan> <değer> --kaynak "kullanıcı"`
- kural/karar → `kural_ekle` / `fabrika.py kural <marka|ortak> "…"`
- gözlem → `ogrenilen_ekle` / `fabrika.py ogren <marka|ortak> "…" --kaynak "…"`
- uzun inceleme (Instagram, Search Console, trend, mevzuat) → `analiz_kaydet`
- MCP yazma araçları güvenilen yerel stdio başlatıcısında `--yaz` ile açılır (`.mcp.json`).
- `kim` alanına kendi adını yaz ("Claude Code", "Codex", "Antigravity"…).

## 4. Skill'ler (iş türüne göre oku; marka bilgisi skill'de değil hafızadadır)
| İş | Skill |
|---|---|
| Tek istemle uçtan uca (araştır → konu → senaryo → müzik → malzeme → kurgu/animasyon → kalite → teslim) | `fabrika/skills/uretim/SKILL.md` |
| Hızlı tanıtım videosu, seri üretim | `video-fabrika/SKILL.md` |
| Karmaşık kurgu, referansa birebir | `fabrika/skills/kurgu/SKILL.md` |
| Broşür, afiş, menü, sosyal medya görseli, baskı PDF | `fabrika/skills/tasarim/SKILL.md` |
| Flow klipleri, hareketli grafik | `fabrika/skills/animasyon/SKILL.md` |
| Instagram / Search Console / trend / mevzuat → konu | `fabrika/skills/arastirma/SKILL.md` |
| Tarayıcıda Instagram, Google Flow, Search Console | `fabrika/skills/tarayici/SKILL.md` |
| Canva'da düzenlenebilir tasarım | `fabrika/skills/canva/SKILL.md` |
| Markanın web sitesi revizyonu (marka.json › site_proje) | `fabrika/skills/web-sitesi/SKILL.md` |
| **Her teslimden önce** | `fabrika/skills/kalite/SKILL.md` + `python fabrika/kalite.py <çıktı>` |

## 5. Araçlar
- Video motoru: `video-fabrika/vf.py` (skill: `video-fabrika/SKILL.md`). Tek komut: `python video-fabrika/vf.py yap <marka>`.
- Kalite kapısı: `python fabrika/kalite.py <dosya|klasör>`; HATA varsa teslim yok.
- Üretim hattı: `fabrika.py uretim hazirlik|muzik|baslat|asama|onay|durum`. Müziği kullanıcıya sor.
- Yerel yapay zekâ (modeller `~/.videofabrika/modeller/`): malzeme bulma `fabrika.py medya ara <marka> "…"`,
  konuşma dökümü `fabrika.py konusma dok <dosya>`, otomatik dikey kadraj (`"kadraj": "otomatik"`), gürültü temizleme (`"ses_temizle": true`).
- Web'den stok video: `vf.py stok "<sorgu>"` (Commons anahtarsız; Pexels/Pixabay anahtarı panel › Ayarlar › Bağlantılar).
- Instagram, Search Console, Google Flow: fabrika tarayıcısı (`fabrika.py tarayici ac`; giriş bir kez kullanıcı tarafından). Şifre girme.
- Seslendirme: ElevenLabs; teslimden önce sesi yazıya döküp kontrol et; ses -14 LUFS.
- Takvim / zamanlanmış görev: `python fabrika/takvim.py planla <marka> "<istem>" --zaman 2027-01-10T15:00`.
- Panel ajan bağlantıları: `fabrika/BAGLANTI.md`.
