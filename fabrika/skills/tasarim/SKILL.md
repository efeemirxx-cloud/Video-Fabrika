---
name: tasarim
description: Marka tasarımı: broşür, afiş, menü, katalog, kartvizit, sosyal medya gönderisi/hikâyesi, baskı PDF'i. Markanın hafızasındaki tasarım sistemine (font, renk, ızgara, aile kuralları, ikon dili) göre DesignCraft'ta betikle üretir (baskıya hazır PDF/X: taşma payı, kesim işaretleri, gömülü font) ya da istenirse Canva'da düzenlenebilir tasarım açar. "Broşür yap", "afiş tasarla", "menü", "Instagram gönderisi", "baskıya hazır PDF", "aynı seriden bir tane daha", "tasarım ailesi" isteklerinde kullan.
---

# Tasarım

**Kural 0:** `istek_coz` / `python fabrika/fabrika.py ozet <marka>` → sonra mutlaka `<marka>/hafiza/stil.md › Tasarım`,
`kurallar.md`, `ogrenilenler.md` ve `ilham/tasarim/`. Font ve renk yalnız hafızadan; yoksa sor. Son adım **kalite** skill'i.

## 1. Brief (eksikse sor, en fazla 3 soru)
Format ve ölçü (DL 100×210, A5, 1080×1350, 1080×1920…), baskı mı dijital mi, adet/seri, metin kimden (kullanıcı mı
yazıyor, terimleri kim onaylıyor), aynı ailenin önceki işi var mı.

## 2. Motor
- **DesignCraft (varsayılan):** betikle üretilir, tekrar üretilebilir, aile tutarlılığı kodda durur; PDF/X, taşma payı,
  kesim işaretleri, gömülü font. Örnek Klinik broşür sayfası Canva'daki hedefle neredeyse aynı çıktı (2026-12-09).
- **Canva (claude.ai bağlayıcısı):** kullanıcı Canva'da düzenlemek isterse ya da markanın Canva şablonu varsa.
- **VectorCraft:** logo/ikon vektör işi (henüz denenmedi; kullanmadan önce küçük testle doğrula).

## 3. DesignCraft ile üretim
Örnek üretici: `ornekklinik/kurgu/_tasarim_motor_testi/dc_sayfa.py` (sabitler mm cinsinden, MM = 72/25,4 ile noktaya çevrilir).
Onaylanan bir aile, üreticisi ve fontlarıyla `<marka>/sablonlar/<aile>/` altına alınır; yeni sayfa aynı üreticiden çıkar.
```
designcraft-cli script <betik.txt> --in <belge>.designcraft --save --export
```
Betik: satır başına `komut.id {json}`, `$N.yol` önceki sonuca başvurur.

Tuzaklar (ölçülerek bulundu):
- **Koordinat ve sayfa ölçüsü NOKTA** (mm × 72/25,4). `units` ayarı yalnız cetveli değiştirir.
- **Fontlar:** belgenin yanındaki `Document Fonts/` klasöründen yüklenir → önce boş belgeyi kaydet, sonra `--in` ile aç.
  `font.list` ile ağırlıkların (Book, DemiBold, Bold, ExtraBold) yüklendiğini doğrula.
- **Sönük renk:** baskı amacı saydamlık karışımını CMYK yapar → `edit.transparencyBlendSpace {space:"rgb"}` (dijital).
  Baskıda canlı RGB renkler (ör. nane #60E0B0) CMYK dışında kalır: kullanıcıyı uyar, prova iste.
- `[Paper]` beyaz, `[None]` boş dolgu/çizgi. Kesikli çizgi: `object.stroke {type:{kind:"dashed", pattern}}`.
- Görsel: `place.load {path, embed}` + `place.drop {x, y, rect}`; `object.fittingOptions`.
- Dışa aktarım: `file.exportPdf {path, bleed, marks:{crop, bleed}}` (baskı) + taşmasız dijital PDF + 300 dpi PNG önizleme.

## 4. Tasarım ilkeleri (bütün markalar)
- Izgara ve ritim önce: kutu yükseklikleri ve satır sayıları ailede sabit (Örnek Klinik: gövde tam 4 satır, kutular büyümez).
- Metin doğal Türkçe, kısa; terimler markanın onaylı yazımıyla. Tireleme kapalı, satır sonunda tek kelime yok.
- İkon: tek ikon dili (çizgi kalınlığı, köşe). Açık lisanslı kaynak (Healthicons CC0, Tabler MIT) + lisans dosyası
  çıktının yanında. Markanın kendi ikon kütüphanesi yoksa bu eksik kullanıcıya söylenir.
- Bir markanın tarzı başka markaya taşınmaz.

## 5. Çıktı
`<marka>/kurgu/<iş_adı>/`: kaynak belge (.designcraft), `*_baski.pdf`, `*.pdf` (dijital), `*_300dpi.png`, üretici betik.
`python fabrika/kalite.py <klasör>` → HATA yoksa göz kontrolü → kalite raporuyla teslim.
Kullanıcının onayladığı karar → `fabrika.py kural`, gözlem → `fabrika.py ogren` (`--kim "<ajan adı>"`).
