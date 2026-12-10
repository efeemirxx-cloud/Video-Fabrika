# -*- coding: utf-8 -*-
"""Panelin "Web sitesi" bölümü için veri: markanın site projesi (marka.json › site_proje), git geçmişi, yayın paketleri,
açık işler (hafıza › analizler, tür "site") ve yerel önizleme sunucusu.

    python fabrika/fabrika.py site <marka>            → JSON
    python fabrika/fabrika.py site-sun <marka>        → yerel sunucuyu başlat (açıksa adresini ver) → JSON {url}
    python fabrika/fabrika.py site-durdur <marka>
"""
import glob
import json
import os
import re
import socket
import subprocess
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GIZLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _marka(kod):
    with open(os.path.join(KOK, kod, "marka.json"), encoding="utf-8") as f:
        return json.load(f)


def site_klasorleri():
    """Bütün markaların site klasörleri (ajan köprüsü bunları --add-dir ile açar)."""
    for y in glob.glob(os.path.join(KOK, "*", "marka.json")):
        try:
            with open(y, encoding="utf-8") as f:
                k = (json.load(f).get("site_proje") or {}).get("klasor")
            if k and os.path.isdir(k):
                yield k
        except (OSError, ValueError):
            pass


def _git(klasor, *args):
    try:
        r = subprocess.run(["git", "-C", klasor, *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=15, creationflags=GIZLE)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _port_acik(port):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", int(port))) == 0


def _sayfa_sayisi(klasor, tur):
    if tur == "nextjs":
        return len(glob.glob(os.path.join(klasor, "app", "**", "page.tsx"), recursive=True))
    if tur == "statik-derleme" and os.path.isdir(os.path.join(klasor, "dist")):
        return len(glob.glob(os.path.join(klasor, "dist", "**", "*.html"), recursive=True))
    return len(glob.glob(os.path.join(klasor, "*.html")))


def _acik_isler(kod):
    """En yeni site analizinin "Açık işler" maddeleri."""
    ad = sorted(glob.glob(os.path.join(KOK, kod, "hafiza", "analizler", "*_site_*.md")))
    if not ad:
        return [], []
    analizler = [{"yol": y, "ad": os.path.basename(y)[:-3]} for y in reversed(ad)]
    with open(ad[-1], encoding="utf-8") as f:
        metin = f.read()
    m = re.search(r"^## Açık işler.*?$(.*?)(?=^## |\Z)", metin, re.M | re.S)
    isler = []
    if m:
        for satir in m.group(1).splitlines():
            if satir.startswith("- "):
                isler.append(satir[2:].strip())
            elif satir.startswith("  ") and isler:
                isler[-1] += " " + satir.strip()
    return isler, analizler


def _sunucu_dosyasi(kod):
    return os.path.join(KOK, kod, "_panel", "site_sunucu.json")


def site(kod):
    m = _marka(kod)
    sp = m.get("site_proje") or {}
    k = sp.get("klasor")
    sonuc = {"marka": kod, "canli": sp.get("canli") or m.get("web"), "proje": sp, "var": bool(k and os.path.isdir(k))}
    if not sonuc["var"]:
        return sonuc
    log = _git(k, "log", "-12", "--date=iso-strict", "--pretty=format:%h\x1f%ad\x1f%s")
    sonuc["commitler"] = [dict(zip(("kisa", "tarih", "mesaj"), s.split("\x1f"))) for s in log.splitlines() if s]
    durum = _git(k, "status", "--porcelain")
    sonuc["degisen"] = [s[3:] for s in durum.splitlines() if s.strip()][:40]
    sonuc["degisen_sayi"] = len([s for s in durum.splitlines() if s.strip()])
    sonuc["paketler"] = sorted(({"ad": os.path.basename(z), "yol": z, "boyut": os.path.getsize(z), "zaman": os.path.getmtime(z)}
                                for z in glob.glob(os.path.join(k, "*.zip"))), key=lambda x: -x["zaman"])[:6]
    sonuc["sayfa"] = _sayfa_sayisi(k, sp.get("tur"))
    sonuc["belgeler"] = [os.path.join(k, d) for d in (sp.get("kurallar") or []) if os.path.exists(os.path.join(k, d))]
    sonuc["isler"], sonuc["analizler"] = _acik_isler(kod)
    port = sp.get("port")
    sonuc["yerel"] = f"http://localhost:{port}/" if port and _port_acik(port) else None
    return sonuc


def sun(kod, bekle=40):
    """Yerel önizleme sunucusunu başlat (zaten açıksa dokunma)."""
    sp = _marka(kod).get("site_proje") or {}
    k, port, tur = sp.get("klasor"), sp.get("port"), sp.get("tur")
    if not (k and os.path.isdir(k) and port):
        raise SystemExit("site_proje.klasor / port tanımlı değil")
    url = f"http://localhost:{port}/"
    if _port_acik(port):
        return {"url": url, "zaten": True}
    if tur == "statik":
        komut = [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"]
    else:
        komut = ["cmd", "/c", "npm.cmd", "run", "dev"]
    os.makedirs(os.path.dirname(_sunucu_dosyasi(kod)), exist_ok=True)
    gunluk = open(os.path.join(os.path.dirname(_sunucu_dosyasi(kod)), "site_sunucu.log"), "w", encoding="utf-8")
    bayrak = GIZLE | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    p = subprocess.Popen(komut, cwd=k, stdout=gunluk, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         creationflags=bayrak)
    with open(_sunucu_dosyasi(kod), "w", encoding="utf-8") as f:
        json.dump({"pid": p.pid, "port": port, "komut": komut, "zaman": time.time()}, f)
    son = time.time() + bekle
    while time.time() < son:
        if _port_acik(port):
            return {"url": url, "pid": p.pid}
        if p.poll() is not None:
            raise SystemExit(f"sunucu kapandı (kod {p.returncode}); günlük: {gunluk.name}")
        time.sleep(0.5)
    return {"url": url, "pid": p.pid, "bekliyor": True}


def durdur(kod):
    y = _sunucu_dosyasi(kod)
    if not os.path.exists(y):
        return {"durdu": False, "neden": "panelin başlattığı sunucu yok"}
    with open(y, encoding="utf-8") as f:
        pid = json.load(f)["pid"]
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, creationflags=GIZLE)
    os.remove(y)
    return {"durdu": True, "pid": pid}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    islem, kod = sys.argv[1], sys.argv[2]
    print(json.dumps({"site": site, "sun": sun, "durdur": durdur}[islem](kod), ensure_ascii=False, indent=1))
