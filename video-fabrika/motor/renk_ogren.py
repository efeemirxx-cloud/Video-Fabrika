# -*- coding: utf-8 -*-
"""Renk öğrenme: bir CapCut taslağı + o taslağın dışa aktarılmış videosu → kullanıcının "görünümü" (3B LUT, .cube).

Fikir: CapCut taslağı (draft_content.json) her klibin hangi ham dosyanın hangi saniyesinden, hangi hızla ve hangi
ölçekle çıktıya girdiğini söyler. Böylece çıktıdaki her kare için aynı ham kare bulunur → (ham, çıktı) renk çiftleri.

  1) eşleme   t_çıktı ∈ segment  →  t_ham = kaynak_başı + (t_çıktı − hedef_başı) · hız ;  ölçek s → merkezden 1/s kırp
  2) hizalama el kamerası/zaman kayması için: iki kare bulanıklaştırılıp ±16 px kaydırmada parlaklık korelasyonu
              en yüksek kayma seçilir; korelasyon < 0,93 olan çift atılır (efektli/yanlış eşleşmiş kareler)
  3) model    3. derece polinom renk dönüşümü (20 terim, kanallar arası):
                 y = Φ(r,g,b) · M ,  Φ = [1, r, g, b, r², g², b², rg, rb, gb, r³, g³, b³, rgb, r²g, r²b, g²r, g²b, b²r, b²g]
              sırt (ridge) regresyonu: M = (ΦᵀΦ + λI)⁻¹ Φᵀ Y ,  λ = 1e-3
              (0905'te: kimlik hatası 20,5 → 6,5 / 255 — test kliplerinde)
  4) LUT      M, 33³ ızgarada değerlendirilip .cube yazılır → ffmpeg lut3d ile her klibe uygulanır.
Ham kareler vekil ile aynı ton eşlemeden geçer (motor/vekil.py), yani LUT "vekil → kullanıcının çıktısı" dönüşümüdür.
"""
import json
import os
import subprocess

import numpy as np

from .temel import ffmpeg
from .vekil import TON

W, H = 135, 240
HDR = f"zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,{TON},zscale=t=bt709:m=bt709:r=tv,format=yuv420p"


def _kare(yol, t, vf):
    p = subprocess.run([ffmpeg(), "-v", "error", "-ss", f"{t:.4f}", "-i", yol, "-frames:v", "1", "-vf", vf,
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    a = np.frombuffer(p.stdout, np.uint8)
    return a[:W * H * 3].reshape(H, W, 3) if a.size >= W * H * 3 else None


def _bulanik(x, k=5):
    c = np.cumsum(np.cumsum(np.pad(x, ((k, k), (k, k), (0, 0)), mode="edge"), 0), 1)
    return (c[2 * k:, 2 * k:] - c[:-2 * k, 2 * k:] - c[2 * k:, :-2 * k] + c[:-2 * k, :-2 * k]) / (4 * k * k)


def ciftler(taslak, cikti_video, hdr_mi=None, olasilik=(0.3, 0.7)):
    """→ (X, Y, segment_no) piksel renkleri [0..1]"""
    if os.path.isdir(taslak):
        taslak = os.path.join(taslak, "draft_content.json")
    d = json.load(open(taslak, encoding="utf-8"))
    vid = {v["id"]: v for v in d["materials"]["videos"]}
    seg_iz = [t for t in d["tracks"] if t["type"] == "video"][0]["segments"]
    XA, XB, S = [], [], []
    R = 16
    for i, s in enumerate(seg_iz):
        v = vid.get(s["material_id"], {})
        if v.get("type") != "video" or not v.get("path") or s.get("common_keyframes") or not os.path.exists(v["path"]):
            continue
        tr, sr = s["target_timerange"], s["source_timerange"]
        sp, sc = s.get("speed") or 1.0, s["clip"]["scale"]["x"]
        hdr = hdr_mi if hdr_mi is not None else _hdr(v["path"])
        for f in olasilik:
            t = (tr["start"] + tr["duration"] * f) / 1e6
            ts = sr["start"] / 1e6 + (t - tr["start"] / 1e6) * sp
            cw, ch = int(1080 / sc) // 2 * 2, int(1920 / sc) // 2 * 2
            a = _kare(v["path"], ts, (HDR + "," if hdr else "") + f"scale=1080:1920,crop={cw}:{ch},scale={W}:{H}:flags=area")
            b = _kare(cikti_video, t, f"scale={W}:{H}:flags=area")
            if a is None or b is None:
                continue
            a, b = _bulanik(a.astype(np.float32) / 255), _bulanik(b.astype(np.float32) / 255)
            ga, gb = a.mean(-1), b.mean(-1)
            en = (-1, 0, 0)
            for dy in range(-R, R + 1, 2):
                for dx in range(-10, 11, 2):
                    c = np.corrcoef(ga[R + dy:H - R + dy, 10 + dx:W - 10 + dx].ravel(), gb[R:H - R, 10:W - 10].ravel())[0, 1]
                    if c > en[0]:
                        en = (c, dy, dx)
            c, dy, dx = en
            if c > 0.93:
                XA.append(a[R + dy:H - R + dy:3, 10 + dx:W - 10 + dx:3].reshape(-1, 3))
                XB.append(b[R:H - R:3, 10:W - 10:3].reshape(-1, 3))
                S.append(np.full(XA[-1].shape[0], i))
    if not XA:
        raise ValueError("eşleşen kare bulunamadı (taslaktaki ham dosyalar yerinde mi, video bu taslağın çıktısı mı?)")
    return np.concatenate(XA), np.concatenate(XB), np.concatenate(S)


def _hdr(yol):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer",
                        "-of", "csv=p=0", yol], capture_output=True)
    return r.stdout.decode().strip() in ("arib-std-b67", "smpte2084")


def phi(x):
    r, g, b = x[:, 0], x[:, 1], x[:, 2]
    return np.stack([np.ones_like(r), r, g, b, r * r, g * g, b * b, r * g, r * b, g * b, r ** 3, g ** 3, b ** 3,
                     r * g * b, r * r * g, r * r * b, g * g * r, g * g * b, b * b * r, b * b * g], 1)


def uydur(X, Y, S=None, lam=1e-3):
    """→ (M, rapor)"""
    rap = {}
    if S is not None and len(set(S.tolist())) >= 4:
        te = S % 4 == 1
        F = phi(X[~te])
        M = np.linalg.solve(F.T @ F + lam * np.eye(F.shape[1]), F.T @ Y[~te])
        rap["kimlik_hata"] = round(float(np.abs(X[te] - Y[te]).mean() * 255), 2)
        rap["test_hata"] = round(float(np.abs(np.clip(phi(X[te]) @ M, 0, 1) - Y[te]).mean() * 255), 2)
    F = phi(X)
    M = np.linalg.solve(F.T @ F + lam * np.eye(F.shape[1]), F.T @ Y)
    rap["piksel"] = int(len(X))
    return M, rap


def cube_yaz(M, yol, baslik="vf", N=33):
    g = np.linspace(0, 1, N)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")  # .cube: kırmızı en hızlı değişir
    y = np.clip(phi(np.stack([r.ravel(), gg.ravel(), b.ravel()], 1)) @ M, 0, 1)
    with open(yol, "w", encoding="ascii") as f:
        f.write(f'TITLE "{baslik}"\nLUT_3D_SIZE {N}\n')
        for v in y:
            f.write("%.5f %.5f %.5f\n" % tuple(v))
    return yol


def ogren(taslak, cikti_video, ad, klasor):
    X, Y, S = ciftler(taslak, cikti_video)
    M, rap = uydur(X, Y, S)
    os.makedirs(klasor, exist_ok=True)
    yol = cube_yaz(M, os.path.join(klasor, ad + ".cube"), f"{ad}: {os.path.basename(os.path.dirname(taslak) if taslak.endswith('.json') else taslak)} CapCut kurgusundan")
    rap["segment"] = len(set(S.tolist()))
    return yol, rap
