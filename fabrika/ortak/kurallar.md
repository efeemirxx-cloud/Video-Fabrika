# Ortak kurallar (bütün markalar, bütün ajanlar)

## Hafıza
- Bir marka için tasarım, video ya da animasyon işine başlamadan önce o markanın özetini oku (MCP `marka_ozeti` ya da
  `python fabrika/fabrika.py ozet <marka>`). Hafızada yazanı uygula; yazmıyorsa sor, tahmin etme.
- Kullanıcının verdiği her yeni bilgiyi ve kararı hemen kaydet: kesin bilgi → `marka.json` (alan_guncelle, kaynağıyla),
  kural/karar → `kurallar.md` (kural_ekle), gözlem → `ogrenilenler.md` (ogrenilen_ekle). Sohbette kalan bilgi kaybolur.
- Kaynağı belli olmayan bilgi "onay bekliyor" diye işaretlenir; kullanıcı onaylayınca kaynak "kullanıcı" olur.

## Marka tarzı
- **Her marka kendi tarzında.** Bir markanın tarzı başka markaya uygulanmaz.
- **Fontları kullanıcı belirler** ve markanın `fontlar/` klasörüne koyar. Web sitesinden ya da görselden font tahmin etme.
- Renk, logo, iletişim bilgisi yalnız kullanıcıdan / markanın kendi kaynağından. Bilinmeyen boş kalır.

## Kalite
- Ölçüt kullanıcının kendi işleri: keskin, net, detaylı. "AI slop" yok.
- Yayına girecek ürün/hizmet adı, fiyat, unvan, tarih doğrulanmadan yazılmaz.
- Ses: -14 LUFS, tepe ≤ -1 dBTP. Seslendirme metinle karşılaştırılarak kontrol edilir.

## Araçlar ve erişim
- Web işleri (Instagram, Search Console, Google Flow) fabrika tarayıcısında kullanıcının kendi oturumuyla yapılır; şifre girilmez.
- Kullanıcının kaynak dosyaları değiştirilmez; çıktılar `<marka>/kurgu/` ya da ilgili çıktı klasörüne.
