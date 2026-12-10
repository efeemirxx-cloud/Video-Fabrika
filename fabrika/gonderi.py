"""Instagram gönderisi: kapak karesi, açıklama taslağı ve gönderi metni denetimi.

    python fabrika/gonderi.py kapak <video.mp4>             → <video>.kapak.jpg (9:16) + <video>.kapak_3x4.jpg (profil izgarası önizlemesi)
    python fabrika/gonderi.py taslak <video.mp4> --marka <kod>  → <video>.gonderi.md (ajan doldurur: açıklama, etiketler, konum)
    python fabrika/gonderi.py denetle <video.gonderi.md> --marka <kod>

Kalite kapısı (`kalite.py <video>`) yanında <video>.gonderi.md varsa onu da denetler.
Açıklamayı ajan markanın tonuyla (hafiza/ton.md) YAZAR; bu araç biçim, uzunluk, etiket, iletişim ve mevzuatı ölçer.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ACIKLAMA_MAKS = 2200      # Instagram sınırı
ILK_SATIR = 125           # "… daha fazla"dan önce görünen kısım
ETIKET_UYARI, ETIKET_MAKS = 12, 30


def _ff(ad="ffmpeg"):
    import kalite_ek as KE
    return KE._ff(ad)


def kapak(video, cikti=None, aralik=(0.08, 0.7)):
    """En iyi kapak karesi: netlik + renk canlılığı + pozlama + kararlılık (geçiş/bulanık hareket değil) + alt yazı bandı
    sakinliği (altyazısız an tercih). Dönen: {"kapak", "kapak_3x4", "zaman", "puan"}"""
    import cv2
    import numpy as np

    r = subprocess.run([_ff("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                       capture_output=True, text=True)
    sure = float(r.stdout.strip() or 0)
    if sure <= 0:
        raise SystemExit("video okunamadı")
    bas, son = sure * aralik[0], sure * aralik[1]
    r = subprocess.run([_ff(), "-v", "error", "-ss", f"{bas:.2f}", "-t", f"{son - bas:.2f}", "-i", video, "-vf", "fps=4,scale=270:480",
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
    n = len(r.stdout) // (270 * 480 * 3)
    if n < 2:
        raise SystemExit("kare alınamadı")
    f = np.frombuffer(r.stdout[:n * 270 * 480 * 3], np.uint8).reshape(n, 480, 270, 3)
    puan = []
    for i in range(n):
        g = cv2.cvtColor(f[i], cv2.COLOR_BGR2GRAY).astype(np.float32)
        net = cv2.Laplacian(g, cv2.CV_32F).var()
        b_, g_, r_ = [f[i][..., c].astype(np.float32) for c in range(3)]
        rg, yb = r_ - g_, 0.5 * (r_ + g_) - b_
        canli = np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2)
        isik = g.mean()
        poz = 1.0 - min(1.0, abs(isik - 125) / 110)
        komsu = [j for j in (i - 1, i + 1) if 0 <= j < n]
        degisim = np.mean([np.abs(g - cv2.cvtColor(f[j], cv2.COLOR_BGR2GRAY).astype(np.float32)).mean() for j in komsu])
        alt = g[int(480 * 0.68):int(480 * 0.9)]
        altyazi = float((np.abs(np.diff(alt, axis=1)) > 60).mean())  # keskin kenar yoğunluğu ≈ yazı
        p = (min(net, 1500) / 1500) * 40 + min(canli, 80) / 80 * 25 + poz * 20 - min(degisim, 40) / 40 * 25 - min(altyazi * 400, 20)
        puan.append(p)
    i = int(np.argmax(puan))
    t = bas + i / 4
    cikti = cikti or os.path.splitext(video)[0] + ".kapak.jpg"
    subprocess.run([_ff(), "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-q:v", "2", cikti], check=True)
    img = cv2.imread(cikti)
    h, w = img.shape[:2]
    h34 = int(w * 4 / 3)
    y0 = max(0, (h - h34) // 2)
    izgara = os.path.splitext(cikti)[0] + "_3x4.jpg"
    cv2.imwrite(izgara, img[y0:y0 + h34], [cv2.IMWRITE_JPEG_QUALITY, 92])
    return {"kapak": os.path.abspath(cikti), "kapak_3x4": os.path.abspath(izgara), "zaman": round(t, 2), "puan": round(float(puan[i]), 1)}


def _marka(kod):
    with open(os.path.join(KOK, kod, "marka.json"), encoding="utf-8") as f:
        return json.load(f)


def _ekran_metinleri(video):
    import kalite_ek as KE
    kd = KE.kurgu_bul(video)
    out = []
    for k in (kd or {}).get("katmanlar", []):
        for p in k.get("parcalar", []) or []:
            if isinstance(p, list) and len(p) > 2:
                out.append(str(p[2]).replace("*", ""))
            elif isinstance(p, str):
                out.append(p.replace("*", ""))
        out += [x.replace("*", "") for x in KE._metinler(k)]
    return [x for x in dict.fromkeys(out) if x.strip()]


def taslak(video, kod):
    m = _marka(kod)
    yol = os.path.splitext(video)[0] + ".gonderi.md"
    if os.path.exists(yol):
        return yol
    sehir = m.get("sehir") or ""
    ig = str(m.get("instagram", "")).strip("@/ ").split("/")[-1]
    satirlar = [
        f"<!-- {m.get('ad', kod)} · {os.path.basename(video)} — ajan doldurur; ton: {kod}/hafiza/ton.md. "
        f"Kalite: python fabrika/gonderi.py denetle \"{yol}\" --marka {kod} -->",
        "",
        "## Açıklama",
        "(İlk satır ≤125 karakter: videonun söylediği tek somut şey. Sonra 1–3 kısa satır. Somut bilgi: ürün, yer, saat.)",
        "",
        "## İletişim",
        f"📍 {m.get('kisa_adres') or m.get('adres', '')}".strip(),
        f"📞 {m.get('telefon', '')}".strip(),
        "",
        "## Etiketler",
        "(3–8 etiket: marka, şehir, konu. Ör. #" + re.sub(r"\W", "", (sehir or "").lower()) + ")",
        "",
        "## Konum",
        f"{m.get('ad', kod)}, {sehir}".strip(", "),
        "",
        "## Kapak",
        "python fabrika/gonderi.py kapak \"" + video + "\"",
        "",
        "## Videodaki yazılar (açıklamada tekrar etme, tamamla)",
    ] + [f"- {x}" for x in _ekran_metinleri(video)[:20]]
    if ig:
        satirlar.insert(8, f"@{ig}")
    with open(yol, "w", encoding="utf-8") as f:
        f.write("\n".join(satirlar) + "\n")
    return yol


def _bolumler(metin):
    out, ad = {}, None
    for s in metin.splitlines():
        if s.startswith("## "):
            ad = s[3:].strip().lower()
            out[ad] = []
        elif ad and not s.strip().startswith("<!--") and not (s.strip().startswith("(") and s.strip().endswith(")")):
            out[ad].append(s)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def gonderi_denetle(metin, m=None, nerede="gönderi"):
    """gönderi metnine özgü kontroller (genel metin denetimi kalite.metin_denetle'de)"""
    b = []

    def ekle(sev, kontrol, mesaj):
        b.append({"seviye": sev, "kontrol": kontrol, "mesaj": mesaj, "nerede": nerede})

    bol = _bolumler(metin)
    aciklama = bol.get("açıklama", metin if not bol else "")
    etiket_blok = bol.get("etiketler", "")
    tam = "\n".join(x for x in (aciklama, bol.get("iletişim", ""), etiket_blok) if x)
    if not aciklama.strip():
        ekle("HATA", "gönderi", "açıklama boş")
        return b
    if len(tam) > ACIKLAMA_MAKS:
        ekle("HATA", "gönderi uzunluğu", f"{len(tam)} karakter (Instagram sınırı {ACIKLAMA_MAKS})")
    ilk = aciklama.strip().splitlines()[0]
    if len(ilk) > ILK_SATIR:
        ekle("UYARI", "ilk satır", f"{len(ilk)} karakter: '… daha fazla'dan önce yalnız ~{ILK_SATIR} karakter görünür")
    etiketler = re.findall(r"#([\wçğıöşüÇĞİÖŞÜ]+)", tam)
    if len(etiketler) > ETIKET_MAKS:
        ekle("HATA", "etiket", f"{len(etiketler)} etiket (Instagram en çok {ETIKET_MAKS})")
    elif len(etiketler) > ETIKET_UYARI:
        ekle("UYARI", "etiket", f"{len(etiketler)} etiket: 3–8 hedefli etiket yeter, fazlası spam görünür")
    elif not etiketler:
        ekle("UYARI", "etiket", "hiç etiket yok (marka + şehir + konu)")
    tekrar = {e for e in etiketler if etiketler.count(e) > 1}
    if tekrar:
        ekle("UYARI", "etiket", "tekrarlanan etiket: " + ", ".join("#" + e for e in sorted(tekrar)))
    if m:
        kendi = re.sub(r"[^\w]", "", (m.get("kisa_ad") or m.get("ad") or "").lower())
        diger = []
        for kl in os.listdir(KOK):
            mj = os.path.join(KOK, kl, "marka.json")
            if os.path.exists(mj) and kl != m.get("_ad"):
                try:
                    o = json.load(open(mj, encoding="utf-8"))
                except ValueError:
                    continue
                for ad in [o.get("kisa_ad"), o.get("ad")] + list(o.get("takma_adlar") or []):
                    a_ = re.sub(r"[^\w]", "", (ad or "").lower())
                    if a_ and a_ != kendi and len(a_) > 6 and a_ not in kendi:
                        diger.append((a_, ad))
        for e in etiketler:
            for a_, ad in diger:
                if a_ in e.lower() or (len(e) > 6 and e.lower() in a_):
                    ekle("HATA", "başka marka", f"#{e} başka markanın ({ad}) etiketi")
                    break
    for x in ("linkte", "link in bio", "biyografide", "profildeki link"):
        if x in aciklama.lower() and m and not m.get("web"):
            ekle("UYARI", "gönderi", f"«{x}» diyor ama markada web adresi kayıtlı değil")
    return b


def denetle(yol, kod=None):
    import kalite as K
    m = K.marka_oku(kod or K.marka_tahmin(yol))
    metin = open(yol, encoding="utf-8").read()
    bol = _bolumler(metin)
    yayin = "\n".join(x for x in (bol.get("açıklama", ""), bol.get("iletişim", ""), bol.get("etiketler", "")) if x) or metin
    ad = os.path.basename(yol)
    return K.metin_denetle(yayin, m, ad) + gonderi_denetle(metin, m, ad)


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="Instagram gönderisi: kapak, taslak, denetim")
    s = p.add_subparsers(dest="k", required=True)
    x = s.add_parser("kapak"); x.add_argument("video"); x.add_argument("--cikti")
    x = s.add_parser("taslak"); x.add_argument("video"); x.add_argument("--marka", required=True)
    x = s.add_parser("denetle"); x.add_argument("yol"); x.add_argument("--marka")
    a = p.parse_args(argv)
    if a.k == "kapak":
        print(json.dumps(kapak(a.video, a.cikti), ensure_ascii=False))
    elif a.k == "taslak":
        print(taslak(a.video, a.marka))
    else:
        b = denetle(a.yol, a.marka)
        for x in b:
            print(f"{x['seviye']:6} {x['kontrol']}: {x['mesaj']}")
        print("SONUÇ:", "KALDI" if any(x["seviye"] == "HATA" for x in b) else "GEÇTİ")
        sys.exit(1 if any(x["seviye"] == "HATA" for x in b) else 0)


if __name__ == "__main__":
    main()
