# -*- coding: utf-8 -*-
"""API anahtarları: Windows Kimlik Bilgisi Yöneticisi'nde (kullanıcıya özel, şifreli; depoda/klasörde DEĞİL).

    python fabrika/anahtar.py durum                 → JSON: hangi anahtar kayıtlı (yalnız son 4 karakter)
    python fabrika/anahtar.py kaydet elevenlabs     ← değer STANDART GİRİŞTEN (komut satırında görünmesin)
    python fabrika/anahtar.py sil elevenlabs
    python fabrika/anahtar.py sina elevenlabs       → anahtar çalışıyor mu (ElevenLabs'e sorar; kalan karakter)
    Adlar: elevenlabs, elevenlabs_ses, pexels, pixabay (stok video: vf.py stok)

Kodda: `from anahtar import oku; oku("elevenlabs")` (önce ortam değişkeni, sonra kayıt).
Panel (Ayarlar › Bağlantılar) bu dosyayı kullanır; ajanlar anahtarı hiçbir zaman sohbete ya da dosyaya yazmaz.
"""
import json
import os
import sys

HEDEF = "VideoFabrika/"
TANIM = {  # ad → (ortam değişkeni, gizli mi)
    "elevenlabs": ("ELEVENLABS_API_KEY", True),
    "elevenlabs_ses": ("ELEVENLABS_VOICE_ID", False),
    "pexels": ("PEXELS_API_KEY", True),      # web'den stok video/foto (vf.py stok)
    "pixabay": ("PIXABAY_API_KEY", True),
}

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    class _FILETIME(ctypes.Structure):
        _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]

    class _CRED(ctypes.Structure):
        _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                    ("Comment", wintypes.LPWSTR), ("LastWritten", _FILETIME), ("CredentialBlobSize", wintypes.DWORD),
                    ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)), ("Persist", wintypes.DWORD),
                    ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p), ("TargetAlias", wintypes.LPWSTR),
                    ("UserName", wintypes.LPWSTR)]

    _adv = ctypes.WinDLL("advapi32", use_last_error=True)
    _adv.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(_CRED))]
    _adv.CredWriteW.argtypes = [ctypes.POINTER(_CRED), wintypes.DWORD]
    _adv.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    _adv.CredFree.argtypes = [ctypes.c_void_p]
    _GENERIC, _YEREL = 1, 2  # CRED_TYPE_GENERIC, CRED_PERSIST_LOCAL_MACHINE (bu kullanıcı, bu bilgisayar)

    def _oku(ad):
        p = ctypes.POINTER(_CRED)()
        if not _adv.CredReadW(HEDEF + ad, _GENERIC, 0, ctypes.byref(p)):
            return None
        try:
            c = p.contents
            return bytes(c.CredentialBlob[:c.CredentialBlobSize]).decode("utf-8")
        finally:
            _adv.CredFree(p)

    def _yaz(ad, deger):
        veri = deger.encode("utf-8")
        tampon = (ctypes.c_ubyte * len(veri)).from_buffer_copy(veri)
        c = _CRED(Type=_GENERIC, TargetName=HEDEF + ad, CredentialBlobSize=len(veri),
                  CredentialBlob=ctypes.cast(tampon, ctypes.POINTER(ctypes.c_ubyte)), Persist=_YEREL, UserName="video-fabrika")
        if not _adv.CredWriteW(ctypes.byref(c), 0):
            raise OSError(ctypes.get_last_error(), "Kimlik Bilgisi Yöneticisi'ne yazılamadı")

    def _sil(ad):
        _adv.CredDeleteW(HEDEF + ad, _GENERIC, 0)
else:  # Windows dışı: yalnız kullanıcının okuyabildiği dosya
    _DOSYA = os.path.join(os.path.expanduser("~"), ".videofabrika", "anahtarlar.json")

    def _hepsi():
        try:
            with open(_DOSYA, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _oku(ad):
        return _hepsi().get(ad)

    def _yaz(ad, deger):
        d = _hepsi()
        d[ad] = deger
        os.makedirs(os.path.dirname(_DOSYA), exist_ok=True)
        with open(_DOSYA, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.chmod(_DOSYA, 0o600)

    def _sil(ad):
        d = _hepsi()
        d.pop(ad, None)
        if os.path.exists(_DOSYA):
            with open(_DOSYA, "w", encoding="utf-8") as f:
                json.dump(d, f)


def oku(ad):
    """Önce ortam değişkeni, sonra kayıtlı anahtar; yoksa None."""
    env = TANIM.get(ad, (None,))[0]
    return (os.environ.get(env) if env else None) or _oku(ad)


def durum():
    out = {}
    for ad, (env, gizli) in TANIM.items():
        kayit = _oku(ad)
        v = kayit or os.environ.get(env)
        out[ad] = {"var": bool(v), "kaynak": "kayıt" if kayit else ("ortam" if v else None),
                   "goster": (("…" + v[-4:]) if gizli else v) if v else None}
    return out


def _stok_sina(ad):
    import urllib.error
    import urllib.parse
    import urllib.request
    k = oku(ad)
    if not k:
        return {"ok": False, "mesaj": "anahtar kayıtlı değil"}
    if ad == "pexels":
        istek = urllib.request.Request("https://api.pexels.com/videos/search?query=kebab&per_page=1",
                                       headers={"Authorization": k, "User-Agent": "video-fabrika"})
    else:
        istek = urllib.request.Request("https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": k, "q": "kebab", "per_page": 3}),
                                       headers={"User-Agent": "video-fabrika"})
    try:
        with urllib.request.urlopen(istek, timeout=15) as r:
            d = json.load(r)
        n = d.get("total_results", d.get("totalHits", 0))
        return {"ok": True, "mesaj": f"bağlı · deneme aramasında {n} video"}
    except urllib.error.HTTPError as e:
        return {"ok": False, "mesaj": "anahtar geçersiz" if e.code in (400, 401, 403) else f"{ad} {e.code}"}
    except OSError as e:
        return {"ok": False, "mesaj": f"bağlantı yok ({type(e).__name__})"}


def marka_sesleri():
    """Markaların ses_profili'ndeki ElevenLabs sesleri hesabın kitaplığında var mı → {ses adı: "var"|"yok: …"}"""
    import glob
    kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(kok, "video-fabrika"))
    from motor import seslendirme as S
    out = {}
    for m in glob.glob(os.path.join(kok, "*", "marka.json")):
        try:
            sp = json.load(open(m, encoding="utf-8")).get("ses_profili") or {}
        except (OSError, ValueError):
            continue
        for k in [sp.get("anlatici") or {}] + list(sp.get("karakterler") or []):
            ad = k.get("ses_adi")
            if ad and ad not in out:
                try:
                    S.ses_bul(ad)
                    out[ad] = "var"
                except RuntimeError as e:
                    out[ad] = f"yok: {e}"
    return out


def sina(ad):
    if ad in ("pexels", "pixabay"):
        return _stok_sina(ad)
    if ad != "elevenlabs":
        return {"ok": False, "mesaj": "bu anahtar için sınama yok"}
    k = oku("elevenlabs")
    if not k:
        return {"ok": False, "mesaj": "anahtar kayıtlı değil"}
    import urllib.error
    import urllib.request
    istek = urllib.request.Request("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": k})
    try:
        with urllib.request.urlopen(istek, timeout=15) as r:
            d = json.load(r)
        sonuc = {"ok": True, "mesaj": f"bağlı · {d.get('tier', '?')} · {d.get('character_count', 0):,} / "
                                      f"{d.get('character_limit', 0):,} karakter kullanıldı".replace(",", ".")}
        try:
            ms = marka_sesleri()
            eksik = [a for a, v in ms.items() if v != "var"]
            sonuc["sesler"] = ms
            sonuc["mesaj"] += (f" · markaların {len(ms)} sesinden {len(ms) - len(eksik)} tanesi kitaplıkta"
                               + (f" (eksik: {', '.join(eksik)})" if eksik else ""))
        except Exception:
            pass
        return sonuc
    except urllib.error.HTTPError as e:
        try:
            ayr = json.loads(e.read().decode("utf-8", "replace")).get("detail", {})
        except ValueError:
            ayr = {}
        durum_ = ayr.get("status") if isinstance(ayr, dict) else None
        if e.code == 401 and durum_ == "missing_permissions":
            return {"ok": True, "mesaj": "anahtar geçerli (abonelik bilgisini okuma izni yok; seslendirme için Text to Speech izni yeter)"}
        if e.code == 401:
            return {"ok": False, "mesaj": "anahtar geçersiz (401)"}
        return {"ok": False, "mesaj": f"ElevenLabs {e.code}"}
    except OSError as e:
        return {"ok": False, "mesaj": f"bağlantı yok ({type(e).__name__})"}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("durum", "kaydet", "sil", "sina"):
        sys.exit(__doc__)
    islem, ad = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
    if islem != "durum" and ad not in TANIM:
        sys.exit(f"bilinmeyen anahtar: {ad} (olanlar: {', '.join(TANIM)})")
    if islem == "kaydet":
        deger = sys.stdin.read().strip()
        if not deger:
            sys.exit("boş değer")
        _yaz(ad, deger)
        print(json.dumps(durum()[ad], ensure_ascii=False))
    elif islem == "sil":
        _sil(ad)
        print(json.dumps(durum()[ad], ensure_ascii=False))
    elif islem == "sina":
        print(json.dumps(sina(ad), ensure_ascii=False))
    else:
        print(json.dumps(durum(), ensure_ascii=False))


if __name__ == "__main__":
    main()
