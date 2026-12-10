# Video Fabrika

Markaların için **tasarım, video ve animasyon** üreten, yapay zekâ ajanlarıyla (Claude Code, Codex, Antigravity) çalışan
masaüstü stüdyo. Her markanın fontunu, rengini, tarzını, kurallarını ve öğrendiklerini **marka hafızasında** tutar;
ajanlar bu hafızayla çalışır, böylece her iş markanın kendi diliyle çıkar.

- **Panel** (Windows masaüstü uygulaması, Tauri): markalar, sohbet, Pano, Tasarım, Video, Animasyon, Web sitesi, İlham, Hafıza.
- **Video motoru** (`video-fabrika/vf.py`): gerçek çekimlerden müziğin vuruşuna oturan dikey video (Reels/TikTok/Shorts),
  kinetik yazı, altyazı, seslendirme, -14 LUFS ses.
- **Marka hafızası + MCP sunucusu** (`fabrika/`): bütün ajanlar aynı hafızayı okur ve yazar.
- **Kalite kapısı** (`fabrika/kalite.py`): ses seviyesi, siyah/donmuş kare, çözünürlük, font, baskı payı, sağlık mevzuatı.
- **Yerel yapay zekâ**: malzeme arama (metinle sahne bulma), konuşma dökümü (Whisper), otomatik dikey kadraj, gürültü temizleme.

## Kurulum

Gerekenler: Windows 10/11, Python 3.12, ffmpeg (PATH'te), [Claude Code](https://claude.com/claude-code).
Paneli derlemek için ayrıca Node.js 20+ ve Rust.

```powershell
git clone <bu depo> video-fabrika
cd video-fabrika
python -m pip install -r requirements.txt
```

Paneli derle (bir kez):

```powershell
cd panel
npm install
npx tauri build --no-bundle
```

Uygulama: `panel/src-tauri/target/release/video-fabrika-panel.exe`. İlk açılışta kurulum rehberi adım adım yol gösterir.

## Kendi markanı ekle

Panelde **Marka ekle** sihirbazı (web sitesinden, logodan ya da elle) ya da komut satırından:

```powershell
python fabrika/fabrika.py yeni benimmarkam "Benim Markam"
```

Marka klasörü (`ornekmarka/` örneğine bak):

```
benimmarkam/
  marka.json        kesin bilgiler: ad, sektör, renkler, fontlar, iletişim, logo…
  hafiza/           kimlik, stil, ton, kurallar, öğrenilenler, analizler (Markdown)
  fontlar/          markanın fontları (lisansı sende olanlar)
  ilham/            beğendiğin örnekler; ajan analiz edip stile işler
  cekimler/ muzik/ gorseller/
```

Markalar `.gitignore` ile depodan dışarıda tutulur: kendi markaların ve çekimlerin yalnız senin bilgisayarında kalır.

## Ajanlar

Claude Code bu klasörde açıldığında `AGENTS.md` / `CLAUDE.md` ve `.mcp.json` ile marka hafızasına bağlanır.
Codex ve Antigravity bağlantısı için `fabrika/BAGLANTI.md`.

## Fontlar

Depoda yalnız serbest lisanslı (SIL OFL) Google fontları var (`video-fabrika/fontlar/google`). Lisanslı fontlarını
markanın `fontlar/` klasörüne ya da `video-fabrika/fontlar/` altına kendin koy.

## Gizlilik

Anahtarlar (ElevenLabs, Pexels, Pixabay) Windows Kimlik Bilgisi Yöneticisi'nde tutulur, dosyaya yazılmaz.
Instagram / Google girişleri ayrı bir tarayıcı profilinde, yalnız senin bilgisayarında kalır.
