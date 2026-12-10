# -*- coding: utf-8 -*-
"""EffectCraft motoru: kurgu.json → EffectCraft projesi (.ecproj) → video.

vf planlar (kurgu.json, kesmeler, vekil, renk, ses, kalite raporu); EffectCraft birleştirir ve render alır. Proje
düzenlenebilir kalır: ajan EffectCraft MCP'siyle açıp anahtar kare, maske, efekt ekleyebilir, yeniden render alabilir
(`effectcraft-cli render <proje> --comp kurgu --out x.mp4`). Karmaşık kurgular için yön bu (2026-12-09 motor testi).

Eşleme:
- klipler → video/görsel katmanları: vekil + vf renk önbelleği (aynı renk), hareket = ölçek/konum anahtar kareleri
  (vf'nin kadraj hesabıyla birebir), hız = zaman esnetme.
- arka_efekt → ayar katmanı (Gaussian Blur) + düz renk katmanları; renk_flas (egri) → Multiply düz renk;
  karartma_son → siyah katman; gren → ayar katmanında Noise; vinyet / sinema_bandi → tek RGBA görsel.
- diğer grafik katmanlar → vf çizer; siyah ve beyaz zemin farkından alfa çıkarılır → ProRes 4444 bindirme (görünüm aynı).
  Uygunluk her katman için ölçülür (rastgele zeminde doğrudan çizim = bindirme mi?).
- alttaki görüntüyü örnekleyen katmanlar (uygunluk testini geçemeyen) ve 'kesme' dışı geçişler → o pencere vf'de
  pişirilir, video katmanı olarak konur.
"""
import glob
import json
import math
import os
import re
import subprocess
import threading
import time

import numpy as np
from PIL import Image

from . import hareket as HR
from . import medya as M
from . import vekil as V
from .kompozit import Kurgu, Motor, _kodlayici
from .mcp_istemci import MCP
from .temel import KOK, aralik, ease_in_out, ffmpeg, hex_rgb, sinirla

EC_BULANIK = 2.0       # vf bulanik → EffectCraft blurriness (ölçüldü: CapCut 30 ≈ EC 40 ≈ vf 20)
KOMP = "kurgu"


def ec_yolu():
    """effectcraft-cli.exe (VF_EC ortam değişkeni ya da araclar/craft/effectcraft-*/ altındaki en yeni sürüm)."""
    y = os.environ.get("VF_EC")
    if y and os.path.isfile(y):
        return y
    aday = sorted(glob.glob(os.path.join(os.path.dirname(KOK), "araclar", "craft", "effectcraft-*", "*", "effectcraft-cli.exe")))
    return aday[-1] if aday else None


# ------------------------------------------------------------------ yardımcılar
def _sadelestir(noktalar, tol):
    """[(t, [v...])] → aynı eğriyi tol içinde koruyan en az nokta (Douglas–Peucker benzeri, uçlar kalır)."""
    if len(noktalar) <= 2:
        return noktalar
    t = np.array([p[0] for p in noktalar])
    v = np.array([p[1] for p in noktalar], dtype=float)
    tut = np.zeros(len(t), bool)
    tut[0] = tut[-1] = True
    yigin = [(0, len(t) - 1)]
    while yigin:
        a, b = yigin.pop()
        if b - a < 2:
            continue
        u = (t[a + 1:b] - t[a]) / max(1e-9, t[b] - t[a])
        ara = v[a] + (v[b] - v[a]) * u[:, None]
        hata = np.abs(v[a + 1:b] - ara) / tol
        i = int(np.argmax(hata.max(axis=1)))
        if hata.max() > 1:
            j = a + 1 + i
            tut[j] = True
            yigin += [(a, j), (j, b)]
    return [noktalar[i] for i in range(len(t)) if tut[i]]


def _ornekle(f, t0, t1, fps, tol):
    n = max(1, int(math.ceil((t1 - t0) * fps)))
    noktalar = [(t0 + (t1 - t0) * i / n, list(f(t0 + (t1 - t0) * i / n))) for i in range(n + 1)]
    return _sadelestir(noktalar, np.array(tol, dtype=float))


def _alfa(katmanlar, t, W, H, ek=None):
    """Katmanları siyah ve beyaz zemine çiz → düz (straight) RGBA. ek: (W,H) maske dizisi gibi sabit bindirme."""
    s, b = Image.new("RGB", (W, H), (0, 0, 0)), Image.new("RGB", (W, H), (255, 255, 255))
    for L in katmanlar:
        if L.aktif(t):
            s, b = L.ciz(s, t), L.ciz(b, t)
    s = np.asarray(s.convert("RGB"), np.float32)
    b = np.asarray(b.convert("RGB"), np.float32)
    a = np.clip(1 - (b - s).mean(axis=2) / 255.0, 0, 1)
    renk = np.clip(s / np.maximum(a, 1e-3)[..., None], 0, 255)
    renk[a < 1e-3] = 0
    return np.dstack([renk, a * 255]).round().astype(np.uint8)


def _bindirme_uygun(L, W, H):
    """Katman alttaki görüntüden bağımsız mı? (alfa bindirmesi = doğrudan çizim)"""
    rng = np.random.RandomState(11)
    kaba = rng.randint(0, 256, (H // 24 + 1, W // 24 + 1, 3)).astype(np.uint8)
    zemin = np.asarray(Image.fromarray(kaba).resize((W, H), Image.BILINEAR))
    for u in (0.25, 0.6, 0.95):
        t = L.bas + (L.son - L.bas) * u
        if not L.aktif(t):
            continue
        rgba = _alfa([L], t, W, H).astype(np.float32)
        a = rgba[..., 3:] / 255.0
        birlesik = rgba[..., :3] * a + zemin * (1 - a)
        dogrudan = np.asarray(L.ciz(Image.fromarray(zemin), t).convert("RGB"), np.float32)
        if np.abs(birlesik - dogrudan).mean() > 1.0:
            return False
    return True


def _birlestir(araliklar, bosluk=0.0):
    out = []
    for a, b in sorted(araliklar):
        if out and a <= out[-1][1] + bosluk:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _prores(yol, W, H, fps):
    return subprocess.Popen(
        [ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
         "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-alpha_bits", "16", "-vendor", "apl0", yol],
        stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)


class _Ilerleme:
    """<klasör>/.ilerleme.json (panel canlı görünümü; kompozit._IlerlemeYazici ile aynı biçim)."""

    def __init__(self, klasor, toplam):
        self.yol, self.toplam, self.t0 = os.path.join(klasor, ".ilerleme.json"), toplam, time.time()

    def yaz(self, asama, kare=0, kalan=None, onizleme=None, cikti=None):
        v = {"asama": asama, "kare": kare, "toplam": self.toplam, "yuzde": round(100 * kare / max(1, self.toplam), 1),
             "sn": round(time.time() - self.t0, 1), "kalan_sn": kalan, "isci": 1, "motor": "EffectCraft", "zaman": time.time()}
        if onizleme:
            v["onizleme"] = onizleme
        if cikti:
            v["cikti"] = os.path.abspath(cikti)
        try:
            with open(self.yol + ".tmp", "w", encoding="utf-8") as f:
                json.dump(v, f, ensure_ascii=False)
            os.replace(self.yol + ".tmp", self.yol)
        except OSError:
            pass


# ------------------------------------------------------------------ ana iş
def _katman_sirasi(katmanlar, W, H):
    """Altta kalması gereken katmanları, kesişen üst katmanla birlikte işle."""
    yerli, bindirme, taban = [], [], []
    for i in reversed(range(len(katmanlar))):
        L = katmanlar[i]
        tip = L.d.get("tip")

        def ortusuyor(j):
            ust = katmanlar[j]
            return L.bas < ust.son and ust.bas < L.son

        if any(map(ortusuyor, taban)):
            taban.append(i)
        elif tip == "arka_efekt" or (tip == "renk_flas" and L.d.get("egri")):
            yerli.append(i)
        elif any(map(ortusuyor, yerli)):
            taban.append(i)
        elif _bindirme_uygun(L, W, H):
            bindirme.append(i)
        else:
            taban.append(i)
    return sorted(yerli), sorted(bindirme), sorted(taban)


def proje_kur(kurgu_yolu, proje, varlik, olcek=1.0, ilerleme=True, durum=None):
    """kurgu.json → .ecproj (varlıklar `varlik` klasörüne). → {"notlar": [...], "sayilar": {...}}"""
    say = (lambda s: print(s, flush=True)) if ilerleme else (lambda s: None)
    K = Kurgu(kurgu_yolu, olcek)
    W, H, fps = K.W, K.H, K.fps
    os.makedirs(varlik, exist_ok=True)
    notlar = []
    on = Motor(K)

    # 1) katmanları sınıflandır: yerli (EffectCraft'ta kurulur), bindirme (alfa), taban (pişirilir)
    yerli, bindirme, taban = _katman_sirasi(K.katmanlar, W, H)
    for i in taban:
        L = K.katmanlar[i]
        notlar.append(f"{L.d.get('tip')} ({L.bas:.2f}–{L.son:.2f} sn) katman sırası ve efekt için vf'de pişirildi")

    # 2) klip kaynakları: vekil + renk önbelleği (vf ile aynı renk); olmuyorsa klip penceresi pişirilir
    pisir = []
    kaynaklar = {}
    for k in K.klipler:
        b = K.bilgi(k["kaynak"])
        if b["tur"] == "foto":
            arr = M.foto_yukle(k["kaynak"], on._kaynak_boyutu(k), k["_renk"], K.onbellek)
            yol = os.path.join(varlik, f"foto_{k['_i']:02d}.png")
            Image.fromarray(arr).save(yol)
            kaynaklar[k["_i"]] = (yol, arr.shape[1], arr.shape[0], None, "foto", None)
            continue
        if b["tur"] != "video" or b.get("hdr"):
            pisir.append((k["bas"], k["son"]))
            notlar.append(f"klip {k['_i'] + 1}: {b['tur']}/HDR doğrudan kullanılamadı, pişirildi")
            continue
        dosya = b["dosya"]
        if k["_renk"]:
            ry = V.renkli_uret(dosya, k["_renk"])
            if not ry:
                pisir.append((k["bas"], k["son"]))
                notlar.append(f"klip {k['_i'] + 1}: renk önbelleği üretilemedi, pişirildi")
                continue
            dosya = ry
        p = M.probe(dosya, vekil_kullan=False)
        kaynaklar[k["_i"]] = (dosya, p["en"], p["boy"], b.get("kirp"), "video", p.get("fps") or fps)
    for i, k in enumerate(K.klipler):
        g = k["gecis"]
        if i > 0 and g["sure"] > 0 and g["tip"] != "kesme":
            pisir.append((k["bas"] - g["sure"] / 2, k["bas"] + g["sure"] / 2))
    for i in taban:
        L = K.katmanlar[i]
        pisir.append((L.bas, L.son))
    pisir = [(max(0.0, a), min(K.sure, b)) for a, b in _birlestir(pisir) if b > 0 and a < K.sure]

    # 3) pişirme: vf o pencerenin taban görüntüsünü (klipler + geçiş + taban katmanlar) çizer
    pisen = []
    if pisir:
        K2 = Kurgu(kurgu_yolu, olcek)
        K2.katmanlar = [K2.katmanlar[i] for i in taban]
        K2.efektler = {}
        mot = Motor(K2)
        for j, (a, b) in enumerate(pisir):
            f0, f1 = int(math.floor(a * fps)), int(math.ceil(b * fps))
            yol = os.path.join(varlik, f"pisen_{j:02d}.mp4")
            enc = _kodlayici(yol, W, H, fps, crf=12, preset="fast")
            try:
                for fn in range(f0, f1):
                    enc.stdin.write(mot.kare(fn).tobytes())
            finally:
                enc.stdin.close()
                enc.wait()
            pisen.append((yol, f0 / fps, f1 / fps))
        mot.kapat()
        say(f"  pişirilen pencere: {len(pisen)} ({sum(b - a for _, a, b in pisen):.2f} sn)")

    # 4) bindirme: aktif oldukları aralıklar → ProRes 4444 (alfa)
    BL = [K.katmanlar[i] for i in bindirme]
    bind = []
    if BL:
        etkin = [fn for fn in range(K.n_kare) if any(L.aktif(fn / fps) for L in BL)]
        araliklar = _birlestir([(fn, fn + 1) for fn in etkin], bosluk=int(fps * 0.25))
        for j, (f0, f1) in enumerate(araliklar):
            yol = os.path.join(varlik, f"bindirme_{j:02d}.mov")
            enc = _prores(yol, W, H, fps)
            try:
                for fn in range(f0, f1):
                    enc.stdin.write(_alfa(BL, fn / fps, W, H).tobytes())
                    if durum and fn % 15 == 0:
                        durum.yaz("hazirlik", 0)
            finally:
                enc.stdin.close()
                enc.wait()
            bind.append((yol, f0 / fps, f1 / fps))
        say(f"  bindirme: {len(bind)} parça ({sum(b - a for _, a, b in bind):.2f} sn), {len(BL)} grafik katman")

    # 5) sabit genel efektler: vinyet + sinema bandı → tek RGBA görsel
    ef = K.efektler
    sabit_yol = None
    if ef.get("vinyet") or ef.get("sinema_bandi"):
        m = np.ones((H, W), np.float32)
        if ef.get("vinyet"):
            y, x = np.ogrid[:H, :W]
            d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 * 0.8 + ((y - H / 2) / (H / 2)) ** 2)
            m *= 1 - ef["vinyet"] * np.clip((d - 0.55) / 0.9, 0, 1) ** 1.6
        if ef.get("sinema_bandi"):
            bb = int(H * ef["sinema_bandi"] / 2)
            m[:bb] = 0
            m[H - bb:] = 0
        sabit_yol = os.path.join(varlik, "genel_bindirme.png")
        Image.fromarray(np.dstack([np.zeros((H, W, 3), np.uint8), ((1 - m) * 255).round().astype(np.uint8)]), "RGBA").save(sabit_yol)

    # 6) EffectCraft projesi (MCP; bir ajanın yapacağı gibi)
    ec = ec_yolu()
    okuma = sorted({os.path.dirname(os.path.abspath(v[0])) for v in kaynaklar.values()} | {os.path.abspath(varlik)})
    kom = [ec, "mcp", "--empty"]
    for d in okuma:
        kom += ["--automation-read-root", d]
    kom += ["--automation-write-root", os.path.dirname(os.path.abspath(proje))]
    fontlar = os.path.join(KOK, "fontlar")
    mcp = MCP(kom, env=dict(os.environ, EFFECTCRAFT_FONT_DIRS=fontlar))
    gunluk = []

    def ex(c, p=None):
        r = mcp.cagir("execute_command", {"command": c, "params": p or {}})
        gunluk.append([c, p])
        return r

    def arac(ad, a):
        gunluk.append([ad, a])
        return mcp.cagir(ad, a)

    def kimlik(r):
        if isinstance(r, dict):
            for a in ("layer", "id"):
                if isinstance(r.get(a), int):
                    return r[a]
        raise RuntimeError(f"katman kimliği yok: {r}")

    def anahtar(lid, yol, keys):
        arac("add_keyframe", {"layer": lid, "path": yol, "keys": [{"time": round(t, 5), "value": v} for t, v in keys],
                              "interpolation": "linear", "timeBase": "comp"})

    beklenen = {}  # katman → (giriş, çıkış): kurulumdan sonra geri okunup doğrulanır

    def zamanla(lid, giris, cikis, bas=None):
        if bas is not None:
            ex("layer.timing", {"layers": [lid], "start": bas})
        # önce çıkış: giriş mevcut çıkıştan büyükse EffectCraft girişi kırpıyor (zaman eşlemeli katmanın çıkışı
        # varsayılan olarak kaynak süresidir; kaynaktan sonra başlayan klip yanlış yerde görünür)
        ex("layer.timing", {"layers": [lid], "out": cikis})
        ex("layer.timing", {"layers": [lid], "in": giris})
        beklenen[lid] = (giris, cikis)

    def duz(ad, renk, giris, cikis, opak, karisim=None):
        lid = kimlik(ex("layer.newSolid", {"name": ad, "color": renk, "width": W, "height": H}))
        if karisim:
            ex("layer.setBlendMode", {"layers": [lid], "mode": karisim})
        zamanla(lid, giris, cikis)
        if len(opak) == 1:
            arac("set_property", {"layer": lid, "path": "transform/opacity", "value": opak[0][1]})
        else:
            anahtar(lid, "transform/opacity", opak)
        return lid

    try:
        ex("comp.new", {"name": KOMP, "width": W, "height": H, "frameRate": fps, "duration": K.sure, "background": [0, 0, 0]})
        yollar = sorted({v[0] for v in kaynaklar.values()} | {p[0] for p in pisen} | {p[0] for p in bind}
                        | ({sabit_yol} if sabit_yol else set()))
        imp = ex("file.import", {"paths": yollar})
        if imp.get("errors"):
            raise RuntimeError(f"içe aktarma: {imp['errors']}")
        oge = dict(zip(yollar, imp["items"]))

        # klipler
        for k in K.klipler:
            if k["_i"] not in kaynaklar:
                continue
            dosya, sw, sh, kirp, tur, fr = kaynaklar[k["_i"]]
            if tur == "foto":
                lid = kimlik(ex("layer.addItem", {"item": oge[dosya], "time": k["bas"], "duration": k["son"] - k["bas"]}))
            else:
                # Zaman yeniden eşleme: katman başı kare ızgarasında (EffectCraft başlangıcı kareye yuvarlar), kaynak
                # zamanı anahtar karelerle. vf'nin çözücüsüyle (ffmpeg -ss + setpts + fps) aynı kaynak kareleri seçilir:
                # ilk kare ceil(baslangic·fr), n. kare + floor((n+0,5)·h), h = fr·hiz/fps (sentetik testte 120/120 kare).
                lid = kimlik(ex("layer.addItem", {"item": oge[dosya], "time": 0}))
                ex("layer.setSwitch", {"layers": [lid], "switch": "audio", "value": False})
                ex("layer.enableTimeRemap", {"layers": [lid], "value": True})
                fn0 = math.ceil((k["bas"] - k["_on"]) * fps - 1e-6)
                t0 = fn0 / fps
                baslangic = k["giris"] + (t0 - k["bas"]) * k["hiz"]
                h = fr * k["hiz"] / fps
                v0 = (math.ceil(max(0.0, baslangic) * fr - 1e-6) + 0.5 * h - 0.02) / fr if baslangic >= 0 else baslangic
                t1 = k["son"] + k["_arka"]
                # yeniden eşleme açılınca 0 ve kaynak sonunda varsayılan iki anahtar oluşur; kaynak klipten kısaysa sondaki
                # anahtar araya girip eğriyi bozar → ikisini de bizim noktalarımıza taşı (önce sondakini: sıra bozulmasın)
                vars_ = arac("get_property", {"layer": lid, "path": "timeRemap"})["keys"]
                ex("keys.set", {"layer": lid, "path": "timeRemap", "time": vars_[-1]["compTime"], "newTime": t1,
                                "value": v0 + (t1 - t0) * k["hiz"], "timeBase": "comp"})
                ex("keys.set", {"layer": lid, "path": "timeRemap", "time": vars_[0]["compTime"], "newTime": t0,
                                "value": v0, "timeBase": "comp"})
                zamanla(lid, k["bas"], k["son"])
            ayna = bool(k.get("ayna"))
            cw, ch, x0, y0 = (kirp[0], kirp[1], kirp[2], kirp[3]) if kirp else (sw, sh, 0, 0)

            def kadraj(t, k=k, sw=sw, sh=sh, cw=cw, ch=ch, x0=x0, y0=y0, ayna=ayna):
                sure = max(1e-3, k["son"] - k["bas"])
                t_ic = t - k["bas"]
                s, dx, dy = HR.hesapla(k.get("hareket"), t_ic / sure, t_ic)
                k0 = min(cw / W, ch / H)
                bw, bh = W * k0 / s, H * k0 / s
                cx = sinirla(k["odak"][0] * cw + dx * W * k0, bw / 2, cw - bw / 2) + x0
                cy = sinirla(k["odak"][1] * ch + dy * H * k0, bh / 2, ch - bh / 2) + y0
                o = s / k0
                px = W / 2 + (cx - sw / 2) * o if ayna else W / 2 - (cx - sw / 2) * o
                return [100 * o, px, H / 2 - (cy - sh / 2) * o]

            nok = _ornekle(kadraj, k["bas"], k["son"], fps, [0.02, 0.25, 0.25])
            sx = -1 if ayna else 1
            if len(nok) <= 2 and all(abs(a - b) < 1e-6 for a, b in zip(nok[0][1], nok[-1][1])):
                v = nok[0][1]
                arac("set_property", {"layer": lid, "path": "transform/scale", "value": [sx * v[0], v[0]]})
                arac("set_property", {"layer": lid, "path": "transform/position", "value": [v[1], v[2]]})
            else:
                anahtar(lid, "transform/scale", [(t, [sx * v[0], v[0]]) for t, v in nok])
                anahtar(lid, "transform/position", [(t, [v[1], v[2]]) for t, v in nok])

        # pişirilen pencereler (geçişler, örnekleyen katmanlar)
        for yol, a, b in pisen:
            kimlik(ex("layer.addItem", {"item": oge[yol], "time": a, "duration": b - a}))

        # yerli katmanlar
        for i in yerli:
            L = K.katmanlar[i]
            d = L.d
            if d["tip"] == "renk_flas":
                tepe = d.get("tepe", (L.bas + L.son) / 2)
                e = [(tepe + x, g) for x, g in d["egri"] if L.bas - 1e-6 <= tepe + x <= L.son + 1e-6]
                if len(e) >= 2:
                    duz("flas", L.c.renk(d.get("carpma_rengi", d.get("renk", "marka.ana"))), e[0][0], e[-1][0],
                        [(t, g * 100) for t, g in e], "Multiply")
                continue
            g = d.get("gecis", 0.5)
            rb, rg = L.bas + d.get("renk_gecikme", 0.0), d.get("renk_gecis", g)

            def cik(t, L=L, g=g):
                return 1 - ease_in_out(aralik(t, L.son - g, L.son)) if L.d.get("cikis") else 1.0

            def a_(t, L=L, g=g, cik=cik):
                return ease_in_out(aralik(t, L.bas, L.bas + g)) * cik(t)

            def ar_(t, rb=rb, rg=rg, cik=cik):
                return ease_in_out(aralik(t, rb, rb + rg)) * cik(t)

            if d.get("bulanik"):
                lid = kimlik(ex("layer.newAdjustment", {"name": "bulanik"}))
                zamanla(lid, L.bas, L.son)
                arac("add_effect", {"layer": lid, "effect": "Gaussian Blur", "values": {"repeatEdge": True}})
                anahtar(lid, "effects/#1/blurriness",
                        [(t, v[0]) for t, v in _ornekle(lambda t: [a_(t) * d["bulanik"] * L.k * EC_BULANIK], L.bas, L.son, 30, [0.2])])
            if d.get("karart"):
                duz("karart", "#000000", L.bas, L.son, [(t, v[0]) for t, v in _ornekle(lambda t: [a_(t) * d["karart"] * 100], L.bas, L.son, 30, [0.3])])
            if d.get("renk"):
                duz("renk", L.c.renk(d["renk"]), L.bas, L.son,
                    [(t, v[0]) for t, v in _ornekle(lambda t: [ar_(t) * d.get("opaklik", 0.4) * 100], L.bas, L.son, 30, [0.3])])

        # grafik bindirmeler ve sabit genel efektler
        for yol, a, b in bind:
            kimlik(ex("layer.addItem", {"item": oge[yol], "time": a, "duration": b - a}))
        if sabit_yol:
            kimlik(ex("layer.addItem", {"item": oge[sabit_yol], "time": 0, "duration": K.sure}))
        if ef.get("gren"):
            lid = kimlik(ex("layer.newAdjustment", {"name": "gren"}))
            zamanla(lid, 0, K.sure)
            arac("add_effect", {"layer": lid, "effect": "Noise", "values": {}})
            yolu = [p["path"] for p in arac("get_layer", {"layer": lid, "flat": True})["properties"]
                    if p["path"].startswith("effects/#1/") and "amount" in p["path"].lower()]
            if yolu:
                arac("set_property", {"layer": lid, "path": yolu[0], "value": round(ef["gren"] * 6, 3)})
            else:
                notlar.append("gren: Noise efektinin miktar ayarı bulunamadı (varsayılan kaldı)")

        if ef.get("karartma_son"):
            dk = ef["karartma_son"]
            duz("karartma_son", "#000000", K.sure - dk, K.sure, [(K.sure - dk, 0), (K.sure, 100)])

        # doğrulama: her katmanın giriş/çıkışı planla aynı mı (yarım kare tolerans)
        hatali = []
        for L in arac("get_comp", {"comp": KOMP})["layers"]:
            if L["id"] in beklenen:
                g, c = beklenen[L["id"]]
                if abs(L["in"] - g) > 0.5 / fps or abs(L["out"] - c) > 0.5 / fps:
                    hatali.append(f"{L['name']}: {L['in']:.3f}–{L['out']:.3f} (plan {g:.3f}–{c:.3f})")
        if hatali:
            raise RuntimeError("EffectCraft katman zamanları plana uymuyor: " + "; ".join(hatali[:5]))
        r = arac("save_project", {"path": os.path.abspath(proje)})
        with open(os.path.splitext(proje)[0] + ".komutlar.json", "w", encoding="utf-8") as f:
            json.dump(gunluk, f, ensure_ascii=False, indent=0)
    finally:
        mcp.kapat()
    return {"notlar": notlar, "sayilar": {"klip": len(kaynaklar), "yerli": len(yerli), "bindirme": len(bind),
                                          "pisen": len(pisen), "komut": len(gunluk)}, "kayit": r}


def render(proje, cikti, toplam, durum=None, bitrate=20000):
    """effectcraft-cli render → cikti (sessiz). İlerleme satırlarını .ilerleme.json'a aktarır."""
    kom = [ec_yolu(), "render", os.path.abspath(proje), "--comp", KOMP, "--out", os.path.abspath(cikti), "--format", "h264",
           "--bitrate", str(bitrate), "--audio", "off", "--progress"]
    gunluk = open(os.path.splitext(proje)[0] + ".render.log", "w", encoding="utf-8")
    p = subprocess.Popen(kom, stdout=gunluk, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    hata = []
    for satir in p.stderr:
        m = re.match(r"\s*progress (\d+) (\d+) ([\d.]+) ([\d.]+|-)", satir)
        if m:
            if durum:
                durum.yaz("render", int(m.group(1)), None if m.group(4) == "-" else round(float(m.group(4))))
        else:
            hata.append(satir.rstrip())
    p.wait()
    gunluk.close()
    if p.returncode != 0 or not os.path.exists(cikti):
        raise RuntimeError("EffectCraft render başarısız: " + " | ".join(hata[-5:]))


def render_video_ec(kurgu_yolu, cikti, olcek=1.0, proje=None, varlik=None, ilerleme=True):
    """kompozit.render_video ile aynı sözleşme: sessiz görüntü → cikti. Proje ve varlıkları yanında kalır."""
    t0 = time.time()
    klasor = os.path.dirname(os.path.abspath(cikti))
    proje = proje or os.path.join(klasor, "kurgu.ecproj")
    varlik = varlik or os.path.splitext(proje)[0] + "_varliklar"
    K = Kurgu(kurgu_yolu, olcek)
    durum = _Ilerleme(klasor, K.n_kare)
    durum.yaz("hazirlik", 0)
    kur = proje_kur(kurgu_yolu, proje, varlik, olcek, ilerleme, durum)
    t_kur = time.time() - t0
    if ilerleme:
        s = kur["sayilar"]
        print(f"  EffectCraft projesi: {s['klip']} klip, {s['yerli']} yerli efekt, {s['bindirme']} bindirme, "
              f"{s['pisen']} pişirme, {s['komut']} komut ({t_kur:.0f} sn) → {proje}", flush=True)
        for n in kur["notlar"]:
            print("  not: " + n, flush=True)
    t1 = time.time()
    render(proje, cikti, K.n_kare, durum)
    durum.yaz("birlestirme", K.n_kare, cikti=cikti)
    return {"kare": K.n_kare, "sure": K.sure, "sn": time.time() - t1, "hazirlik_sn": t_kur, "W": K.W, "H": K.H,
            "proje": os.path.abspath(proje), "notlar": kur["notlar"], "motor": "effectcraft"}
