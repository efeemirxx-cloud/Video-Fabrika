---
name: kurgu
description: Karmaşık video kurgusu ve motor seçimi. Kullanıcının kendi çekimlerinden ya da bir referans videodan (ör. CapCut'ta yaptığı bir kurgu) aynı ritimde, aynı efektlerle, kare kare ölçülerek kurgu yapar; vf (hızlı, kurgu.json) ile planlar, EffectCraft'ta (anahtar kare, maske, 300+ efekt, düzenlenebilir .ecproj) birleştirir. "Bu videonun aynısını yap", "CapCut'taki gibi kurgula", "şu efekti ekle", "maskeli geçiş", "kurguyu düzelt", "hız rampası", "karmaşık kurgu", "revizyon", "efektli reels" isteklerinde kullan. Basit tanıtım videosu tek komutla çıkacaksa önce video-fabrika skill'i.
---

# Kurgu: plan vf'de, birleştirme EffectCraft'ta

**Kural 0:** marka hafızası (`istek_coz` / `python fabrika/fabrika.py ozet <marka>`), sonra `<marka>/hafiza/stil.md › Video`.
Son adım her zaman **kalite** skill'i (`fabrika/skills/kalite/SKILL.md`).

## Motor seçimi (2026-12-09 ölçümü: `fabrika/ARTCRAFT_ANALIZ.md › Test sonuçları`)

| | vf (`--motor vf`) | EffectCraft (`--motor ec`) |
|---|---|---|
| Ne için | hızlı tanıtım, seri üretim, önizleme | karmaşık kurgu, referansa birebir, revizyon |
| Referansa benzerlik (0905) | iyi | **en yakın** (başlıkta SSIM 0,90 / ΔE 3,7) |
| Ajan sonradan düzenler mi | kurgu.json'u yeniden render | `.ecproj` açılır: katman, anahtar kare, maske, efekt eklenir |
| Hız | çok çekirdekli, hızlı | tek süreç; vekillerle ~7–8 kare/sn, ham 4K HEVC ile ~1 kare/sn |

Kural: **taslak ve önizleme vf'de, son render ve her türlü ince iş EffectCraft'ta.** FilmCraft elendi (yavaş, uzak).

## Akış

1. **Brief + referans.** Referans video varsa önce ölç, tahmin etme: kesme zamanları (kare kare), her klibin kaynak noktası
   ve hızı, ölçek/kadraj, flaş/bulanıklık eğrileri, yazı giriş-çıkışları. Örnek ölçüm seti:
   `orneklokanta/kurgu/_motor_karsilastirma/karar.json` (+ `*_olc.py`). Ölçtüğünü kurgunun yanına `karar.json` olarak yaz.
2. **Çekimler.** `python video-fabrika/vf.py katalog <klasör>` (sahne kesmeleri, hareket, en iyi anlar),
   `vf.py anlar` / `vf.py odak`. Kaynakta sahne kesmesini geçen klip kullanılmaz.
3. **Plan → kurgu.json** (şema: `video-fabrika/SKILL.md`). Kesmeler müziğin vuruşuna (`vf.py ritim`), yazılar okunur sürede.
4. **Önizleme:** `vf.py render kurgu.json --olcek 0.5` → qa sayfalarına bak, kullanıcıya göster.
5. **Son render:** `vf.py render kurgu.json --motor ec --ad <ad>` →
   `cikti/<ad>.mp4` + `cikti/<ad>.ecproj` (+ `_varliklar/`, `.komutlar.json` = projeyi kuran komutların kaydı).
   Eşleme: klipler vekil + vf renk önbelleğiyle (aynı renk), hareket ölçek/konum anahtar kareleriyle (vf'nin kadraj
   hesabıyla birebir), `renk_flas` → Multiply düz renk, `arka_efekt` → ayar katmanında Gaussian Blur + düz renk,
   yazı/etiket/logo → vf çizer, siyah/beyaz zemin farkından alfa → ProRes 4444 bindirme; alttaki görüntüyü kullanan
   katman ve 'kesme' dışı geçişler o pencerede vf'de pişirilir. Ses vf'de (-14 LUFS).
6. **İnce iş (EffectCraft MCP):** `.ecproj`'u aç, ekle, kaydet, yeniden render al:
   ```
   effectcraft-cli mcp --empty --automation-read-root <kurgu klasörü> --automation-write-root <kurgu klasörü>
   → open_project · get_comp · add_effect · add_keyframe · set_property · execute_command(mask.new, layer.*) · save_project
   effectcraft-cli render <x>.ecproj --comp kurgu --out <x>.mp4 --format h264 --bitrate 20000 --audio off --progress
   ```
   Sonra sesi vf'nin miksiyle birleştir (`vf.py render` bunu kendisi yapar; elle render aldıysan aynı kurguyla yeniden
   `--motor ec` çalıştırmak yerine `ses.master_ve_birlestir`). Elle çalıştırmada `--progress` terminale yazar. Panel ilerlemesi `vf.py render --motor ec` tarafından kaydedilir.
7. **Kalite** → teslim.

## EffectCraft tuzakları (ölçülerek bulundu)

- Ham 4K HEVC 10-bit HDR'yi doğrudan verme: vf vekili (`.vf_onbellek/*.vekil.mp4`) kullan; `ec_motor` bunu kendisi yapar.
- Fontlar kurulmadan: `EFFECTCRAFT_FONT_DIRS=<fontlar klasörü>` ortam değişkeni.
- **Zaman:** katman başlangıcı kare ızgarasına yuvarlanır → timeStretch+start hızlı kliplerde 1–2 kaynak kare kayar.
  Doğrusu `layer.enableTimeRemap` + `timeRemap` anahtarları (ec_motor böyle yapar; vf'yle kare kare aynı). Yeniden eşleme
  açılınca 0 ve kaynak sonunda iki varsayılan anahtar oluşur: `keys.set` ile taşı (önce sondakini).
- **Giriş/çıkış sırası:** `layer.timing`'de önce `out`, sonra `in`. Giriş mevcut çıkıştan büyükse sessizce kırpılır ve
  klip yanlış yerde görünür (ec_motor kurulumdan sonra bütün katmanların giriş/çıkışını geri okuyup doğrular).
- Değişken kare hızlı (VFR) ya da 59,94 fps kaynakta tek kare sapma kalabilir (0905 testinde toplam SSIM 0,95 vf'ye göre).
- Bulanıklık ölçeği: CapCut 30 ≈ EffectCraft blurriness 40 ≈ vf `bulanik` 20.
- Alfa: ProRes 4444 (`yuva444p10le`) ya da PNG-mov okunur; ffmpeg `drawbox` alfa yazmaz (test dosyası hazırlarken PIL kullan).
- Katman sırası: sonra eklenen üstte. Katman kimliği `{"layer": n}` döner.
- 308 efekt: `list_effects`; parametre yolları `get_layer {flat: true}` → `effects/#1/<ad>`.

## Kurgu sanatı

`video-fabrika/SKILL.md › Kurgu sanatı` (ritim, nefes, yazı süreleri) geçerli. Ek olarak: kesme hareketin içinde (hareket
başladıktan sonra) yapılır; ardışık iki klip aynı ölçek ve aynı yönde hareket etmez; efekt anlam taşımıyorsa yoktur;
her markanın kurgu dili kendi stil.md'sinden gelir (Örnek Lokanta'nın kırmızı boya geçişi yalnız ondadır).
