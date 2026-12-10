"""Yerel süreçler için yol denetimi, güvenli kayıt ve günlük filtreleri."""
import contextlib
import json
import os
from pathlib import Path
import re
import tempfile


def cli_utf8():
    import sys
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")


def kapsamli_yol(kok, yol, *, var_olmali=False):
    kok = Path(kok).resolve(strict=True)
    hedef = (kok / yol).resolve(strict=var_olmali)
    if not hedef.is_relative_to(kok):
        raise ValueError("izin verilen klasörün dışına çıkılamaz")
    return hedef


def json_yaz(yol, veri):
    """Okuyuculara yalnız tamamlanmış bir JSON dosyası göster."""
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=yol.parent, prefix=f".{yol.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=1)
        os.replace(gecici, yol)
    finally:
        Path(gecici).unlink(missing_ok=True)


@contextlib.contextmanager
def dosya_kilidi(yol):
    """Aynı kaydı kullanan yerel Python süreçlerini sıraya koy."""
    with open(yol, "a+b") as f:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
            yield


_GIZLI_AD = re.compile(r"(?i)(?:api[_-]?(?:key|anahtar)|access[_-]?token|auth[_-]?token|refresh[_-]?token|authorization|password|parola|secret|token)$")
_GIZLI_METIN = re.compile(
    r"""(?i)(\b(?:[\w-]*api[_-]?(?:key|anahtar)|[\w-]*[_-]token|authorization|password|parola|secret|token)\b["']?\s*[:=]\s*["']?(?:bearer\s+)?)(?!\[gizli\])([^"'\s,;}\]]+)"""
)
_BEARER = re.compile(r"(?i)(\bbearer\s+)[A-Za-z0-9._~+/=-]+")


def gizli_alan(ad):
    return bool(_GIZLI_AD.search(ad))


def maskele(metin):
    if not isinstance(metin, str):
        return metin
    for ad, deger in os.environ.items():
        if len(deger) >= 8 and gizli_alan(ad):
            metin = metin.replace(deger, "[gizli]")
    return _BEARER.sub(r"\1[gizli]", _GIZLI_METIN.sub(r"\1[gizli]", metin))


def olay_ayikla(olay, *, ayrinti=False):
    """Araç girdileri yalnız canlı onay kartında gösterilir."""
    def temizle(deger):
        if isinstance(deger, dict):
            return {a: "[gizli]" if gizli_alan(a) else temizle(v) for a, v in deger.items()}
        if isinstance(deger, list):
            return [temizle(v) for v in deger]
        return maskele(deger)

    return temizle({
        a: v for a, v in olay.items()
        if ayrinti or a not in ("girdi", "sonuc", "ozet")
    })
