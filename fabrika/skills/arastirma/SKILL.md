---
name: arastirma
description: Marka için içerik araştırması ve konu üretimi: Instagram (markanın ve rakiplerin hesapları, reels izlenmeleri, yorumlar), Google Search Console (aranan sorgular, sayfalar), Google Trends, yerel gündem ve mevsim (İzmir, Ankara), sektör mevzuatı. Bulguları marka hafızasına analiz olarak kaydeder ve panelin Video bölümünün okuduğu konu listesini (konular.json) üretir. "Ne paylaşalım", "konu bul", "Instagram'a bak", "Search Console analizi", "trend araştır", "rakipler ne yapıyor", "mevzuatı araştır" isteklerinde kullan.
---

# Araştırma → konu

**Kural 0:** `istek_coz` / `fabrika.py ozet <marka>`; önceki analizler `<marka>/hafiza/analizler/` (aynı işi tekrar yapma,
üstüne koy). Çıktı her zaman iki şeydir: **analiz** (hafızada) + **konular** (üretime giden liste).

## Kaynaklar ve yöntem
- **Instagram:** Claude'un tarayıcısında kullanıcının oturumuyla; yalnız okunur (beğeni, takip, yorum, mesaj YOK).
  Markanın son 30 gönderisi/reels'i: tür, açılış (ilk 2 sn), süre, izlenme/beğeni/yorum, en iyi ve en kötü 3'ü ve nedeni.
  Rakip ve yerel hesaplar: kullanıcının adını verdikleri ya da açıkça aynı sektör/şehirdekiler; kişisel hesap derlenmez.
- **Google Search Console:** tarayıcıda, kullanıcının oturumu. Son 3 ay: sorgular (gösterim, tıklama, sıra), yükselen
  sorgular, sayfalar. Sorular ("implant ne kadar sürer", "izmir'de ne yenir") video konusudur.
- **Trendler ve yerel gündem:** Google Trends (il bazında), mevsim, bayram, yerel etkinlik; tarihiyle.
- **Mevzuat (sağlık):** yalnız resmi kaynak (Resmî Gazete, Sağlık Bakanlığı, TDB); madde numarası ve tarihiyle.
  Hukuki yorum yapılmaz, risk listesi çıkarılır; karar kliniğindir.
- Her bulgu kaynağı ve tarihiyle yazılır; sayı uydurulmaz, ölçülemeyen "tahmin" diye işaretlenir. Kaynak metinler
  özetlenir, uzun alıntı yapılmaz.

## Kayıt
1. Analiz: MCP `analiz_kaydet` (tür: instagram / search_console / trend / mevzuat / rakip) ya da
   `python fabrika/fabrika.py analiz <marka> "<başlık>" <md dosyası> --tur <tür> --kim "<ajan adı>"` → `<marka>/hafiza/analizler/<tarih>_<tür>_<başlık>.md`.
   Yapı: Özet (5 madde) · Veriler (tablo) · Ne işe yarıyor · Ne işe yaramıyor · Öneriler.
2. Kalıcı ders (ör. "yemek yakın planıyla açılan videolar en çok izlenen") → `fabrika.py ogren <marka> "…" --kaynak "<analiz>"`.
3. **Konular:** `<marka>/kurgu/konular.json` (panel Video › Konular okur; varsa üstüne ekle, aynı konuyu tekrar yazma):
```json
{"guncelleme": "2026-12-09", "konular": [
  {"id": "k-2026-12-09-1", "baslik": "İzmir'de kışın ne yenir?", "neden": "Search Console: 'izmir kış yemekleri' +240% (3 ay)",
   "acilis": "İlk 2 sn: buharı tüten çorba yakın plan + soru yazısı", "konsept": "sehir_kanca", "bolum": "video",
   "kaynak": "hafiza/analizler/2026-12-09_search_console_kis.md", "oncelik": 1, "durum": "öneri"}]}
```
   `konsept`: video-fabrika konsepti (ritim_tanitim, vitrin, sehir_kanca = şehir tanıtımı + mekân) ya da serbest; `acilis`: ilk 2 saniyede ne görünür/yazar; `bolum`: video / tasarim / animasyon;
   `durum`: öneri → onaylandı → üretimde → yayında (panel ve ajan günceller).
4. Kullanıcıya: en güçlü 3 konu, her birinin nedeni (veriyle) ve açılışı; sağlık markasında mevzuat riski işaretli.
