---
name: canva
description: Canva'da marka tasarımı — kullanıcının Canva hesabında düzenlenebilir tasarım (Instagram gönderisi/hikâyesi, afiş, broşür, menü, kapak, sunum) oluşturur, marka kitine ve şablonlarına göre doldurur, yeniden boyutlandırır, görsel üretir/arka plan kaldırır, PNG/PDF dışa aktarır. Canva bağlayıcısı (Canva MCP araçları) ya da Canva eklentisinin skill'leri (canva-*) ile çalışır; markanın font/renk/tarzı hafızadan gelir. "Canva'da yap", "Canva tasarımı", "düzenlenebilir tasarım", "marka şablonundan", "Canva'ya aktar", "sosyal medya boyutlarına çevir" isteklerinde kullan. Baskıya hazır PDF/X gerekiyorsa tasarim skill'i (DesignCraft).
---

# Canva tasarımları

- **Ne zaman Canva:** kullanıcı düzenlenebilir dosya istiyorsa, ekibiyle Canva'da paylaşacaksa, şablon/marka kiti
  kullanılacaksa ya da hızlı sosyal medya seti gerekiyorsa. Baskı (taşma payı, PDF/X, gömülü font) → tasarim skill'i.
- **Araçlar:** Canva bağlayıcısı (`search-designs`, `create-design`, `create-design-from-brand-template`, `autofill-design`,
  `edit-design`, `resize-design`, `generate-image`, `remove-background`, `upload-asset-from-url`, `export-design`,
  `list-brand-kits`). Canva eklentisi kuruluysa (`canva-*` skill'leri: instagram-post, create-flyer, brand-check,
  resize-for-social-media, social-media-campaign, bulk-create …) önce onların adımlarını izle.
- **Akış:** Kural 0 (`marka_ozeti`: font, renk, logo, ton, kurallar) → Canva'da markanın marka kiti var mı (`list-brand-kits`)?
  yoksa renk/fontu hafızadan elle uygula ve kullanıcıya marka kiti kurmayı öner → tasarım → `export-design` (PNG/PDF) →
  dosyayı `<marka>/tasarim/canva-<tarih>/` altına indir → kalite skill'i (`fabrika/kalite.py`).
- **Kurallar:** Örnek Klinik fontu Bozon (Canva'da yoksa kullanıcıya yükletmesini söyle, başka font seçme). Her markanın tarzı
  kendine; Örnek Lokanta afiş tarzı başka markaya taşınmaz. Sağlık markasında fiyat/kampanya/önce-sonra yok.
- **Kredi:** Canva yapay zekâ üretimi "soğuma"ya girebilir; aralıklı üret, olmazsa tarayici skill'i (Flow) ile görsel üret.
- Paylaşma/yayınlama (Canva'da herkese açık link, sosyal medyaya gönderme) yalnız kullanıcı isteyince.
