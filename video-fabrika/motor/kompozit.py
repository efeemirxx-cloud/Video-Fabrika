# -*- coding: utf-8 -*-
"""Kompozitör: kurgu.json → kareler. Klip çözme, kamera hareketi, geçişler, katmanlar, bitiş efektleri.

Her kare saf bir zaman fonksiyonudur (aynı t → aynı kare), bu yüzden render parçalara bölünüp
paralel çalıştırılabilir. Kurgu şeması için README.md'ye bak.
"""
import math
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

from . import gecis as G
from . import hareket as HR
from . import katmanlar as KT
from . import medya as M
from . import renk as R
from . import vekil as V
from .temel import KOK, coz_yol, ffmpeg, oku_json, sinirla


# ------------------------------------------------------------------ kurgu yükleme
def stil_yukle(ad_veya_sozluk):
    if isinstance(ad_veya_sozluk, dict):
        return ad_veya_sozluk
    yol = ad_veya_sozluk
    if not os.path.exists(str(yol)):
        yol = os.path.join(KOK, "stiller", f"{ad_veya_sozluk}.json")
    if not os.path.exists(yol):
        raise FileNotFoundError(f"Stil bulunamadı: {ad_veya_sozluk}")
    return oku_json(yol)


def marka_yukle(m, taban):
    if isinstance(m, dict):
        m = dict(m)
        m.setdefault("_klasor", taban)
        return m
    if not m:
        return {"_klasor": taban}
    yol = coz_yol(m, taban)
    d = oku_json(yol)
    d["_klasor"] = os.path.dirname(yol)
    return d


class Kurgu:
    def __init__(self, yol_veya_sozluk, olcek=1.0):
        if isinstance(yol_veya_sozluk, dict):
            self.d = yol_veya_sozluk
            self.taban = self.d.get("_taban", os.getcwd())
        else:
            self.d = oku_json(yol_veya_sozluk)
            self.taban = os.path.dirname(os.path.abspath(yol_veya_sozluk))
        d = self.d
        self.stil = stil_yukle(d.get("stil", "afis"))
        self.marka = marka_yukle(d.get("marka"), self.taban)
        fm = d.get("format", {})
        self.W0, self.H0 = int(fm.get("en", 1080)), int(fm.get("boy", 1920))
        self.W = int(round(self.W0 * olcek / 2)) * 2
        self.H = int(round(self.H0 * olcek / 2)) * 2
        self.fps = float(fm.get("fps", self.stil.get("fps", 30)))
        self.onbellek = os.path.join(self.taban, "onbellek")
        varsayilan_renk = d.get("renk", self.stil.get("renk", "dogal"))
        from .ses import hiz_dogrula, seslendirme_parcalari

        for k in d.get("klipler", []):
            hiz_dogrula(k.get("hiz", 1))
        for parca, _ in seslendirme_parcalari(d.get("seslendirme")):
            hiz_dogrula(parca.get("hiz", 1))

        self.klipler = []
        for i, k in enumerate(d.get("klipler", [])):
            k = dict(k)
            k["_i"] = i
            k["kaynak"] = coz_yol(k["kaynak"], self.taban)
            if k.get("kadraj") == "otomatik":  # yatay kaynak → öznede kalan dikey kadraj (önbellekli ara dosya)
                from . import kadraj as KD
                k["_ozgun"] = k["kaynak"]
                k["kaynak"] = KD.dikey(k["kaynak"], self.W0 / self.H0)
            k["gecis"] = G.normalize(k.get("gecis"))
            k.setdefault("hiz", 1.0)
            k.setdefault("giris", 0.0)
            k.setdefault("odak", [0.5, 0.5])
            k["_renk"] = R.filtre(k.get("renk", varsayilan_renk))
            self.klipler.append(k)
        # geçiş payları
        for i, k in enumerate(self.klipler):
            k["_on"] = k["gecis"]["sure"] / 2 if i > 0 else 0.0
            k["_arka"] = self.klipler[i + 1]["gecis"]["sure"] / 2 if i + 1 < len(self.klipler) else 0.0
        son_klip = self.klipler[-1]["son"] if self.klipler else 0
        self.sure = float(d.get("sure", max([son_klip] + [k.get("son", 0) for k in d.get("katmanlar", [])])))
        self.n_kare = int(round(self.sure * self.fps))
        self.ctx = KT.Baglam(self.W, self.H, self.fps, self.stil, self.marka, self.taban)
        self.katmanlar = [KT.kur(k, self.ctx) for k in d.get("katmanlar", [])]
        ef = dict(self.stil.get("efektler", {}))
        ef.update(d.get("efektler", {}))
        self.efektler = ef
        self._bilgi = {}

    def bilgi(self, yol):
        if yol not in self._bilgi:
            b = M.probe(yol)
            if b["tur"] == "video":
                k = M.siyah_bant(b)
                if k:
                    b["kirp"] = k
                    b["en"], b["boy"] = k[0], k[1]
            self._bilgi[yol] = b
        return self._bilgi[yol]

    def dogrula(self):
        """Kurgudaki olası sorunları listele (render'dan önce)."""
        uyarilar = []
        onceki_son = None
        for k in self.klipler:
            ad = f"klip {k['_i']+1} ({os.path.basename(k['kaynak'])})"
            if not os.path.exists(k["kaynak"]):
                uyarilar.append(f"{ad}: dosya yok")
                continue
            b = self.bilgi(k["kaynak"])
            if k["son"] <= k["bas"]:
                uyarilar.append(f"{ad}: son <= bas")
            if onceki_son is not None and abs(k["bas"] - onceki_son) > 1e-3:
                uyarilar.append(f"{ad}: önceki klip {onceki_son:.3f}'de bitiyor ama bu {k['bas']:.3f}'de başlıyor (boşluk/çakışma)")
            onceki_son = k["son"]
            if b["tur"] == "video":
                bas_src = k["giris"] - k["_on"] * k["hiz"]
                gson_ = min(k["son"] + k["_arka"], k.get("gorunur_son", 1e9))  # kapanış kartının arkası görünmez
                son_src = k["giris"] + (gson_ - k["bas"]) * k["hiz"]
                if bas_src < -0.01:
                    uyarilar.append(f"{ad}: geçiş payı için kaynak başından {-bas_src:.2f} sn önce gerekiyor (giris'i artır)")
                if son_src > b["sure"] + 0.01:
                    uyarilar.append(f"{ad}: kaynak {b['sure']:.2f} sn ama {son_src:.2f} sn'ye kadar isteniyor (son kare donar)")
                # kaynakta sahne kesmesi geçiyor mu? (ekranda görünen kısım için)
                try:
                    from . import cekim as C
                    gson = min(k["son"], k.get("gorunur_son", k["son"]))
                    gecen = C.kesme_gecen(C.cekimler(k["kaynak"]), k["giris"], (gson - k["bas"]) * k["hiz"])
                    if gecen:
                        uyarilar.append(f"{ad}: kaynakta {', '.join(f'{x:.2f}' for x in gecen)} sn'deki sahne kesmesinden geçiyor "
                                        f"(klipte istenmeyen ikinci çekim görünür)")
                except Exception as e:  # analiz yapılamazsa kurguyu durdurma
                    uyarilar.append(f"{ad}: sahne analizi yapılamadı ({e})")
        if self.klipler and self.klipler[0]["bas"] > 1e-3:
            uyarilar.append("ilk klip 0'da başlamıyor")
        return uyarilar


# ------------------------------------------------------------------ render motoru
try:  # isteğe bağlı hızlandırıcı: pip install opencv-python-headless
    import cv2 as _cv2
    _cv2.setNumThreads(1)  # paralellik işçilerden gelir
except Exception:
    _cv2 = None


class Motor:
    def __init__(self, kurgu):
        self.K = kurgu
        self.coz = {}       # klip index → (çözücü, sıradaki kare no)
        self.foto = {}

    def _kaynak_boyutu(self, k):
        b = self.K.bilgi(k["kaynak"])
        ms = HR.maks_olcek(k.get("hareket"))
        kap = M.kaplama_boyutu(b["en"], b["boy"], self.K.W, self.K.H, ms)
        # OpenCV warp kaynağı tek adımda tuvale örnekler. Videoyu ffmpeg'de kaplama boyutuna BÜYÜTMEK hem boşa iş
        # (~15 ms/kare/işçi) hem çift örnekleme (yumuşama): kaynak kaplamadan büyük değilse doğal boyutunda çöz.
        # (Büyük kaynak — vekilsiz 4K — ffmpeg'de küçültülür; bu ucuz ve aktarılan baytı azaltır.)
        if _cv2 is not None and b["tur"] == "video" and b["en"] * b["boy"] <= kap[0] * kap[1]:
            return b["en"] - b["en"] % 2, b["boy"] - b["boy"] % 2
        return kap

    def _ham(self, k, fn):
        """Klibin fn. çıktı karesindeki kaynak görüntüsü (numpy)."""
        K = self.K
        b = K.bilgi(k["kaynak"])
        boy = self._kaynak_boyutu(k)
        if b["tur"] == "foto":
            i = k["_i"]
            if i not in self.foto:
                self.foto[i] = M.foto_yukle(k["kaynak"], boy, k["_renk"], K.onbellek)
            return self.foto[i]
        i = k["_i"]
        durum = self.coz.get(i)
        if durum is None or durum[1] != fn:
            if durum:
                durum[0].kapat()
            t = fn / K.fps
            src = k["giris"] + (t - k["bas"]) * k["hiz"]
            bb, filtre = b, k["_renk"]
            if filtre and not b.get("hdr") and not b.get("kirp"):  # önceden renklendirilmiş kopya varsa LUT'u atla
                ry = V.renkli_yol(b["dosya"], filtre)
                if ry and os.path.exists(ry):
                    bb, filtre = {**b, "dosya": ry}, ""
            dec = M.VideoCozucu(bb, src, k["hiz"], K.fps, boy, filtre)
            durum = [dec, fn]
            self.coz[i] = durum
        kare = durum[0].sonraki()
        durum[1] = fn + 1
        return kare

    def _kapat_bitenler(self, fn):
        t = fn / self.K.fps
        for i in list(self.coz):
            k = self.K.klipler[i]
            if t > k["son"] + k["_arka"] + 0.5:
                self.coz[i][0].kapat()
                del self.coz[i]
        for i in list(self.foto):
            k = self.K.klipler[i]
            if t > k["son"] + k["_arka"] + 0.5:
                del self.foto[i]

    def klip_kare(self, k, fn):
        K = self.K
        t = fn / K.fps
        ham = self._ham(k, fn)
        sh, sw = ham.shape[:2]
        sure = max(1e-3, k["son"] - k["bas"])
        t_ic = t - k["bas"]
        s, dx, dy = HR.hesapla(k.get("hareket"), t_ic / sure, t_ic)
        k0 = min(sw / K.W, sh / K.H)
        bw, bh = K.W * k0 / s, K.H * k0 / s
        cx = k["odak"][0] * sw + dx * K.W * k0
        cy = k["odak"][1] * sh + dy * K.H * k0
        cx = sinirla(cx, bw / 2, sw - bw / 2)
        cy = sinirla(cy, bh / 2, sh - bh / 2)
        box = (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2)
        if _cv2 is not None:  # OpenCV varsa ~10× hızlı (aynı çift doğrusal örnekleme)
            sx, sy = bw / K.W, bh / K.H
            A = np.float32([[sx, 0, box[0] + 0.5 * sx - 0.5], [0, sy, box[1] + 0.5 * sy - 0.5]])
            arr = _cv2.warpAffine(ham, A, (K.W, K.H), flags=_cv2.INTER_LINEAR | _cv2.WARP_INVERSE_MAP,
                                  borderMode=_cv2.BORDER_REPLICATE)
            return arr[:, ::-1].copy() if k.get("ayna") else arr
        im = Image.fromarray(ham).resize((K.W, K.H), Image.BILINEAR, box=box)
        if k.get("ayna"):
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        return np.asarray(im)

    def kare(self, fn):
        K = self.K
        t = fn / K.fps
        kl = K.klipler
        if not kl:
            arr = np.zeros((K.H, K.W, 3), np.uint8)
        else:
            i = 0
            for j, k in enumerate(kl):
                if t >= k["bas"]:
                    i = j
            k = kl[i]
            g_in = k["gecis"]
            g_out = kl[i + 1]["gecis"] if i + 1 < len(kl) else None
            if i > 0 and g_in["sure"] > 0 and t < k["bas"] + g_in["sure"] / 2:
                u = (t - (k["bas"] - g_in["sure"] / 2)) / g_in["sure"]
                A = self.klip_kare(kl[i - 1], fn)
                B = self.klip_kare(k, fn)
                arr = G.uygula(g_in, A, B, u)
            elif g_out and g_out["sure"] > 0 and t >= kl[i + 1]["bas"] - g_out["sure"] / 2:
                u = (t - (kl[i + 1]["bas"] - g_out["sure"] / 2)) / g_out["sure"]
                A = self.klip_kare(k, fn)
                B = self.klip_kare(kl[i + 1], fn)
                arr = G.uygula(g_out, A, B, u)
            else:
                arr = self.klip_kare(k, fn)
        self._kapat_bitenler(fn)
        im = Image.fromarray(arr)
        for L in K.katmanlar:
            if L.aktif(t):
                im = L.ciz(im, t)
        arr = np.asarray(im.convert("RGB"))
        ef = K.efektler
        if ef.get("vinyet"):
            arr = R.vinyet(arr, ef["vinyet"])
        if ef.get("gren"):
            arr = R.gren(arr, ef["gren"], fn)
        if ef.get("sinema_bandi"):
            arr = R.sinema_bandi(arr, ef["sinema_bandi"])
        if ef.get("karartma_son"):  # videonun sonunda siyaha in
            d = ef["karartma_son"]
            a = sinirla((t - (K.sure - d)) / d)
            if a > 0:
                arr = (arr.astype(np.float32) * (1 - a)).astype(np.uint8)
        return arr

    def kapat(self):
        for d in self.coz.values():
            d[0].kapat()
        self.coz.clear()


# ------------------------------------------------------------------ çıktılar
def _kodlayici(yol, W, H, fps, crf=18, preset="medium", threads=3):
    return subprocess.Popen(
        [ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
         "-i", "-", "-c:v", "libx264", "-threads", str(threads), "-preset", preset, "-crf", str(crf), "-maxrate", "16M", "-bufsize", "32M",
         "-pix_fmt", "yuv420p",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", yol],
        stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)


def _onizleme_yaz(arr, yol, en=360):
    """Panelin canlı görünümü için küçük JPEG (atomik yazım; okuyan varsa sessizce geç)."""
    try:
        h, w = arr.shape[:2]
        im = Image.fromarray(arr).resize((en, max(1, round(h * en / w))))
        gec = yol + ".tmp"
        im.save(gec, "JPEG", quality=72)
        os.replace(gec, yol)
    except Exception:
        pass


def parca_render(args):
    """(kurgu_yolu_veya_dict, olcek, f0, f1, cikti) → cikti. Paralel işçi.
    İlerleme: <cikti>.say (biten kare sayısı) ve _parcalar/onizleme.jpg (panelin canlı görünümü)."""
    kaynak, olcek, f0, f1, cikti, crf, preset = args
    K = Kurgu(kaynak, olcek)
    mot = Motor(K)
    enc = _kodlayici(cikti, K.W, K.H, K.fps, crf, preset)
    say = cikti + ".say"
    onizleme = os.path.join(os.path.dirname(cikti), "onizleme.jpg")
    son = 0.0
    try:
        for fn in range(f0, f1):
            arr = mot.kare(fn)
            enc.stdin.write(arr.tobytes())
            simdi = time.time()
            if simdi - son > 0.7 or fn == f1 - 1:
                son = simdi
                try:
                    with open(say, "w") as f:
                        f.write(str(fn - f0 + 1))
                except OSError:
                    pass
                _onizleme_yaz(arr, onizleme)
    finally:
        mot.kapat()
        enc.stdin.close()
        enc.wait()
    return cikti


class _IlerlemeYazici:
    """Render sürerken <klasör>/.ilerleme.json yazar (panel canlı ilerleme + önizleme için okur)."""

    def __init__(self, klasor, gecici, isler, toplam, t0):
        import json
        import threading
        self.json, self.yol, self.gecici, self.isler, self.toplam, self.t0 = json, os.path.join(klasor, ".ilerleme.json"), gecici, isler, toplam, t0
        self.dur = threading.Event()
        threading.Thread(target=self._dongu, daemon=True).start()

    def _yaz(self, veri):
        try:
            gec = self.yol + ".tmp"
            with open(gec, "w", encoding="utf-8") as f:
                self.json.dump(veri, f, ensure_ascii=False)
            os.replace(gec, self.yol)
        except OSError:
            pass

    def _dongu(self):
        while not self.dur.wait(0.5):
            biten = 0
            for i in self.isler:
                try:
                    with open(i[4] + ".say") as f:
                        biten += int(f.read() or 0)
                except (OSError, ValueError):
                    pass
            sn = time.time() - self.t0
            self._yaz({"asama": "render", "kare": biten, "toplam": self.toplam, "yuzde": round(100 * biten / max(1, self.toplam), 1),
                       "sn": round(sn, 1), "kalan_sn": round(sn * (self.toplam - biten) / biten, 0) if biten else None,
                       "isci": len(self.isler), "onizleme": os.path.join(self.gecici, "onizleme.jpg"), "zaman": time.time()})

    def bitir(self, cikti):
        self.dur.set()
        self._yaz({"asama": "birlestirme", "kare": self.toplam, "toplam": self.toplam, "yuzde": 100,
                   "sn": round(time.time() - self.t0, 1), "cikti": os.path.abspath(cikti), "zaman": time.time()})


def varsayilan_isci():
    """Çekirdek başına ~2 süreç (Python + çözücü + kodlayıcı) düşer; 28 çekirdekte 14 işçi."""
    return max(1, min(12, (os.cpu_count() or 4) // 2))


def render_video(kurgu_yolu, cikti, olcek=1.0, isci=None, crf=18, preset="medium", ilerleme=True, renk_onbellek=False):
    """Görüntüyü (sessiz) render et. Parçalara bölüp paralel çalıştırır, sonra birleştirir."""
    t_hazir = time.time()
    K = Kurgu(kurgu_yolu, olcek)
    n = K.n_kare
    # fotoğraf önbelleğini işçilerden önce hazırla (yarış olmasın)
    on = Motor(K)
    for k in K.klipler:
        if K.bilgi(k["kaynak"])["tur"] == "foto":
            M.foto_yukle(k["kaynak"], on._kaynak_boyutu(k), k["_renk"], K.onbellek)
    # renk filtresini kullanılan her videoya bir kez uygula (önbellekli; seri boyunca paylaşılır)
    renkli = {}
    for k in K.klipler:
        b = K.bilgi(k["kaynak"])
        if b["tur"] != "foto" and k["_renk"] and not b.get("hdr") and not b.get("kirp"):
            renkli[(b["dosya"], k["_renk"])] = 1
    if renkli and renk_onbellek:  # tüm dosyayı bir kez renklendirir: aynı çekimlerle çok render yapılacaksa kazandırır
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=6) as ex:
            list(ex.map(lambda a: V.renkli_uret(*a), renkli))
        if ilerleme:
            print(f"  renk önbelleği hazır ({len(renkli)} video, {time.time()-t_hazir:.0f} sn)", flush=True)
    if isci is None:
        isci = varsayilan_isci()
    isci = max(1, min(isci, n // 30 or 1))
    gecici = os.path.join(os.path.dirname(os.path.abspath(cikti)), "_parcalar")
    os.makedirs(gecici, exist_ok=True)
    sinirlar = [round(n * i / isci) for i in range(isci + 1)]
    isler = [(kurgu_yolu, olcek, sinirlar[i], sinirlar[i + 1], os.path.join(gecici, f"p{i:02d}.mp4"), crf, preset)
             for i in range(isci) if sinirlar[i + 1] > sinirlar[i]]
    t0 = time.time()
    izleyici = _IlerlemeYazici(os.path.dirname(os.path.abspath(cikti)), gecici, isler, n, t0)
    try:
        if len(isler) == 1:
            parca_render(isler[0])
        else:
            import multiprocessing as mp
            with mp.get_context("spawn").Pool(len(isler)) as pool:
                for k, _ in enumerate(pool.imap_unordered(parca_render, isler), 1):
                    if ilerleme:
                        print(f"  parça {k}/{len(isler)} bitti ({time.time()-t0:.0f} sn)", flush=True)
    finally:
        izleyici.bitir(cikti)
    liste = os.path.join(gecici, "liste.txt")
    with open(liste, "w", encoding="utf-8") as f:
        for _, _, _, _, p, _, _ in isler:
            f.write(f"file '{os.path.abspath(p)}'\n")
    subprocess.run([ffmpeg(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", cikti], check=True)
    for _, _, _, _, p, _, _ in isler:
        os.remove(p)
        try:
            os.remove(p + ".say")
        except OSError:
            pass
    os.remove(liste)
    try:
        os.remove(os.path.join(gecici, "onizleme.jpg"))
    except OSError:
        pass
    try:
        os.rmdir(gecici)
    except OSError:
        pass
    return {"kare": n, "sure": K.sure, "sn": time.time() - t0, "W": K.W, "H": K.H}


def kareler(kurgu_yolu, numaralar, klasor, olcek=0.5):
    """Seçili kareleri JPG olarak kaydet (önizleme / kontrol)."""
    K = Kurgu(kurgu_yolu, olcek)
    os.makedirs(klasor, exist_ok=True)
    out = []
    for fn in numaralar:
        fn = max(0, min(K.n_kare - 1, int(fn)))
        mot = Motor(K)  # her kare için taze çözücü (atlamalı erişim)
        arr = mot.kare(fn)
        mot.kapat()
        p = os.path.join(klasor, f"k{fn:05d}.jpg")
        Image.fromarray(arr).save(p, quality=88)
        out.append(p)
    return out
