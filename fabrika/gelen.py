# -*- coding: utf-8 -*-
"""Panel sohbetine eklenen dosyaları markanın ilgili klasörüne kopyalar (kaynak dosyaya dokunmaz).

    video → cekimler/ · ses → muzik/ · görsel → gorseller/ (İlham bölümünden eklenirse ilham/) · font → fontlar/
    pdf / belge / tablo / metin → belgeler/ · diğer → gelen/
Aynı adda dosya varsa ve içerik aynıysa yeniden kopyalanmaz; farklıysa adın sonuna -2, -3 … eklenir.
Ajan mesajında dosyaların yeni yerleri verilir; gerekirse daha doğru klasöre taşır ve hafızaya işler.
"""
import filecmp
import os
import shutil

import hafiza as H
TURLER = {
    "video": ({".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm", ".mts"}, "cekimler"),
    "ses": ({".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus"}, "muzik"),
    "gorsel": ({".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif", ".svg", ".tif", ".tiff", ".bmp", ".psd", ".ai"}, "gorseller"),
    "font": ({".ttf", ".otf", ".woff", ".woff2"}, "fontlar"),
    "belge": ({".pdf", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".txt", ".md", ".ppt", ".pptx", ".json"}, "belgeler"),
}


def tur_bul(yol):
    u = os.path.splitext(yol)[1].lower()
    for tur, (uzantilar, klasor) in TURLER.items():
        if u in uzantilar:
            return tur, klasor
    return "diger", "gelen"


def yerlestir(marka, yollar, bolum=None):
    mk = H.marka_klasoru(marka)
    sonuc = []
    for kaynak in yollar:
        if not os.path.isfile(kaynak):
            sonuc.append({"kaynak": kaynak, "hata": "dosya yok"})
            continue
        tur, klasor = tur_bul(kaynak)
        if tur == "gorsel" and bolum == "ilham":
            klasor = "ilham"
        hedef_k = H.marka_yolu(mk, klasor)
        os.makedirs(hedef_k, exist_ok=True)
        ad, uz = os.path.splitext(os.path.basename(kaynak))
        hedef, n = H.marka_yolu(hedef_k, ad + uz), 2
        while os.path.exists(hedef) and not filecmp.cmp(kaynak, hedef, shallow=False):
            hedef, n = H.marka_yolu(hedef_k, f"{ad}-{n}{uz}"), n + 1
        if os.path.abspath(kaynak) != os.path.abspath(hedef) and not os.path.exists(hedef):
            shutil.copy2(kaynak, hedef)
        sonuc.append({"kaynak": kaynak, "hedef": hedef, "tur": tur, "klasor": klasor, "boyut": os.path.getsize(hedef)})
    return sonuc
