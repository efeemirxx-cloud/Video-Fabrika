---
name: web-sitesi
description: Markanın web sitesini revize etme — panelin "Web sitesi" bölümünden ya da sohbetten gelen istekleri (metin, görsel, fiyat/menü güncelleme, yeni sayfa, SEO, mevzuat, mobil düzen, hız) markanın kendi site projesinde (marka.json › site_proje: klasör, teknoloji, bilgi dosyası, yerel önizleme portu) uygular, yerelde tarayıcıda doğrular, yayın paketi (zip) hazırlar. Örnek Klinik (Next.js, site-projesi), Örnek Kasap (statik derleme), Örnek Lokanta (statik HTML). "Siteyi revize et", "sitede şunu değiştir", "fiyatları güncelle", "siteye ekle", "SEO", "site zip'i hazırla", "yayına hazırla" isteklerinde kullan.
---

# Web sitesi revizyonu

1. **Kural 0:** `marka_ozeti` + `dugum_oku "marka.json#site_proje"` + markanın en yeni site analizi
   (`hafiza/analizler/*_site_*.md` › Açık işler). Site klasöründeki kurallar dosyalarını oku (`site_proje.kurallar`,
   ör. site-projesi `AGENTS.md`, `DESIGN_GUIDELINES.md`). Bilgiler (telefon, adres, saat) `site_proje.bilgi_dosyasi`nda:
   tek yerden değiştir, sayfalara kopyalama.
2. **Önce durum:** `git status` — commit edilmemiş değişiklik varsa kullanıcıya söyle; büyük işten önce "önce mevcut durumu
   commit edeyim mi?" diye sor (zamanlanmış görevde commit etme, raporda yaz).
3. **Uygula:** en küçük değişiklik; markanın tasarım dili ve fontu (hafızadan). Görsel gerekiyorsa tarayici skill'i (Flow)
   ya da canva skill'i; görseller WebP, doğru boyut, `alt` metni.
4. **Doğrula:** yerel sunucu (`python fabrika/fabrika.py site-sun <marka>` → http://localhost:<port>/) + tarayıcıda
   masaüstü (1440) ve mobil (390) ekran görüntüsü; kırık link/görsel taraması; Next.js'te tip kontrolü.
5. **Sağlık markası (Örnek Klinik):** fiyat, kampanya, önce-sonra, hasta yorumu widget'ı, "en iyi/garanti/ağrısız" yok;
   `ornekklinik/hafiza/kurallar.md › Mevzuat`. Hukuki metinlere içerik uydurma (hukukçu onayı).
6. **Yayın:** commit, zip ve yükleme **yalnız kullanıcı isteyince**. Zip: statik çıktı en üst seviyede; Cloudflare Pages
   tek dosya sınırı 25 MB. Örnek Klinik: canlı alan adı için derle (`ornekklinik.com`), demo derlemesini (`out/`) gerçek adrese
   koyma. Netlify/Cloudflare'e kullanıcı kendisi yükler.
7. **Hafızaya yaz:** yapılanı ve açık kalanı markanın site analizine ekle (`fabrika.py analiz <marka> "Web sitesi — <konu>"
   <md> --tur site`), kalıcı kararlar `fabrika.py kural`. Panelin Web sitesi bölümü "Açık işler"i bu analizden okur.
8. Teslimden önce kalite skill'i (metin kalıpları, mevzuat, telefon/adres tutarlılığı).
