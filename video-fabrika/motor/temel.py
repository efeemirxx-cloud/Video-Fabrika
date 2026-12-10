# -*- coding: utf-8 -*-
"""Ortak yardımcılar: ffmpeg bulma, yumuşatma eğrileri, renk, JSON, yol çözümleme."""
import json
import math
import os
import shutil
import subprocess
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # video-fabrika/


# ------------------------------------------------------------------ ffmpeg
def ffmpeg():
    f = shutil.which("ffmpeg")
    if f:
        return f
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("ffmpeg bulunamadı. Kur: winget install Gyan.FFmpeg  (ya da pip install imageio-ffmpeg)")


def ffprobe():
    f = shutil.which("ffprobe")
    if f:
        return f
    sys.exit("ffprobe bulunamadı (ffmpeg paketiyle gelir).")


def calistir(args, **kw):
    """ffmpeg/ffprobe çağrısı; hata olursa stderr'in sonunu göster."""
    r = subprocess.run(args, capture_output=True, **kw)
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace") if isinstance(r.stderr, bytes) else r.stderr
        raise RuntimeError("komut başarısız: " + " ".join(map(str, args[:6])) + " ...\n" + err[-1500:])
    return r


# ------------------------------------------------------------------ JSON / yol
def oku_json(yol):
    with open(yol, "r", encoding="utf-8") as f:
        return json.load(f)


def yaz_json(yol, veri):
    os.makedirs(os.path.dirname(os.path.abspath(yol)), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)


def coz_yol(yol, taban):
    """Göreli yolu taban klasöre göre mutlak yap."""
    if not yol:
        return yol
    if os.path.isabs(yol):
        return yol
    return os.path.normpath(os.path.join(taban, yol))


# ------------------------------------------------------------------ eğriler
def sinirla(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def aralik(t, t0, t1):
    """t'nin [t0,t1] içindeki 0..1 konumu (sınırlı)."""
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    return sinirla((t - t0) / (t1 - t0))


def lerp(a, b, u):
    return a + (b - a) * u


def ease_out(u):          # kübik yavaş iniş — tek giriş animasyonları
    u = sinirla(u)
    return 1 - (1 - u) ** 3


def ease_in(u):
    u = sinirla(u)
    return u ** 3


def ease_in_out(u):       # kübik — sürekli hareketler (kamera)
    u = sinirla(u)
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def ease_out_expo(u):
    u = sinirla(u)
    return 1.0 if u >= 1 else 1 - 2 ** (-10 * u)


def ease_back(u, s=1.70158):  # hafif taşma ile yerine oturma (pop)
    u = sinirla(u)
    u -= 1
    return u * u * ((s + 1) * u + s) + 1


def yay(u, frekans=3.0, sonum=5.0):  # yaylı yerleşme 0→1
    u = max(0.0, u)
    return 1 - math.exp(-sonum * u) * math.cos(frekans * 2 * math.pi * u)


EGRILER = {
    "dogrusal": lambda u: sinirla(u), "cikis": ease_out, "giris": ease_in, "girciks": ease_in_out,
    "expo": ease_out_expo, "geri": ease_back, "yay": yay,
}


def egri(ad):
    return EGRILER.get(ad or "girciks", ease_in_out)


def gurultu1(t, tohum=0, oktav=3):
    """Deterministik pürüzsüz 1B gürültü (el kamerası, titreşim). -1..1"""
    v, amp, top = 0.0, 1.0, 0.0
    for o in range(oktav):
        f = 2 ** o
        x = t * f + tohum * 17.13 + o * 3.7
        i = math.floor(x)
        fr = x - i
        a = math.sin(i * 12.9898 + tohum * 78.233) * 43758.5453
        b = math.sin((i + 1) * 12.9898 + tohum * 78.233) * 43758.5453
        a, b = (a - math.floor(a)) * 2 - 1, (b - math.floor(b)) * 2 - 1
        s = fr * fr * (3 - 2 * fr)
        v += amp * (a + (b - a) * s)
        top += amp
        amp *= 0.5
    return v / top


# ------------------------------------------------------------------ renk
def hex_rgb(h, varsayilan=(255, 255, 255)):
    if h is None:
        return varsayilan
    if isinstance(h, (list, tuple)):
        return tuple(int(x) for x in h[:3])
    h = str(h).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return varsayilan


def renk_coz(deger, marka=None, varsayilan="#ffffff"):
    """'marka.ana' gibi referansları marka renklerinden çözer; '#rrggbb' döndürür."""
    if deger is None:
        return varsayilan
    if isinstance(deger, str) and deger.startswith("marka."):
        anahtar = deger.split(".", 1)[1]
        renkler = (marka or {}).get("renkler", {})
        return renkler.get(anahtar, varsayilan)
    return deger


# ------------------------------------------------------------------ metin
def tr_buyuk(s):
    """Türkçe doğru büyük harf: i→İ, ı→I."""
    return s.replace("i", "İ").replace("ı", "I").upper()


def tr_kucuk(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def sn_kare(t, fps):
    return int(round(t * fps))


def zaman_str(t):
    m, s = divmod(max(0.0, t), 60)
    return f"{int(m)}:{s:05.2f}"
