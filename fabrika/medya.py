"""Medya bankası — markanın bütün malzemesini (çekim, görsel, stok, ilham, Flow klipleri) sahne sahne dizinler ve
anlamla aranır hâle getirir ("ızgarada köfte", "dükkânın dış cephesi", "gülümseyen çocuk").

Modeller (~/.videofabrika/modeller, yerel, internetsiz çalışır):
  • SigLIP 2 (görsel ↔ metin gömme), • opus-mt-tr-en (Türkçe sorguyu İngilizceye çevirir; SigLIP İngilizcede çok daha
    isabetli), • YuNet (yüz sayısı), • Whisper (varsa: çekimdeki konuşma da aranır).
Dizin markanın klasöründe: <marka>/.medya/ (dizin.json + vektor.npy + kareler/). Kaynak dosyalara dokunmaz; artımlı
(değişmeyen dosya yeniden işlenmez).

  python fabrika/fabrika.py medya dizinle <marka>
  python fabrika/fabrika.py medya ara <marka> "ızgarada köfte" [--n 8] [--tur video|gorsel] [--dikey]
  python fabrika/fabrika.py medya durum <marka>
"""
import datetime as dt
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, BadZipFile

import hafiza as H
from guvenlik import dosya_kilidi, json_yaz
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")  # YuNet'in "Targets are not supported" uyarısı

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.expanduser("~/.videofabrika/modeller")
VIDEO = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi")
GORSEL = (".jpg", ".jpeg", ".png", ".webp")
KLASORLER = ("cekimler", "gorseller", "stok", "ilham", "kurgu")
ATLA = re.compile(r"[\\/]ilham[\\/](tasarim|video|site)[\\/]|[\\/](\.medya|\.gecmis|cikti|qa|_onizleme|fontlar)[\\/]|\.kapak|\.karsilastirma|qa_|_kontrol", re.I)
_S = {}


def _oturum(ad):
    if ad not in _S:
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = min(8, os.cpu_count() or 4)
        if "text_model" in ad:  # büyük sözlüklü metin modeli: grafik iyileştirmesi yüklemeyi 3× yavaşlatıyor, kazancı yok
            so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
        _S[ad] = ort.InferenceSession(os.path.join(MOD, ad), so, providers=["CPUExecutionProvider"])
    return _S[ad]


def _tok(ad, yol):
    if ad not in _S:
        from tokenizers import Tokenizer
        if ad == "mt":  # Eski Marian tokenizer şemasını bellekte düzelt.
            with open(yol, encoding="utf-8") as f:
                veri = json.load(f)
            veri["normalizer"] = None
            _S[ad] = Tokenizer.from_str(json.dumps(veri))
        else:
            _S[ad] = Tokenizer.from_file(yol)
    return _S[ad]


def hazir():
    from importlib.util import find_spec

    gerek = ["siglip2-base/onnx/vision_model.onnx", "siglip2-base/onnx/text_model_fp16.onnx", "siglip2-base/tokenizer.json"]
    eksik = [g for g in gerek if not os.path.isfile(os.path.join(MOD, g))]
    eksik += [a for a in ("onnxruntime", "tokenizers", "numpy", "cv2") if find_spec(a) is None]
    return not eksik, eksik


def yardimci_durum():
    ceviri = ("tokenizer.json", "vocab.json", "onnx/encoder_model_quantized.onnx", "onnx/decoder_model_quantized.onnx")
    return {
        "ceviri": all(os.path.isfile(os.path.join(MOD, "opus-mt-tr-en", x)) for x in ceviri),
        "yunet": os.path.isfile(os.path.join(MOD, "yunet", "face_detection_yunet_2023mar.onnx")),
    }


def gorsel_gom(rgbler):
    """RGB uint8 kareler (H,W,3) → birim vektörler (n,768)."""
    import numpy as np
    from PIL import Image
    x = np.stack([(np.asarray(Image.fromarray(r).resize((224, 224), Image.BICUBIC), dtype=np.float32) / 255 - 0.5) / 0.5
                  for r in rgbler]).transpose(0, 3, 1, 2)
    out = []
    for i in range(0, len(x), 16):
        out.append(_oturum("siglip2-base/onnx/vision_model.onnx").run(["pooler_output"], {"pixel_values": x[i:i + 16]})[0])
    v = np.concatenate(out).astype("float32")
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def metin_gom(metinler):
    import numpy as np
    t = _tok("sig", os.path.join(MOD, "siglip2-base", "tokenizer.json"))
    pad, eos = t.token_to_id("<pad>"), t.token_to_id("<eos>")
    ids = []
    for m in metinler:
        e = t.encode(m.lower(), add_special_tokens=False).ids[:63] + [eos]
        ids.append(e + [pad] * (64 - len(e)))
    v = _oturum("siglip2-base/onnx/text_model_fp16.onnx").run(["pooler_output"], {"input_ids": np.array(ids, dtype=np.int64)})[0]
    v = v.astype("float32")
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def cevir(metin):
    """Türkçe → İngilizce (opus-mt, açgözlü çözme). Çeviri yoksa metnin kendisi."""
    import numpy as np
    try:
        d = os.path.join(MOD, "opus-mt-tr-en")
        t = _tok("mt", os.path.join(d, "tokenizer.json"))
        if "mt_v" not in _S:
            _S["mt_v"] = {i: k for k, i in json.load(open(os.path.join(d, "vocab.json"), encoding="utf-8")).items()}
            _S["mt_yasak"] = [i for i, k in _S["mt_v"].items() if "♪" in k]
        v = _S["mt_v"]
        x = np.array([t.encode(metin).ids], dtype=np.int64)
        m = np.ones_like(x)
        h = _oturum("opus-mt-tr-en/onnx/encoder_model_quantized.onnx").run(None, {"input_ids": x, "attention_mask": m})[0]
        dec = _oturum("opus-mt-tr-en/onnx/decoder_model_quantized.onnx")
        y = [62388]
        for _ in range(32):
            lg = dec.run(["logits"], {"input_ids": np.array([y], dtype=np.int64), "encoder_hidden_states": h,
                                      "encoder_attention_mask": m})[0][0, -1]
            lg[62388] = -1e9
            lg[_S["mt_yasak"]] = -1e9
            n = int(lg.argmax())
            if n == 0:
                break
            y.append(n)
        return "".join(v.get(i, "") for i in y[1:]).replace("▁", " ").strip(" .") or metin
    except Exception:
        return metin


# ---------------------------------------------------------------- kare ölçüleri
def _yuz(bgr):
    import cv2
    if "yunet" not in _S:
        try:
            _S["yunet"] = (cv2.FaceDetectorYN.create(os.path.join(MOD, "yunet", "face_detection_yunet_2023mar.onnx"), "", (320, 320), 0.7)
                           if yardimci_durum()["yunet"] else None)
        except (AttributeError, cv2.error):
            _S["yunet"] = None
    if _S["yunet"] is None:
        return []
    h, w = bgr.shape[:2]
    o = 320 / max(h, w)
    k = cv2.resize(bgr, (int(w * o), int(h * o)))
    _S["yunet"].setInputSize((k.shape[1], k.shape[0]))
    _, f = _S["yunet"].detect(k)
    return [] if f is None else [[float(a) / o for a in r[:4]] for r in f]


def _olcu(bgr):
    import cv2, numpy as np
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    s = cv2.resize(g, (360, int(360 * g.shape[0] / g.shape[1])))
    return {"netlik": round(float(cv2.Laplacian(s, cv2.CV_64F).var()), 1), "parlaklik": round(float(s.mean()), 1),
            "yuz": len(_yuz(bgr))}


def _sahneler(yol, adim=0.25):
    """Videoyu adım adım okur, renk histogramı sıçramasında böler. Döner: (sahneler, süre, w, h)."""
    import cv2, numpy as np
    v = cv2.VideoCapture(yol)
    fps = v.get(cv2.CAP_PROP_FPS) or 30
    n = int(v.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w, h = int(v.get(cv2.CAP_PROP_FRAME_WIDTH)), int(v.get(cv2.CAP_PROP_FRAME_HEIGHT))
    sure = n / fps if n else 0
    kareler, her = [], max(1, int(round(fps * adim)))
    for i in range(n or 10 ** 7):  # sıralı okuma: ara kareleri çözmeden geç (arama çok yavaş)
        if i % her:
            if not v.grab():
                break
            continue
        ok, f = v.read()
        if not ok:
            break
        if f.shape[1] > 960:  # gömme ve ölçü için 960 px yeter
            f = cv2.resize(f, (960, int(960 * f.shape[0] / f.shape[1])))
        kareler.append((i / fps, f))
    v.release()
    if not kareler:
        return [], sure, w, h
    hs, hareket = [], [0.0]
    onceki = None
    for _, f in kareler:
        k = cv2.resize(f, (96, 96))
        hsv = cv2.cvtColor(k, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256])
        hs.append(cv2.normalize(hist, hist).flatten())
        g = cv2.cvtColor(k, cv2.COLOR_BGR2GRAY).astype("float32")
        if onceki is not None:
            hareket.append(float(np.abs(g - onceki).mean()))
        onceki = g
    sinir = [0]
    for i in range(1, len(hs)):
        if cv2.compareHist(hs[i - 1], hs[i], cv2.HISTCMP_BHATTACHARYYA) > 0.45 and i - sinir[-1] >= 2:
            sinir.append(i)
    sinir.append(len(kareler))
    out = []
    for a, b in zip(sinir, sinir[1:]):
        bas, son = kareler[a][0], (kareler[b][0] if b < len(kareler) else sure)
        # uzun sahnede her ~4 sn'den bir temsilci kare
        say = max(1, int((son - bas) // 4) + (1 if (son - bas) % 4 > 2 else 0))
        idx = [a + int((b - a) * (j + 0.5) / say) for j in range(say)]
        out.append({"bas": round(bas, 2), "son": round(son, 2), "kareler": [kareler[i] for i in idx],
                    "hareket": round(float(np.mean(hareket[a:b])), 2)})
    return out, sure, w, h


# ---------------------------------------------------------------- dizin
def _dizin_yol(kod):
    return H.marka_yolu(H.marka_klasoru(kod), ".medya")


def _dizin_oku(d, vektor=False):
    """Yeni tek dosyalı dizini veya önceki sürümden kalan çifti oku."""
    paket = os.path.join(d, "dizin.zip")
    if os.path.isfile(paket):
        with ZipFile(paket) as z:
            with z.open("dizin.json") as f:
                meta = json.load(f)
            if vektor:
                import numpy as np
                with z.open("vektor.npy") as f:
                    return meta, np.load(f, allow_pickle=False)
            return meta, None
    with open(os.path.join(d, "dizin.json"), encoding="utf-8") as f:
        meta = json.load(f)
    if vektor:
        import numpy as np
        return meta, np.load(os.path.join(d, "vektor.npy"), allow_pickle=False)
    return meta, None


def _yukle(kod):
    import numpy as np
    d = _dizin_yol(kod)
    try:
        meta, vek = _dizin_oku(d, vektor=True)
        oge = meta["ogeler"]
        if vek.ndim != 2 or len(oge) != len(vek):
            raise ValueError("öğe ve vektör sayısı tutarsız")
        return oge, vek.astype("float32")
    except (OSError, ValueError, KeyError, BadZipFile):
        return [], np.zeros((0, 768), dtype="float32")


def _dizin_yaz(d, meta, vek):
    import numpy as np

    fd, gecici = tempfile.mkstemp(dir=d, prefix=".dizin-", suffix=".tmp")
    os.close(fd)
    try:
        with ZipFile(gecici, "w", compression=ZIP_DEFLATED) as z:
            z.writestr("dizin.json", json.dumps(meta, ensure_ascii=False))
            with z.open("vektor.npy", "w") as f:
                np.save(f, vek, allow_pickle=False)
        os.replace(gecici, os.path.join(d, "dizin.zip"))
    finally:
        if os.path.exists(gecici):
            os.unlink(gecici)


def kaynaklar(kod):
    k = H.marka_klasoru(kod)
    out = []
    for kl in KLASORLER:
        for y in glob.glob(os.path.join(k, kl, "**", "*"), recursive=True):
            if kl == "kurgu" and not re.search(r"[\\/]klipler[\\/]", y):
                continue  # kurgu klasöründe yalnız üretilen klipler (Flow/Veo) malzemedir; geri kalanı iş artığı
            if y.lower().endswith(VIDEO + GORSEL) and not ATLA.search(y) and os.path.getsize(y) > 20000:
                out.append(os.path.abspath(y))
    # kurgularda kullanılmış dış kaynak klasörleri (ör. D:\Downloads\restoran): o klasördeki bütün videolar
    dis = set()
    for kj in glob.glob(os.path.join(k, "kurgu", "**", "kurgu.json"), recursive=True):
        try:
            for kp in json.load(open(kj, encoding="utf-8")).get("klipler", []):
                y = kp.get("kaynak") or ""
                y = y if os.path.isabs(y) else os.path.join(os.path.dirname(kj), y)
                if os.path.exists(y) and not os.path.normcase(os.path.abspath(y)).startswith(os.path.normcase(k)):
                    dis.add(os.path.dirname(os.path.abspath(y)))
        except Exception:
            pass
    for d in dis:
        for y in glob.glob(os.path.join(d, "*")):
            if y.lower().endswith(VIDEO) and os.path.getsize(y) > 20000:
                out.append(os.path.abspath(y))
    try:  # marka.json › malzeme_klasorleri (kullanıcının ek klasörleri, ör. D:\Downloads\restoran)
        mj = json.load(open(os.path.join(k, "marka.json"), encoding="utf-8"))
        for ek in mj.get("malzeme_klasorleri") or []:
            ek = ek.get("yol") if isinstance(ek, dict) else ek
            for y in glob.glob(os.path.join(ek, "**", "*"), recursive=True):
                if y.lower().endswith(VIDEO + GORSEL):
                    out.append(os.path.abspath(y))
    except Exception:
        pass
    return sorted(set(out))


def _parmak(y):
    st = os.stat(y)
    return f"{st.st_size}:{st.st_mtime_ns}"


def dizinle(kod, konusma=True, ilerleme=print):
    ok, eksik = hazir()
    if not ok:
        raise RuntimeError("medya modelleri eksik: " + ", ".join(eksik))
    d = _dizin_yol(kod)
    os.makedirs(d, exist_ok=True)
    with dosya_kilidi(os.path.join(d, "dizin.lock")):
        return _dizinle(kod, konusma, ilerleme, d)


def _dizinle(kod, konusma, ilerleme, d):
    import cv2, numpy as np
    os.makedirs(H.marka_yolu(d, "kareler"), exist_ok=True)
    eski, eski_v = _yukle(kod)
    eskiler = {}
    for i, o in enumerate(eski):
        eskiler.setdefault((o["yol"], o["parmak"]), []).append(i)
    KN = None
    if konusma:
        try:
            import konusma as KN
            KN = KN if KN.var_mi() else None
        except Exception:
            KN = None
    yeni, yeni_v, islenen, korunan = [], [], 0, 0
    liste = kaynaklar(kod)
    for n, y in enumerate(liste):
        try:
            p = _parmak(y)
        except OSError:
            continue
        if (y, p) in eskiler:
            for i in eskiler[(y, p)]:
                yeni.append(eski[i]); yeni_v.append(eski_v[i])
            korunan += 1
            continue
        islenen += 1
        ilerleme(f"[{n + 1}/{len(liste)}] {os.path.relpath(y, KOK) if y.startswith(KOK) else y}")
        kok = os.path.relpath(y, os.path.join(KOK, kod)) if y.startswith(os.path.join(KOK, kod)) else y
        klasor = kok.split(os.sep)[0] if not os.path.isabs(kok) else "ek"
        if y.lower().endswith(GORSEL):
            bgr = cv2.imdecode(np.fromfile(y, dtype=np.uint8), cv2.IMREAD_COLOR)
            if bgr is None:
                continue
            o = {"yol": y, "parmak": p, "tur": "gorsel", "klasor": klasor, "bas": 0, "son": 0,
                 "w": bgr.shape[1], "h": bgr.shape[0], **_olcu(bgr)}
            yeni.append(o); yeni_v.append(gorsel_gom([cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)])[0])
            continue
        sahneler, sure, w, h = _sahneler(y)
        dok = []
        if KN:
            try:
                dok = KN.dok(y)
            except Exception:
                dok = []
        for s in sahneler:
            rgb = [cv2.cvtColor(f, cv2.COLOR_BGR2RGB) for _, f in s["kareler"]]
            v = gorsel_gom(rgb).mean(axis=0)
            v /= np.linalg.norm(v)
            orta = s["kareler"][len(s["kareler"]) // 2][1]
            anahtar = hashlib.sha1(f"{y}|{p}|{s['bas']}".encode()).hexdigest()[:12]
            kare = os.path.join(d, "kareler", anahtar + ".jpg")
            k = cv2.resize(orta, (int(orta.shape[1] * 240 / max(orta.shape[:2])), int(orta.shape[0] * 240 / max(orta.shape[:2]))))
            cv2.imencode(".jpg", k, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tofile(kare)
            soz = " ".join(x["k"] for x in dok if x["a"] < s["son"] and x["b"] > s["bas"])
            yeni.append({"yol": y, "parmak": p, "tur": "video", "klasor": klasor, "bas": s["bas"], "son": s["son"],
                         "sure": round(sure, 2), "w": w, "h": h, "hareket": s["hareket"], "kare": kare, "konusma": soz,
                         **_olcu(orta)})
            yeni_v.append(v)
    vek = np.stack(yeni_v).astype("float16") if yeni_v else np.zeros((0, 768), dtype="float16")
    _dizin_yaz(d, {"marka": kod, "zaman": dt.datetime.now().isoformat(timespec="seconds"), "ogeler": yeni}, vek)
    return {"dosya": len(liste), "islenen": islenen, "korunan": korunan, "oge": len(yeni),
            "sahne": sum(o["tur"] == "video" for o in yeni), "gorsel": sum(o["tur"] == "gorsel" for o in yeni)}


def _turkce_mi(s):
    return bool(re.search(r"[çğıöşüÇĞİÖŞÜ]", s)) or bool(re.search(
        r"\b(ve|bir|ile|için|da|de|eti|et|yemek|dükkan|dükkân|kasap|çocuk|diş|masa|sokak|gece|gündüz|yakın|çekim)\b", s.lower()))


def ara(kod, sorgu, n=8, tur=None, dikey=False, *, onbellek_yaz=True):
    import numpy as np
    oge, vek = _yukle(kod)
    if not oge:
        return {"sorgu": sorgu, "sonuclar": [], "not": f"dizin yok: python fabrika/fabrika.py medya dizinle {kod}"}
    imza = hashlib.sha256(("siglip2-v1:" + sorgu).encode("utf-8")).hexdigest()
    ob = os.path.expanduser(f"~/.videofabrika/onbellek/medya/{imza}.json")
    try:
        with open(ob, encoding="utf-8") as f:
            sonuc = json.load(f)
        en, q = sonuc["en"], np.asarray(sonuc["vektor"], dtype="float32")
        if q.ndim != 2 or q.shape[0] not in (1, 2) or q.shape[1] != vek.shape[1]:
            raise ValueError("sorgu önbelleği boyutu geçersiz")
    except (OSError, ValueError, KeyError):
        en = cevir(sorgu) if _turkce_mi(sorgu) and yardimci_durum()["ceviri"] else sorgu
        q = metin_gom(list(dict.fromkeys([en, sorgu])))
        if onbellek_yaz:
            try:
                json_yaz(ob, {"en": en, "vektor": np.round(q, 5).tolist()})
            except OSError:
                pass
    s = (vek @ q.T).max(axis=1)
    kel = [k for k in re.findall(r"\w+", sorgu.lower()) if len(k) > 2]
    for i, o in enumerate(oge):
        metin = (o.get("konusma", "") + " " + os.path.basename(o["yol"])).lower()
        if kel and any(k in metin for k in kel):
            s[i] += 0.03  # konuşmada ya da dosya adında geçiyorsa öne al
        if o.get("netlik", 100) < 25:
            s[i] -= 0.02  # bulanık kare
        if tur and o["tur"] != tur:
            s[i] = -9
        if dikey and o.get("w", 0) > o.get("h", 1):
            s[i] = -9
    sira, gorulen = [], []
    for i in np.argsort(-s):
        i = int(i)
        if s[i] <= -9 or len(sira) >= n:
            break
        o = oge[i]
        kok = os.path.splitext(os.path.basename(o["yol"]))[0].lower()
        # aynı çekimin başka biçimi (webm/mp4) ya da aynı dosyanın örtüşen sahnesi → tek sonuç
        if any(k == kok and abs(o["bas"] - b) < 1.0 for k, b in gorulen):
            continue
        gorulen.append((kok, o["bas"]))
        sira.append(i)
    out = []
    for i in sira:
        o = dict(oge[i])
        o.pop("parmak", None)
        o["skor"] = round(float(s[i]), 3)
        out.append(o)
    return {"sorgu": sorgu, "ingilizce": en if en != sorgu else None, "sonuclar": out}


def durum(kod):
    try:
        meta, _ = _dizin_oku(_dizin_yol(kod))
        oge, z = meta["ogeler"], meta.get("zaman")
    except (OSError, ValueError, KeyError, BadZipFile):
        oge, z = [], None
    ok, eksik = hazir()
    liste = kaynaklar(kod)
    bilinen = {(o["yol"], o["parmak"]) for o in oge}
    yeni = [y for y in liste if (y, _parmak(y)) not in bilinen]
    return {"marka": kod, "modeller": ok, "eksik_model": eksik, "yardimci_modeller": yardimci_durum(), "dizin_zamani": z, "oge": len(oge),
            "sahne": sum(o["tur"] == "video" for o in oge), "gorsel": sum(o["tur"] == "gorsel" for o in oge),
            "dosya": len(liste), "dizinlenmemis": len(yeni)}


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="medya bankası")
    s = p.add_subparsers(dest="k", required=True)
    x = s.add_parser("dizinle"); x.add_argument("marka"); x.add_argument("--konusmasiz", action="store_true")
    x = s.add_parser("ara"); x.add_argument("marka"); x.add_argument("sorgu"); x.add_argument("--n", type=int, default=8)
    x.add_argument("--tur", choices=["video", "gorsel"]); x.add_argument("--dikey", action="store_true"); x.add_argument("--json", action="store_true")
    x = s.add_parser("durum"); x.add_argument("marka")
    a = p.parse_args(argv)
    if a.k == "dizinle":
        print(json.dumps(dizinle(a.marka, not a.konusmasiz, lambda m: print(m, file=sys.stderr)), ensure_ascii=False))
    elif a.k == "durum":
        print(json.dumps(durum(a.marka), ensure_ascii=False))
    else:
        r = ara(a.marka, a.sorgu, a.n, a.tur, a.dikey)
        if a.json:
            print(json.dumps(r, ensure_ascii=False)); return
        if r.get("ingilizce"):
            print(f"(arama: {r['ingilizce']})")
        for o in r["sonuclar"]:
            yer = f" {o['bas']:.1f}–{o['son']:.1f} sn" if o["tur"] == "video" else ""
            print(f"{o['skor']:.3f}  {o['yol']}{yer}  · net {o.get('netlik')} · yüz {o.get('yuz')}" +
                  (f" · «{o['konusma'][:40]}»" if o.get("konusma") else ""))
        if r.get("not"):
            print(r["not"])


if __name__ == "__main__":
    main()
