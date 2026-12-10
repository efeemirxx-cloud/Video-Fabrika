"""Konuşma tanıma (yerel Whisper) — kelime düzeyinde zaman damgası.

Model: faster-whisper large-v3-turbo (~/.videofabrika/modeller/whisper-large-v3-turbo). GPU (CUDA) varsa float16,
yoksa CPU int8. Kaynak dosyaya dokunmaz: döküm önbelleği ~/.videofabrika/onbellek/konusma/.

Kullanım:
  python fabrika/konusma.py dok <ses|video> [--json]        # kelime zamanlarıyla döküm
  python fabrika/konusma.py altyazi <ses|video> [--kelime 3] # konuşmadan altyazı parçaları (CapCut tarzı)
  python fabrika/konusma.py durum                            # model, aygıt
Python:
  kelimeler = dok_dizi(x, sr)       # numpy mono → [{"k": "merhaba", "a": 0.12, "b": 0.48, "p": 0.97}, …]
  hizala_metin(satirlar, kelimeler) # her altyazı satırını dökümdeki kelimelere oturtur
"""
import glob, hashlib, json, os, re, subprocess, sys, unicodedata
from difflib import SequenceMatcher

MODEL_YOL = os.path.expanduser("~/.videofabrika/modeller/whisper-large-v3-turbo")
ONBELLEK = os.path.expanduser("~/.videofabrika/onbellek/konusma")
_MODEL = None
_AYGIT = None


def _cuda_dll():
    # pip'in nvidia-cublas/cudnn paketleri DLL'lerini site-packages/nvidia/*/bin altına koyar
    if os.name != "nt":
        return
    import site
    kok = [site.getusersitepackages()] + list(site.getsitepackages())
    for k in kok:
        for b in glob.glob(os.path.join(k, "nvidia", "*", "bin")):
            try:
                os.add_dll_directory(b)
                os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")
            except OSError:
                pass


def var_mi():
    """Model ve kütüphane hazır mı (indirme gerekmez mi)."""
    if os.environ.get("VF_WHISPER") == "0":
        return False
    try:
        import faster_whisper  # noqa: F401
    except Exception:
        return False
    return os.path.exists(os.path.join(MODEL_YOL, "model.bin"))


def model():
    global _MODEL, _AYGIT
    if not var_mi():
        raise RuntimeError("yerel Whisper kapalı veya model/kütüphane eksik")
    if _MODEL is not None:
        return _MODEL
    _cuda_dll()
    from faster_whisper import WhisperModel
    hata = None
    for aygit, tur in (("cuda", "float16"), ("cpu", "int8")):
        if aygit == "cuda" and os.environ.get("VF_WHISPER_CPU") == "1":
            continue
        try:
            m = WhisperModel(MODEL_YOL, device=aygit, compute_type=tur, cpu_threads=min(8, os.cpu_count() or 4), local_files_only=True)
            # cuDNN/cuBLAS eksikse hata ilk çözümde çıkar: kısa sessizlikle dene
            import numpy as np
            list(m.transcribe(np.zeros(16000, dtype="float32"), language="tr", beam_size=1)[0])
            _MODEL, _AYGIT = m, f"{aygit}/{tur}"
            return m
        except Exception as e:  # GPU olmazsa CPU'ya düş
            hata = e
    raise RuntimeError(f"Whisper açılamadı: {hata}")


def durum():
    d = {"model": MODEL_YOL, "hazir": var_mi()}
    if d["hazir"]:
        try:
            model()
            d["aygit"] = _AYGIT
        except Exception as e:
            d["hata"] = str(e)
    return d


def _ses_oku(yol, sr=16000):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", yol, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype="float32").copy()


def _16k(x, sr):
    import numpy as np
    x = np.asarray(x, dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1 if x.shape[1] <= 8 else 0)
    if sr == 16000:
        return x
    if sr % 16000 == 0:  # 48k → 16k: kutu süzgeci + seyreltme
        n = sr // 16000
        x = x[: len(x) // n * n].reshape(-1, n).mean(axis=1)
        return x.astype("float32")
    t = np.arange(0, len(x) / sr, 1 / 16000)
    return np.interp(t, np.arange(len(x)) / sr, x).astype("float32")


UYDURMA = re.compile(r"altyaz[ıi]\s*m\.?\s*k|abone ol|izlediğiniz için teşekkür|altyazı (?:by|:)|www\.|\.com", re.I)


def dok_dizi(x, sr=16000, dil="tr", ipucu=None):
    """numpy ses → kelimeler. ipucu: beklenen metin (marka adları vb.) tanımayı yönlendirir."""
    m = model()
    y = _16k(x, sr)
    parcalar, _ = m.transcribe(y, language=dil, word_timestamps=True, vad_filter=True, beam_size=5,
                               condition_on_previous_text=False, initial_prompt=(ipucu or None))
    out = []
    for p in parcalar:
        # Whisper'ın sessizlik/müzikte uydurduğu kalıplar ("Altyazı M.K.", "abone olmayı unutmayın")
        guvensiz = p.no_speech_prob > 0.6 and p.avg_logprob < -0.7
        kalip = p.no_speech_prob > 0.35 and p.avg_logprob < -0.4 and UYDURMA.search(p.text or "")
        if guvensiz or kalip:
            continue
        for w in p.words or []:
            k = w.word.strip()
            if k:
                out.append({"k": k, "a": round(float(w.start), 3), "b": round(float(w.end), 3),
                            "p": round(float(w.probability), 3)})
    return out


def medya_yolu(yol):
    from pathlib import Path

    yol = Path(yol).resolve(strict=True)
    kokler = (Path(__file__).resolve().parent.parent, Path.home() / "Downloads", Path.home() / "Music")
    if not yol.is_file() or not any(yol.is_relative_to(k.resolve()) for k in kokler):
        raise ValueError("MCP konuşma girdisi izin verilen yerel medya klasöründe olmalı")
    if yol.suffix.lower() not in {".mp4", ".mov", ".webm", ".mkv", ".m4v", ".avi", ".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac"}:
        raise ValueError("desteklenmeyen konuşma dosyası biçimi")
    return os.fspath(yol)


def dok(yol, dil="tr", ipucu=None, *, onbellek_yaz=True):
    """Dosya dökümü (önbellekli)."""
    if not var_mi():
        raise RuntimeError("yerel Whisper kapalı veya model/kütüphane eksik")
    st = os.stat(yol)
    anahtar = hashlib.sha1(f"{os.path.abspath(yol)}|{st.st_size}|{st.st_mtime_ns}|v2|{dil}|{ipucu or ''}".encode()).hexdigest()[:16]
    ob = os.path.join(ONBELLEK, anahtar + ".json")
    try:
        with open(ob, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        pass
    k = dok_dizi(_ses_oku(yol), 16000, dil, ipucu)
    if onbellek_yaz:
        from guvenlik import json_yaz
        json_yaz(ob, k)
    return k


# ---------------------------------------------------------------- metin hizalama
_TR = str.maketrans({"I": "ı", "İ": "i"})


def norm(s):
    s = re.sub(r"\*([^*]+)\*", r"\1", s or "")
    s = s.translate(_TR).lower()
    s = unicodedata.normalize("NFC", s)
    return re.findall(r"[0-9a-zçğıöşüâîû]+", s)


def _benzer(a, b):
    if a == b:
        return 1.0
    if len(a) >= 4 and len(b) >= 4 and (a.startswith(b[:4]) or b.startswith(a[:4])):  # ek farkı: "kasaptan"/"kasaba"
        return max(0.75, SequenceMatcher(None, a, b).ratio())
    return SequenceMatcher(None, a, b).ratio()


def _esle(sa, sb):
    """Needleman–Wunsch: sa (altyazı belirteçleri) ↔ sb (döküm belirteçleri). Döner: {i: j}."""
    n, m = len(sa), len(sb)
    BOS = -0.45
    import numpy as np
    D = np.zeros((n + 1, m + 1), dtype="float32")
    Y = np.zeros((n + 1, m + 1), dtype="int8")  # 0 çapraz, 1 yukarı (altyazı fazlası), 2 sol (döküm fazlası)
    D[1:, 0] = BOS * np.arange(1, n + 1)
    D[0, 1:] = BOS * 0.6 * np.arange(1, m + 1)
    Y[1:, 0], Y[0, 1:] = 1, 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = _benzer(sa[i - 1], sb[j - 1])
            c = D[i - 1, j - 1] + (s * 2 - 1 if s >= 0.55 else -1.0)
            u = D[i - 1, j] + BOS
            l = D[i, j - 1] + BOS * 0.6  # dökümdeki fazladan kelime (karakterin başka sözü, müzik) ucuz
            D[i, j], Y[i, j] = max((c, 0), (u, 1), (l, 2))
    i, j, es = n, m, {}
    while i > 0 or j > 0:
        y = Y[i, j]
        if y == 0:
            if _benzer(sa[i - 1], sb[j - 1]) >= 0.55:
                es[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif y == 1:
            i -= 1
        else:
            j -= 1
    return es


def hizala_metin(satirlar, kelimeler, son_tut=0.12):
    """satirlar: ["Usta!", …] · kelimeler: dok() çıktısı.
    Döner: (parcalar [[a,b,metin]], kapsama 0–1, ayrinti[{satir, eslesen, toplam, benzerlik}])."""
    sa, sahip = [], []
    for i, s in enumerate(satirlar):
        for t in norm(s):
            sa.append(t); sahip.append(i)
    sb, kel = [], []
    for j, w in enumerate(kelimeler):
        for t in norm(w["k"]):
            sb.append(t); kel.append(j)
    es = _esle(sa, sb) if sa and sb else {}
    zam = [[None, None] for _ in satirlar]
    say = [[0, 0] for _ in satirlar]
    for i, s in enumerate(sahip):
        say[s][1] += 1
        if i in es:
            w = kelimeler[kel[es[i]]]
            say[s][0] += 1
            z = zam[s]
            z[0] = w["a"] if z[0] is None else min(z[0], w["a"])
            z[1] = w["b"] if z[1] is None else max(z[1], w["b"])
    # eşleşmeyen satırları komşular arasına yerleştir
    n = len(satirlar)
    for i in range(n):
        if zam[i][0] is None:
            once = next((zam[k][1] for k in range(i - 1, -1, -1) if zam[k][1] is not None), 0.0)
            sonra = next((zam[k][0] for k in range(i + 1, n) if zam[k][0] is not None), None)
            bos = [k for k in range(i, n) if zam[k][0] is None]
            ard = len(bos) if sonra is None else next((c for c, k in enumerate(range(i, n)) if zam[k][0] is not None), len(bos))
            son = sonra if sonra is not None else once + 1.2 * ard
            adim = (son - once) / max(1, ard)
            zam[i] = [round(once, 3), round(once + adim, 3)]
    parcalar = []
    for i, s in enumerate(satirlar):
        a, b = zam[i]
        b = b + son_tut
        if i + 1 < n and zam[i + 1][0] is not None:
            b = min(b, zam[i + 1][0])
        parcalar.append([round(a, 2), round(max(b, a + 0.3), 2), s])
    kapsama = sum(x[0] for x in say) / max(1, sum(x[1] for x in say))
    ayrinti = [{"satir": s, "eslesen": say[i][0], "toplam": say[i][1]} for i, s in enumerate(satirlar)]
    return parcalar, round(kapsama, 3), ayrinti


def karsilastir(satirlar, kelimeler, esik=0.5):
    """Kalite: altyazı satırı söylenenle uyuşuyor mu. Döner: uyuşmayan satırlar [(satir, oran)]."""
    _, _, ay = hizala_metin(satirlar, kelimeler)
    return [(x["satir"], round(x["eslesen"] / x["toplam"], 2)) for x in ay if x["toplam"] and x["eslesen"] / x["toplam"] < esik]


def altyazi_parcala(kelimeler, en_cok=3, karakter=22, ara=0.35):
    """Konuşmadan altyazı: 2–4 kelimelik parçalar; noktalama, duraklama ve uzunlukta böl."""
    out, cur = [], []

    def bitir():
        if cur:
            out.append([round(cur[0]["a"], 2), round(cur[-1]["b"] + 0.08, 2), " ".join(w["k"] for w in cur)])
            cur.clear()

    for w in kelimeler:
        if cur and (w["a"] - cur[-1]["b"] > ara or len(cur) >= en_cok
                    or len(" ".join(x["k"] for x in cur)) + 1 + len(w["k"]) > karakter):
            bitir()
        cur.append(w)
        if re.search(r"[.!?,;:…]$", w["k"]):
            bitir()
    bitir()
    for i in range(len(out) - 1):
        out[i][1] = min(out[i][1], out[i + 1][0])
    return out


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="yerel konuşma tanıma")
    s = p.add_subparsers(dest="k", required=True)
    x = s.add_parser("dok"); x.add_argument("dosya"); x.add_argument("--json", action="store_true"); x.add_argument("--ipucu")
    x = s.add_parser("altyazi"); x.add_argument("dosya"); x.add_argument("--kelime", type=int, default=3); x.add_argument("--ipucu")
    s.add_parser("durum")
    a = p.parse_args(argv)
    if a.k == "durum":
        print(json.dumps(durum(), ensure_ascii=False, indent=1)); return
    k = dok(a.dosya, ipucu=a.ipucu)
    if a.k == "altyazi":
        print(json.dumps(altyazi_parcala(k, a.kelime), ensure_ascii=False, indent=1)); return
    if a.json:
        print(json.dumps(k, ensure_ascii=False)); return
    for w in k:
        print(f"{w['a']:7.2f}–{w['b']:6.2f}  {w['k']}" + ("" if w["p"] > 0.6 else f"   (emin değil {w['p']:.2f})"))


if __name__ == "__main__":
    main()
