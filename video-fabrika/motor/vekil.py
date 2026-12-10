# -*- coding: utf-8 -*-
"""Vekil (proxy) dosyalar: ham telefon çekimi (4K, HEVC 10-bit, HDR/HLG/Dolby Vision) → kurguya hazır SDR ara dosya.

Neden: iPhone çekimi 3840×2160 HLG; her karede 4K çözüp ton eşlemek render'ı yavaşlatır ve her araç (analiz, DP,
render) aynı işi tekrar yapar. Vekil bir kez üretilir (kaynak klasöründe .vf_onbellek/), sonra her yerde o kullanılır:
  - ton eşleme doğrusal ışıkta, küçültme ile aynı adımda (hızlı) — hable, CapCut çıktısına en yakın sonuç
  - kısa kenar 1080 (dikey 1080×1920), kaynak fps korunur (60 fps ağır çekim için şart), x264 crf 14, sık anahtar kare
  - renk etiketi bt709; ses AAC
Vekil nötrdür: marka görünümü (LUT, renk ayarı) render'da uygulanır, böylece aynı vekil her stilde kullanılır.
"""
import hashlib
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

from .temel import ffmpeg, ffprobe

SURUM = 1
KISA_KENAR = 1080
TON = "tonemap=tonemap=hable:desat=0"


def _ham_probe(yol):
    r = subprocess.run([ffprobe(), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", yol],
                       capture_output=True)
    d = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
    vs = [s for s in d.get("streams", []) if s.get("codec_type") == "video"
          and s.get("disposition", {}).get("attached_pic", 0) == 0]
    if not vs:
        return None
    v = vs[0]
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    if abs(rot) % 180 == 90:
        w, h = h, w
    return {"en": w, "boy": h, "hdr": v.get("color_transfer") in ("arib-std-b67", "smpte2084"),
            "derinlik": 10 if "10" in (v.get("pix_fmt") or "") else 8, "codec": v.get("codec_name"),
            "ses": any(s.get("codec_type") == "audio" for s in d.get("streams", []))}


def gerekli(yol, b=None):
    """Bu video için vekil gerekir mi? (HDR, 10-bit ya da kısa kenarı 1440'tan büyük)"""
    b = b or _ham_probe(yol)
    if not b:
        return False
    return b["hdr"] or b["derinlik"] > 8 or min(b["en"], b["boy"]) > 1440


def yol_of(yol):
    st = os.stat(yol)
    imza = hashlib.md5(f"{SURUM}|{st.st_size}|{int(st.st_mtime)}|{KISA_KENAR}".encode()).hexdigest()[:10]
    d = os.path.join(os.path.dirname(os.path.abspath(yol)), ".vf_onbellek")
    ad = re.sub(r"[^\w\-]+", "_", os.path.splitext(os.path.basename(yol))[0])
    return os.path.join(d, f"{ad}.{imza}.vekil.mp4")


def _boyut(w, h):
    s = KISA_KENAR / min(w, h)
    return int(round(w * s / 2)) * 2, int(round(h * s / 2)) * 2


def uret(yol, sessiz=False):
    """Vekili üret (varsa dokunma) → vekil yolu. Gerek yoksa asıl yolu döndürür."""
    b = _ham_probe(yol)
    if not b or not gerekli(yol, b):
        return yol
    hedef = yol_of(yol)
    if os.path.exists(hedef):
        return hedef
    os.makedirs(os.path.dirname(hedef), exist_ok=True)
    W, H = _boyut(b["en"], b["boy"])
    if b["hdr"]:
        vf = (f"zscale=w={W}:h={H}:f=spline36:t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,{TON},"
              "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
    else:
        vf = f"scale={W}:{H}:flags=lanczos,format=yuv420p"
    gecici = hedef + f".{os.getpid()}.tmp.mp4"
    if not sessiz:
        print(f"  vekil: {os.path.basename(yol)} ({b['en']}x{b['boy']}{' HDR' if b['hdr'] else ''}) → {W}x{H} SDR", flush=True)
    kom = [ffmpeg(), "-v", "error", "-y", "-i", yol, "-map", "0:v:0", "-vf", vf, "-c:v", "libx264", "-preset", "fast",
           "-crf", "14", "-g", "30", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-map_metadata", "-1"]
    if b["ses"]:
        kom += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "160k"]
    kom += [gecici]
    r = subprocess.run(kom, capture_output=True)
    if r.returncode != 0 or not os.path.exists(gecici):
        raise RuntimeError(f"vekil üretilemedi: {yol}\n{r.stderr.decode('utf-8', 'replace')[-800:]}")
    os.replace(gecici, hedef)
    return hedef


def hepsini_uret(yollar, isci=6):
    """Birden çok videonun vekillerini paralel üret → {asil: vekil}"""
    yollar = [y for y in dict.fromkeys(yollar)]
    with ThreadPoolExecutor(max_workers=max(1, isci)) as ex:
        sonuc = list(ex.map(uret, yollar))
    return dict(zip(yollar, sonuc))


def coz(yol):
    """Asıl dosya → kullanılacak dosya (vekil varsa/gerekirse vekil). Gerekiyorsa şimdi üretir."""
    if not os.path.isfile(yol):
        return yol
    uz = os.path.splitext(yol)[1].lower()
    if uz not in (".mov", ".mp4", ".m4v", ".mkv", ".mts", ".avi", ".webm", ".3gp"):
        return yol
    if ".vf_onbellek" in yol.replace("\\", "/"):
        return yol
    return uret(yol)


# ------------------------------------------------------------------ renkli vekil (render hızlandırma)
# Render'da LUT her karede, her çözücüde yeniden hesaplanıyordu (karede ~60 ms). Renk filtresi piksel başına bir
# işlem olduğundan bir kez uygulanmış kopyası (dosya × renk) önbelleğe alınır; seri üretimde tüm videolar paylaşır.
def renkli_yol(dosya, filtre):
    if not filtre or not os.path.isfile(dosya):
        return None
    st = os.stat(dosya)
    imza = hashlib.md5(f"{os.path.abspath(dosya)}|{st.st_size}|{int(st.st_mtime)}|{filtre}".encode()).hexdigest()[:10]
    klasor = os.path.dirname(os.path.abspath(dosya))
    if os.path.basename(klasor) != ".vf_onbellek":
        klasor = os.path.join(klasor, ".vf_onbellek")
    ad = re.sub(r"[^\w\-]+", "_", os.path.basename(dosya).split(".")[0])
    return os.path.join(klasor, f"{ad}.{imza}.renkli.mp4")


def renkli_uret(dosya, filtre):
    """dosya'ya renk filtresini bir kez uygula → renkli kopya yolu (önbellekli). Başarısızsa None (render eskisi gibi)."""
    hedef = renkli_yol(dosya, filtre)
    if hedef is None:
        return None
    if os.path.exists(hedef):
        return hedef
    os.makedirs(os.path.dirname(hedef), exist_ok=True)
    gecici = hedef + f".{os.getpid()}.tmp.mp4"
    kom = [ffmpeg(), "-v", "error", "-y", "-threads", "4", "-i", dosya, "-map", "0:v:0", "-vf", f"{filtre},format=yuv420p",
           "-c:v", "libx264", "-threads", "4", "-preset", "fast", "-crf", "12", "-g", "30", "-pix_fmt", "yuv420p",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-map_metadata", "-1", gecici]
    r = subprocess.run(kom, capture_output=True)
    if r.returncode != 0 or not os.path.exists(gecici):
        try:
            os.remove(gecici)
        except OSError:
            pass
        return None
    os.replace(gecici, hedef)
    return hedef
