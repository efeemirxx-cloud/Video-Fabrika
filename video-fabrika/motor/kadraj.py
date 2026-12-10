"""Otomatik yeniden kadraj — yatay (16:9) videoyu dikeye (9:16) çevirirken kamerayı öznede tutar.

Sanal kameraman: yüz (YuNet) varsa yüzlere, yoksa harekete (kare farkının ağırlık merkezi) bakar; sahne kesmesinde
yeniden konumlanır, sahne içinde ölü bölge + yumuşatma ile sakin kaydırır (titreme yok). Sonuç önbelleğe yazılır
(~/.videofabrika/onbellek/kadraj/), kaynak dosyaya dokunulmaz; ses aynen taşınır.

kurgu.json:  {"kaynak": "yatay.mp4", "kadraj": "otomatik", ...}
komut:       python fabrika/fabrika.py kadraj <video> [--oran 9:16]
"""
import hashlib, json, os, subprocess
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")  # YuNet'in "Targets are not supported" uyarısı

MOD = os.path.expanduser("~/.videofabrika/modeller/yunet/face_detection_yunet_2023mar.onnx")
ONBELLEK = os.path.expanduser("~/.videofabrika/onbellek/kadraj")
SURUM = "4"


def _yuzler(det, bgr):
    import cv2
    h, w = bgr.shape[:2]
    o = 480 / max(h, w)
    k = cv2.resize(bgr, (int(w * o), int(h * o)))
    det.setInputSize((k.shape[1], k.shape[0]))
    _, f = det.detect(k)
    return [] if f is None else [(float(r[0]) / o, float(r[1]) / o, float(r[2]) / o, float(r[3]) / o, float(r[-1])) for r in f]


def yol_hesapla(yol, oran=9 / 16, ornek_fps=6.0):
    """Her kare için kırpma penceresinin sol kenarı (piksel). Döner: (xler, kırpma_genişliği, bilgi)."""
    import cv2, numpy as np
    v = cv2.VideoCapture(yol)
    fps = v.get(cv2.CAP_PROP_FPS) or 30
    n = int(v.get(cv2.CAP_PROP_FRAME_COUNT))
    W, H = int(v.get(cv2.CAP_PROP_FRAME_WIDTH)), int(v.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cw = min(W, int(round(H * oran / 2)) * 2)
    det = cv2.FaceDetectorYN.create(MOD, "", (320, 320), 0.75) if os.path.exists(MOD) else None
    adim = max(1, int(round(fps / ornek_fps)))
    noktalar, kesmeler, kaynak = [], [0], []
    onceki_g = onceki_h = None
    for i in range(0, n):
        if i % adim:  # ara kareyi çözmeden geç (sıralı okuma, arama yok)
            if not v.grab():
                break
            continue
        ok, f = v.read()
        if not ok:
            break
        k = cv2.resize(f, (160, int(160 * H / W)))
        g = cv2.cvtColor(k, cv2.COLOR_BGR2GRAY).astype("float32")
        hs = cv2.calcHist([cv2.cvtColor(k, cv2.COLOR_BGR2HSV)], [0, 1], None, [16, 8], [0, 180, 0, 256])
        hs = cv2.normalize(hs, hs).flatten()
        if onceki_h is not None and cv2.compareHist(onceki_h, hs, cv2.HISTCMP_BHATTACHARYYA) > 0.45:
            kesmeler.append(len(noktalar))
        x, kay = W / 2, "orta"
        yz = _yuzler(det, f) if det is not None else []
        if yz:
            a = np.array([[r[0] + r[2] / 2, r[2] * r[3] * r[4]] for r in yz])
            x, kay = float((a[:, 0] * a[:, 1]).sum() / a[:, 1].sum()), "yuz"
        elif onceki_g is not None and len(kesmeler) and kesmeler[-1] != len(noktalar):
            d = np.abs(g - onceki_g)
            d[d < 12] = 0
            if d.sum() > d.size * 1.5:
                x, kay = float((d.sum(axis=0) * np.arange(d.shape[1])).sum() / d.sum() * W / d.shape[1]), "hareket"
        noktalar.append((i, x))
        kaynak.append(kay)
        onceki_g, onceki_h = g, hs
    v.release()
    if not noktalar:
        return [W / 2 - cw / 2] * max(1, n), cw, {"W": W, "H": H, "fps": fps}
    # sahne sahne yumuşat: medyan + ölü bölge + ağır takip
    xs = np.array([p[1] for p in noktalar])
    sinir = kesmeler + [len(xs)]
    hedef = np.empty_like(xs)
    for a, b in zip(sinir, sinir[1:]):
        if b <= a:
            continue
        s = xs[a:b].copy()
        if len(s) >= 5:
            s = np.array([np.median(s[max(0, j - 2):j + 3]) for j in range(len(s))])
        kam = float(np.median(s[: min(len(s), 4)]))
        olu = cw * 0.12
        for j in range(len(s)):
            if abs(s[j] - kam) > olu:
                kam += (s[j] - kam - np.sign(s[j] - kam) * olu) * 0.35
            hedef[a + j] = kam
    # örnek karelerden bütün karelere doğrusal ara değer
    ix = np.array([p[0] for p in noktalar])
    tum = np.interp(np.arange(n), ix, hedef)
    for k in kesmeler[1:]:  # kesmede kayma değil sıçrama
        c = noktalar[k][0]
        tum[max(0, c - adim):c] = hedef[k - 1]
    sol = np.clip(tum - cw / 2, 0, W - cw)
    return sol.tolist(), cw, {"W": W, "H": H, "fps": fps, "ozne": {x: kaynak.count(x) for x in set(kaynak)},
                              "kesme": len(kesmeler) - 1}


def dikey(yol, oran=9 / 16, crf=16):
    """Yeniden kadrajlı dosyanın yolu (önbellekten ya da yeni üretilir). Zaten dikeyse kaynağın kendisi."""
    import cv2
    v = cv2.VideoCapture(yol)
    W, H = int(v.get(cv2.CAP_PROP_FRAME_WIDTH)), int(v.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = v.get(cv2.CAP_PROP_FPS) or 30
    v.release()
    if not W or not H:
        raise ValueError("kadraj kaynağında geçerli görüntü akışı yok")
    if W / H <= oran * 1.05:
        return yol
    st = os.stat(yol)
    anahtar = hashlib.sha1(f"{os.path.abspath(yol)}|{st.st_size}|{int(st.st_mtime)}|{oran:.4f}|{SURUM}".encode()).hexdigest()[:16]
    os.makedirs(ONBELLEK, exist_ok=True)
    cikti = os.path.join(ONBELLEK, f"{os.path.splitext(os.path.basename(yol))[0][:40]}_{anahtar}.mp4")
    if os.path.exists(cikti) and os.path.getsize(cikti) > 1000:
        return cikti
    sol, cw, bilgi = yol_hesapla(yol, oran)
    gecici = cikti + ".tmp.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{cw}x{H}", "-r", f"{fps:.5f}",
                            "-i", "-", "-i", yol, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", str(crf),
                            "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", gecici],
                           stdin=subprocess.PIPE)
    v = cv2.VideoCapture(yol)
    i = 0
    while True:
        ok, f = v.read()
        if not ok:
            break
        x = int(round(sol[min(i, len(sol) - 1)]))
        enc.stdin.write(f[:, x:x + cw].tobytes())
        i += 1
    v.release()
    enc.stdin.close()
    if enc.wait() != 0:
        raise RuntimeError("kadraj kodlaması başarısız")
    os.replace(gecici, cikti)
    with open(cikti + ".json", "w", encoding="utf-8") as f:
        json.dump({"kaynak": yol, **bilgi}, f, ensure_ascii=False)
    return cikti
