# -*- coding: utf-8 -*-
"""Medya: ffprobe, envanter/analiz (kontak sayfaları), kare çözücüler (video ve fotoğraf)."""
import hashlib
import json
import os
import re
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .temel import calistir, ffmpeg, ffprobe, zaman_str, KOK

Image.MAX_IMAGE_PIXELS = None

VIDEO_UZ = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mts", ".3gp"}
FOTO_UZ = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
SES_UZ = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus"}
HDR_TRANSFER = {"arib-std-b67", "smpte2084"}


def tur_bul(yol):
    uz = os.path.splitext(yol)[1].lower()
    if uz in VIDEO_UZ:
        return "video"
    if uz in FOTO_UZ:
        return "foto"
    if uz in SES_UZ:
        return "ses"
    if uz in {".heic", ".heif"}:
        return "heic"
    return None


# ------------------------------------------------------------------ probe
def probe(yol, vekil_kullan=True):
    tur = tur_bul(yol)
    if tur == "foto":
        with Image.open(yol) as im:
            im2 = ImageOps.exif_transpose(im)
            w, h = im2.size
        return {"dosya": yol, "tur": "foto", "en": w, "boy": h, "yon": yon(w, h)}
    if tur == "heic":
        return {"dosya": yol, "tur": "heic", "uyari": "HEIC desteklenmiyor: JPG'ye çevir (Windows Fotoğraflar → Farklı kaydet)"}
    if tur == "video" and vekil_kullan:
        from . import vekil
        v = vekil.coz(yol)  # 4K / HDR / 10-bit telefon çekimi → SDR 1080p vekil (bir kez üretilir, önbellekli)
        if v != yol:
            b = probe(v, vekil_kullan=False)
            b["asil"] = yol
            return b
    r = calistir([ffprobe(), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", yol])
    d = json.loads(r.stdout.decode("utf-8", "replace"))
    vs = [s for s in d.get("streams", []) if s.get("codec_type") == "video" and s.get("disposition", {}).get("attached_pic", 0) == 0]
    as_ = [s for s in d.get("streams", []) if s.get("codec_type") == "audio"]
    sure = float(d.get("format", {}).get("duration", 0) or 0)
    if tur == "ses" or not vs:
        return {"dosya": yol, "tur": "ses", "sure": sure, "kanal": int(as_[0].get("channels", 2)) if as_ else 0}
    v = vs[0]
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    if "rotate" in v.get("tags", {}):
        rot = int(v["tags"]["rotate"])
    if abs(rot) % 180 == 90:
        w, h = h, w
    num, den = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    return {
        "dosya": yol, "tur": "video", "en": w, "boy": h, "yon": yon(w, h), "sure": round(sure, 3),
        "fps": round(fps, 3), "codec": v.get("codec_name"), "hdr": v.get("color_transfer") in HDR_TRANSFER,
        "ses": bool(as_),
    }


def yon(w, h):
    if abs(w - h) / max(w, h) < 0.08:
        return "kare"
    return "dikey" if h > w else "yatay"


def tara(klasor):
    """Klasördeki medya dosyalarını bul (kurgu/ çıktı klasörü hariç)."""
    out = []
    for kok, dirs, files in os.walk(klasor):
        dirs[:] = [d for d in dirs if d not in ("kurgu", "stok", "muzik", ".git", "__pycache__") and not d.startswith(".")]
        for f in sorted(files):
            if tur_bul(f):
                out.append(os.path.join(kok, f))
    return out


# ------------------------------------------------------------------ analiz
def _font(boyut):
    for yol in (os.path.join(KOK, "fontlar", "Nunito.ttf"), "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(yol):
            try:
                f = ImageFont.truetype(yol, boyut)
                try:
                    f.set_variation_by_axes([800])
                except Exception:
                    pass
                return f
            except Exception:
                pass
    return ImageFont.load_default()


def _keskinlik(g):
    """Laplace varyansı (bulanık kare tespiti)."""
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:])
    return float(lap.var())


def video_ornekle(bilgi, aralik=0.5, en=180):
    """Videodan her `aralik` sn'de küçük kare + ölçümler."""
    w, h = bilgi["en"], bilgi["boy"]
    tw = en if w <= h else int(en * 16 / 9)
    th = int(round(tw * h / w / 2)) * 2
    vf = f"fps=1/{aralik},scale={tw}:{th}:flags=area"
    if bilgi.get("hdr"):
        vf = HDR_FILTRE + "," + vf
    p = subprocess.run([ffmpeg(), "-v", "error", "-i", bilgi["dosya"], "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    raw = p.stdout
    n = len(raw) // (tw * th * 3)
    kareler = np.frombuffer(raw[:n * tw * th * 3], np.uint8).reshape(n, th, tw, 3)
    ornekler, onceki = [], None
    for i in range(n):
        g = kareler[i].astype(np.float32).mean(axis=2)
        hrk = float(np.abs(g - onceki).mean()) if onceki is not None else 0.0
        ornekler.append({"t": round(i * aralik, 2), "keskinlik": round(_keskinlik(g), 1),
                         "parlaklik": round(float(g.mean()), 1), "hareket": round(hrk, 1)})
        onceki = g
    return kareler, ornekler


def siyah_bant(bilgi):
    """Videoda kalıcı siyah bant (letterbox/pillarbox) var mı? → [w, h, x, y] ya da None. Önbellekli."""
    import json
    yol = bilgi["dosya"]
    d = os.path.join(os.path.dirname(os.path.abspath(yol)), ".vf_onbellek")
    on = os.path.join(d, re.sub(r"[^\w\-]+", "_", os.path.basename(yol)) + ".kirp.json")
    st = os.stat(yol)
    imza = f"{st.st_size}|{int(st.st_mtime)}"
    if os.path.exists(on):
        v = json.load(open(on, encoding="utf-8"))
        if v.get("imza") == imza:
            return v.get("kirp")
    sure = bilgi.get("sure") or 10
    sonuc = []
    for t in (sure * 0.2, sure * 0.5, sure * 0.8):
        p = subprocess.run([ffmpeg(), "-hide_banner", "-ss", f"{t:.2f}", "-i", yol, "-t", "2", "-vf", "cropdetect=limit=24:round=2:reset=0",
                            "-an", "-f", "null", "-"], capture_output=True)
        m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", p.stderr.decode("utf-8", "replace"))
        if m:
            sonuc.append([int(x) for x in m[-1]])
    kirp = None
    if sonuc:
        w = max(x[0] for x in sonuc); h = max(x[1] for x in sonuc)
        x = min(x[2] for x in sonuc); y = min(x[3] for x in sonuc)
        W, H = bilgi["en"], bilgi["boy"]
        if (W - w) >= W * 0.04 or (H - h) >= H * 0.04:  # en az %4 bant varsa kırp
            kirp = [w, h, x, y]
    os.makedirs(d, exist_ok=True)
    json.dump({"imza": imza, "kirp": kirp}, open(on, "w", encoding="utf-8"))
    return kirp


def sahne_kesmeleri(yol, esik=0.3, hdr=False):
    vf = f"scale=320:-2,select='gt(scene,{esik})',showinfo"
    if hdr:
        vf = HDR_FILTRE + "," + vf
    p = subprocess.run([ffmpeg(), "-hide_banner", "-i", yol, "-vf", vf, "-an", "-f", "null", "-"], capture_output=True)
    return [round(float(x), 2) for x in re.findall(r"pts_time:([0-9.]+)", p.stderr.decode("utf-8", "replace"))]


def kontak_sayfasi(kareler, ornekler, baslik, cikti, sutun=8, kesmeler=()):
    n = len(kareler)
    if n == 0:
        return None
    th, tw = kareler.shape[1:3]
    ust = 34
    satir = (n + sutun - 1) // sutun
    im = Image.new("RGB", (sutun * tw, ust + satir * (th + 20)), "#141414")
    d = ImageDraw.Draw(im)
    f, fb = _font(13), _font(16)
    d.text((6, 8), baslik, fill="#ffd400", font=fb)
    kmax = max(1.0, max(o["keskinlik"] for o in ornekler))
    for i in range(n):
        x, y = (i % sutun) * tw, ust + (i // sutun) * (th + 20)
        im.paste(Image.fromarray(kareler[i]), (x, y))
        o = ornekler[i]
        kes = any(o["t"] <= k < o["t"] + (ornekler[1]["t"] if len(ornekler) > 1 else 1) for k in kesmeler)
        d.rectangle([x, y + th, x + tw - 1, y + th + 19], fill="#000")
        d.text((x + 4, y + th + 2), zaman_str(o["t"]) + (" KES" if kes else ""), fill="#ff5050" if kes else "#ffffff", font=f)
        # keskinlik çubuğu (yeşil=net, kırmızı=bulanık)
        k = o["keskinlik"] / kmax
        cw = int((tw - 70) * min(1.0, k * 1.5))
        renk = "#3ddc84" if k > 0.35 else "#ffb020" if k > 0.15 else "#ff4040"
        d.rectangle([x + 66, y + th + 7, x + 66 + cw, y + th + 12], fill=renk)
    im.save(cikti, quality=85)
    return cikti


def foto_kucuk(yol, en=180):
    with Image.open(yol) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((en * 2, en * 2))
        return im


def envanter(klasor, cikti_klasor, aralik=0.5):
    """Klasördeki tüm medyayı analiz et → envanter.json + kontak sayfaları."""
    os.makedirs(cikti_klasor, exist_ok=True)
    liste = []
    fotolar = []
    for yol in tara(klasor):
        b = probe(yol)
        b["goreli"] = os.path.relpath(yol, klasor).replace("\\", "/")
        if b["tur"] == "video":
            ar = aralik if b["sure"] <= 40 else max(aralik, b["sure"] / 80)
            kareler, ornekler = video_ornekle(b, ar)
            b["kesmeler"] = sahne_kesmeleri(yol, hdr=b.get("hdr"))
            b["ornekler"] = ornekler
            ad = re.sub(r"[^\w\-]+", "_", os.path.splitext(b["goreli"])[0])
            sayfa = os.path.join(cikti_klasor, f"sayfa_{ad}.jpg")
            kontak_sayfasi(kareler, ornekler, f"{b['goreli']}  ·  {b['en']}x{b['boy']}  ·  {b['sure']:.1f} sn  ·  {b['fps']:.0f} fps"
                           + ("  ·  HDR" if b.get("hdr") else "") + f"  ·  her {ar:g} sn", sayfa, kesmeler=b["kesmeler"])
            b["sayfa"] = sayfa
        elif b["tur"] == "foto":
            fotolar.append(b)
        liste.append(b)
    if fotolar:
        tw, th = 200, 260
        sutun = min(6, len(fotolar))
        satir = (len(fotolar) + sutun - 1) // sutun
        im = Image.new("RGB", (sutun * tw, satir * (th + 22)), "#141414")
        d = ImageDraw.Draw(im)
        for i, b in enumerate(fotolar):
            k = foto_kucuk(b["dosya"], 200)
            k.thumbnail((tw, th))
            x, y = (i % sutun) * tw, (i // sutun) * (th + 22)
            im.paste(k, (x + (tw - k.width) // 2, y + (th - k.height) // 2))
            d.text((x + 4, y + th + 3), f"{b['goreli'][:24]} {b['en']}x{b['boy']}", fill="#fff", font=_font(12))
        sayfa = os.path.join(cikti_klasor, "sayfa_fotolar.jpg")
        im.save(sayfa, quality=85)
        for b in fotolar:
            b["sayfa"] = sayfa
    from .temel import yaz_json
    yaz_json(os.path.join(cikti_klasor, "envanter.json"), {"klasor": klasor, "medya": liste})
    return liste


# ------------------------------------------------------------------ çözücüler
HDR_FILTRE = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
              "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")


def kaplama_boyutu(sw, sh, W, H, zoom):
    """Kaynağı W×H tuvali `zoom` kadar büyütmeye yetecek, en-boy oranını koruyan boyut."""
    s = max(W * zoom / sw, H * zoom / sh)
    return max(2, int(round(sw * s / 2)) * 2), max(2, int(round(sh * s / 2)) * 2)


# Paralel render'da her işçi kendi ffmpeg'lerini açar; ffmpeg varsayılan olarak tüm çekirdekleri ister ve
# 8+ işçide yüzlerce iş parçacığı birbirini boğar. Süreç başına küçük, sabit bir pay vermek çok daha hızlı.
COZUCU_IS = 2


class VideoCozucu:
    """Bir video kaynağından, çıktı fps'inde sıralı kareler (numpy RGB) üretir."""

    def __init__(self, bilgi, baslangic, hiz, fps, boyut, filtre=""):
        self.w, self.h = boyut
        self.son = None
        bas = max(0.0, baslangic)
        self.bekle = int(round(max(0.0, -baslangic) / hiz * fps))  # kaynak başlamadan önceki kareler (ilk kare tekrarlanır)
        vf = []
        if bilgi.get("hdr"):
            vf.append(HDR_FILTRE)
        if bilgi.get("kirp"):  # siyah bantlar (letterbox) atılır
            vf.append("crop=%d:%d:%d:%d" % tuple(bilgi["kirp"]))
        vf.append(f"setpts=(PTS-STARTPTS)/{hiz}")
        vf.append(f"fps={fps}")
        # renk filtresi piksel başına çalışır: hangi çözünürlük küçükse orada uygula (vekil 1080×1920 < kaplama boyutu)
        once = bool(filtre) and bilgi.get("en", 1e9) * bilgi.get("boy", 1e9) < self.w * self.h
        if once:
            vf.append(filtre)
        vf.append(f"scale={self.w}:{self.h}:flags=bicubic")
        if filtre and not once:
            vf.append(filtre)
        vf.append("format=rgb24")
        self.p = subprocess.Popen(
            [ffmpeg(), "-v", "error", "-threads", str(COZUCU_IS), "-filter_threads", str(COZUCU_IS),
             "-ss", f"{bas:.4f}", "-i", bilgi["dosya"], "-an", "-sn",
             "-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=self.w * self.h * 3 * 2)
        self.n = self.w * self.h * 3

    def sonraki(self):
        if self.bekle > 0 and self.son is not None:
            self.bekle -= 1
            return self.son
        raw = self.p.stdout.read(self.n) if self.p else b""
        if len(raw) == self.n:
            self.son = np.frombuffer(raw, np.uint8).reshape(self.h, self.w, 3)
            if self.bekle > 0:
                self.bekle -= 1
        elif self.son is None:
            self.son = np.zeros((self.h, self.w, 3), np.uint8)
        return self.son  # kaynak bittiyse son kare donar

    def atla(self, n):
        for _ in range(n):
            self.sonraki()

    def kapat(self):
        if self.p:
            try:
                self.p.stdout.close()
                self.p.kill()
                self.p.wait(timeout=5)
            except Exception:
                pass
            self.p = None


_foto_onbellek = {}


def foto_yukle(yol, boyut, filtre, onbellek_klasor):
    """Fotoğrafı yükle, döndür (EXIF), kaplama boyutuna getir, renk filtresini ffmpeg ile uygula. Önbellekli."""
    anahtar = (yol, boyut, filtre)
    if anahtar in _foto_onbellek:
        return _foto_onbellek[anahtar]
    h = hashlib.md5(repr((os.path.abspath(yol), os.path.getmtime(yol), boyut, filtre)).encode()).hexdigest()[:16]
    os.makedirs(onbellek_klasor, exist_ok=True)
    hedef = os.path.join(onbellek_klasor, f"foto_{h}.png")
    if not os.path.exists(hedef):
        with Image.open(yol) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im = im.resize(boyut, Image.LANCZOS)
        ara = os.path.join(onbellek_klasor, f"ham_{h}_{os.getpid()}.png")
        gec = os.path.join(onbellek_klasor, f"gec_{h}_{os.getpid()}.png")
        im.save(ara)
        if filtre:
            calistir([ffmpeg(), "-v", "error", "-y", "-i", ara, "-vf", filtre + ",format=rgb24", "-frames:v", "1", gec])
            os.remove(ara)
        else:
            os.replace(ara, gec)
        try:
            os.replace(gec, hedef)  # paralel işçiler aynı dosyayı yazarsa sonuncusu kazanır
        except OSError:
            if os.path.exists(gec):
                os.remove(gec)
    arr = np.asarray(Image.open(hedef).convert("RGB"))
    _foto_onbellek[anahtar] = arr
    return arr
