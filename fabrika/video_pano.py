# -*- coding: utf-8 -*-
"""Panelin Video bölümü için veri: konular, kurgu projeleri (sahne şeridi, yazılar, çıktılar, kalite), malzeme.

    python fabrika/fabrika.py videolar <marka>          → JSON
    python fabrika/fabrika.py sahneler <kurgu.json>     → JSON: klip başına küçük kare (önbellekli, <proje>/_panel/)
"""
import glob
import hashlib
import json
import os
import subprocess

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEO = (".mp4", ".mov", ".m4v", ".mkv", ".webm")
SES = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg")
GORSEL = (".jpg", ".jpeg", ".png", ".webp")
YAZI_ALANLARI = ("metin", "satirlar", "baslik", "alt", "ust", "yazi", "etiket")


def _oku(yol):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _ffmpeg():
    import sys
    sys.path.insert(0, os.path.join(KOK, "video-fabrika"))
    try:
        from motor.temel import ffmpeg
        return ffmpeg()
    except Exception:
        return "ffmpeg"


def _yazilar(katman):
    out = []
    for a in YAZI_ALANLARI:
        v = katman.get(a)
        if isinstance(v, str) and v.strip():
            out.append(v.strip())
        elif isinstance(v, list):
            out += [x.strip() for x in v if isinstance(x, str) and x.strip()]
    return out


def _metin(v):
    if isinstance(v, list):
        return " ".join(str(x) for x in v if isinstance(x, (str, int, float)))
    return v if isinstance(v, str) else None


def _tam(yol, taban):
    return os.path.normpath(yol if os.path.isabs(yol) else os.path.join(taban, yol))


def proje_ozeti(kurgu_yolu, marka_klasor):
    d = _oku(kurgu_yolu) or {}
    klasor = os.path.dirname(kurgu_yolu)
    klipler = d.get("klipler", [])
    sure = d.get("sure") or (klipler[-1]["son"] if klipler else 0)
    sahneler = []
    for i, k in enumerate(klipler):
        g = k.get("gecis")
        sahneler.append({"i": i, "bas": round(k.get("bas", 0), 3), "son": round(k.get("son", 0), 3),
                         "kaynak": os.path.basename(str(k.get("kaynak", ""))),
                         "hareket": (k.get("hareket") or {}).get("tip") if isinstance(k.get("hareket"), dict) else k.get("hareket"),
                         "gecis": (g.get("tip") if isinstance(g, dict) else g) or "kesme", "hiz": k.get("hiz", 1.0)})
    yazilar = []
    for L in d.get("katmanlar", []):
        y = _yazilar(L)
        if y:
            yazilar.append({"tip": L.get("tip"), "bas": round(L.get("bas", 0), 2), "son": round(L.get("son", 0), 2), "metin": " / ".join(y)})
    ciktilar = []
    for mp4 in sorted(glob.glob(os.path.join(klasor, "cikti", "*.mp4")), key=os.path.getmtime, reverse=True):
        ad = os.path.basename(mp4)
        if ad.startswith("_"):
            continue
        kok_ad = os.path.splitext(mp4)[0]
        kal = _oku(mp4 + ".kalite.json")
        ciktilar.append({"yol": mp4, "ad": ad, "zaman": os.path.getmtime(mp4), "mb": round(os.path.getsize(mp4) / 1e6, 1),
                         "onizleme": "_onizleme" in ad, "ecproj": kok_ad + ".ecproj" if os.path.exists(kok_ad + ".ecproj") else None,
                         "kalite": kal})
    qa = [p for p in (os.path.join(klasor, "cikti", "qa_saniyeler.jpg"), os.path.join(klasor, "cikti", "qa_kesmeler.jpg")) if os.path.exists(p)]
    muzik = d.get("muzik") or {}
    plan = _oku(os.path.join(klasor, "plan.json")) or {}
    notlar = os.path.join(klasor, "notlar.md")
    return {
        "ad": os.path.relpath(klasor, os.path.join(marka_klasor, "kurgu")).replace("\\", "/"),
        "klasor": klasor, "kurgu": kurgu_yolu, "degisti": os.path.getmtime(kurgu_yolu),
        "konsept": d.get("konsept"), "stil": d.get("stil"), "sure": round(float(sure or 0), 2),
        "format": d.get("format", {}), "sahneler": sahneler, "yazilar": yazilar,
        "muzik": os.path.basename(str(muzik.get("dosya", ""))) if isinstance(muzik, dict) else None,
        "seslendirme": bool(d.get("seslendirme")), "ciktilar": ciktilar, "qa": qa,
        "konu": _metin(plan.get("konu") or plan.get("ad") or plan.get("baslik")),
        "baslik": _metin(plan.get("baslik")),
        "notlar": notlar if os.path.exists(notlar) else None,
        "kaynaklar": sorted({_tam(str(k.get("kaynak", "")), klasor) for k in klipler if k.get("kaynak")}),
    }


def _dosyalar(klasor, uzantilar, en_fazla=200):
    if not os.path.isdir(klasor):
        return []
    out = []
    for r, ds, fs in os.walk(klasor):
        ds[:] = [x for x in ds if not x.startswith(".") and x != "onbellek"]
        out += [os.path.join(r, f) for f in fs if f.lower().endswith(uzantilar)]
        if len(out) >= en_fazla:
            break
    return sorted(out)


def videolar(marka):
    mk = os.path.join(KOK, marka)
    if not os.path.exists(os.path.join(mk, "marka.json")):
        raise SystemExit(f"marka yok: {marka}")
    kurgu_kok = os.path.join(mk, "kurgu")
    projeler = []
    for kj in glob.glob(os.path.join(kurgu_kok, "*", "kurgu.json")) + glob.glob(os.path.join(kurgu_kok, "*", "*", "kurgu.json")):
        rel = os.path.relpath(kj, kurgu_kok)
        if any(p.startswith(("_", ".")) or p == "onbellek" for p in rel.split(os.sep)[:-1]):
            continue
        try:
            projeler.append(proje_ozeti(kj, mk))
        except Exception as e:  # bozuk proje paneli düşürmesin
            projeler.append({"ad": rel, "kurgu": kj, "hata": str(e), "degisti": os.path.getmtime(kj), "sahneler": [], "ciktilar": []})
    projeler.sort(key=lambda p: max([p["degisti"]] + [c["zaman"] for c in p.get("ciktilar", [])]), reverse=True)
    konular = _oku(os.path.join(kurgu_kok, "konular.json")) or {"konular": []}
    # malzeme: markanın kendi klasörleri + kurgularda kullanılan dış kaynak klasörleri
    dis = {}
    for p in projeler:
        for k in p.get("kaynaklar", []):
            if k and not os.path.normcase(k).startswith(os.path.normcase(mk) + os.sep):
                dis.setdefault(os.path.dirname(k), set()).add(os.path.basename(k))
    malzeme = {
        "cekimler": [{"yol": y, "ad": os.path.basename(y)} for y in _dosyalar(os.path.join(mk, "cekimler"), VIDEO)],
        "stok": len(_dosyalar(os.path.join(mk, "stok"), VIDEO + GORSEL)),
        "gorseller": len(_dosyalar(os.path.join(mk, "gorseller"), GORSEL)),
        "muzik": [{"yol": y, "ad": os.path.basename(y)} for y in _dosyalar(os.path.join(mk, "muzik"), SES)],
        "dis_klasorler": [{"yol": k, "dosya": len(v)} for k, v in sorted(dis.items())],
        "klasor": mk,
    }
    return {"marka": marka, "konular": konular.get("konular", []), "konular_guncelleme": konular.get("guncelleme"),
            "projeler": projeler, "malzeme": malzeme}


def sahneler(kurgu_yolu, en=180):
    """Klip başına bir küçük kare: son çıktıdan (varsa) klibin ortasından; yoksa kaynaktan. Tek ffmpeg geçişi, önbellekli."""
    kurgu_yolu = os.path.abspath(kurgu_yolu)
    d = _oku(kurgu_yolu) or {}
    klasor = os.path.dirname(kurgu_yolu)
    klipler = d.get("klipler", [])
    mp4ler = [p for p in sorted(glob.glob(os.path.join(klasor, "cikti", "*.mp4")), key=os.path.getmtime, reverse=True)
              if not os.path.basename(p).startswith("_")]
    hedef = os.path.join(klasor, "_panel")  # nokta ile başlayan klasörü Tauri varlık protokolü sunmuyor
    os.makedirs(hedef, exist_ok=True)
    if mp4ler:
        kaynak = mp4ler[0]
        imza = hashlib.md5(f"{kaynak}|{os.path.getmtime(kaynak)}|{os.path.getmtime(kurgu_yolu)}|{en}".encode()).hexdigest()[:8]
        yollar = [os.path.join(hedef, f"sahne_{imza}_{i:02d}.jpg") for i in range(len(klipler))]
        if klipler and not all(os.path.exists(y) for y in yollar):
            for eski in glob.glob(os.path.join(hedef, "sahne_*.jpg")):
                try:
                    os.remove(eski)
                except OSError:
                    pass
            # tek geçiş: klip ortalarındaki kareler seçilir (kare başına ayrı arama ~1 sn sürüyordu)
            fps = float((d.get("format") or {}).get("fps", 30))
            nler = [int(round((k.get("bas", 0) + k.get("son", 0)) / 2 * fps)) for k in klipler]
            sec = "+".join(f"eq(n\\,{n})" for n in sorted(set(nler)))
            gec = os.path.join(hedef, "_g_%03d.jpg")
            subprocess.run([_ffmpeg(), "-v", "error", "-y", "-i", kaynak, "-vf", f"select='{sec}',scale={en}:-2",
                            "-fps_mode", "vfr", "-q:v", "4", gec], capture_output=True)
            sirali = sorted(set(nler))
            for i, n in enumerate(nler):
                g = os.path.join(hedef, f"_g_{sirali.index(n) + 1:03d}.jpg")
                if os.path.exists(g):
                    import shutil
                    shutil.copyfile(g, yollar[i])
            for g in glob.glob(os.path.join(hedef, "_g_*.jpg")):
                os.remove(g)
        return {"kaynak": kaynak, "kareler": [y if os.path.exists(y) else None for y in yollar]}
    out = []
    for i, k in enumerate(klipler):
        src = str(k.get("kaynak", ""))
        if not os.path.isabs(src):
            src = os.path.normpath(os.path.join(klasor, src))
        y = os.path.join(hedef, f"kaynak_{hashlib.md5(f'{src}|{k.get('giris', 0)}'.encode()).hexdigest()[:10]}.jpg")
        if not os.path.exists(y) and os.path.exists(src):
            if src.lower().endswith(GORSEL):
                subprocess.run([_ffmpeg(), "-v", "error", "-y", "-i", src, "-vf", f"scale={en}:-2", "-q:v", "4", y], capture_output=True)
            else:
                subprocess.run([_ffmpeg(), "-v", "error", "-y", "-ss", f"{float(k.get('giris', 0)) + 0.2:.3f}", "-i", src,
                                "-frames:v", "1", "-vf", f"scale={en}:-2", "-q:v", "4", y], capture_output=True)
        out.append(y if os.path.exists(y) else None)
    return {"kaynak": None, "kareler": out}
