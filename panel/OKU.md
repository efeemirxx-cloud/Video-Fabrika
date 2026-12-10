# Video Fabrika paneli (masaüstü uygulaması)

Tauri 2 (Rust kabuk + Windows'un WebView2 penceresi). Tarayıcıda açılmaz; kendi penceresi olan bir `.exe`.

## Çalıştırma
`panel/src-tauri/target/release/video-fabrika-panel.exe`

## Derleme
Gerekenler: Rust (rustup), Visual Studio 2022 Build Tools (C++), Node.js.
```
cd panel
npm install
npm run derle        # = tauri build --no-bundle → target/release/video-fabrika-panel.exe
npm run gelistir     # geliştirme modu (değişiklikleri yeniden derler)
```
`cargo` bulunamadı hatasında terminal PATH'i eski kalmıştır: yeni terminal aç ya da
`$env:PATH = "$env:USERPROFILE\.cargo\bin;$env:PATH"`. Arayüz dosyaları exe'ye gömülür; `ui/` değişince yeniden derle.

## Yapı
- `ui/` — arayüz (index.html, app.css, app.js; paketleyici yok, exe'ye gömülür)
- `src-tauri/src/main.rs` — Rust kabuk: marka listesi (diskten), `fabrika.py` komutları, Claude ajanı (`fabrika/ajan_kopru.py
  --stdio`) yönetimi ve olay akışı, dosya açma, açılış süresi
- `onizleme/` — yalnız geliştirme: sahte Tauri ile tarayıcıda görsel kontrol (`.claude/launch.json` › panel-onizleme)

## Ekranlar
- İlk açılış: kurulum (isim, yapay zekâ). Ayarlar `localStorage` › `vf.ayar` (kullanıcının WebView verisi, repoda değil).
- Açılış: solda markalar (sürükle-bırak sıra, + Marka ekle sihirbazı), ortada selam + istek kutusu + model seçici →
  `istek_coz` → marka + bölüm ekranına gider, isteği Claude'a yollar. Ayarlar: profil, yapay zekâ, markalar (sil/geri al), görünüm, sistem.
- Çalışma: en solda ikon çubuğu (ana sayfa, markalar, bölümler, ayarlar), solda Claude sohbeti, ortada tuval:
  Pano / Tasarım / Video / Animasyon → durum, Claude'un planı, adımlar (araç çağrıları), öneriler, marka kiti,
  onay bekleyenler, bölüm tarzı, kullanılan dosyalar · Hafıza → bilgi ağacı + içerik · İlham → ilham klasörleri + görseller.

## Ajan
Sohbet Claude Desktop'un Claude Code motorunu kullanıcının oturumuyla çalıştırır (API anahtarı yok). Model (Opus 5.5 /
Sonnet 5.5) ve çaba (medium/high/xhigh) seçilir; her sohbet kendi oturum kimliğiyle sürer, geçmiş sohbetler panelde.
İzin "okuma": marka hafızası, okuma, web · "genis" (Ayarlar): + yazma, Bash, skill. Render ilerlemesi `.ilerleme.json`'dan okunur.
Günlük: `fabrika/.panel_ajan.log`.
