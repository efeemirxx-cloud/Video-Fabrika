# -*- coding: utf-8 -*-
"""Fabrika tarayıcısı: Claude hesabından bağımsız, kalıcı Chrome profili (Google Flow, Instagram, Search Console).

İki iş:
  python fabrika/tarayici_mcp.py          → MCP sunucusu (Google'ın resmî chrome-devtools-mcp'si; .mcp.json "tarayici").
                                           Chrome'u ilk araç çağrısında bu profille açar; panel, zamanlanmış görevler,
                                           Codex ve Gemini aynı tarayıcıyı kullanır.
  python fabrika/tarayici_mcp.py ac [url] → aynı profili düz Chrome olarak aç: kullanıcı Google / Instagram'a BİR KEZ
                                           kendisi giriş yapar (otomasyon işareti olmadan; şifreyi ajan girmez).
Profil: ~/.videofabrika/tarayici (proje klasöründe değil: içinde oturum çerezleri var, paylaşılmamalı).
"""
import json
import os
import shutil
import subprocess
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFIL = os.path.join(os.path.expanduser("~"), ".videofabrika", "tarayici")
MCP_JS = os.path.join(KOK, "araclar", "cli", "node_modules", "chrome-devtools-mcp", "out", "Default", "gen", "src", "bin",
                      "chrome-devtools-mcp.js")


def chrome_yolu():
    for y in (os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"), r"Google\Chrome\Application\chrome.exe"),
              os.path.join(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"), r"Google\Chrome\Application\chrome.exe"),
              os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe")):
        if os.path.exists(y):
            return y
    return shutil.which("chrome")


def sunucu():
    os.makedirs(PROFIL, exist_ok=True)
    node = shutil.which("node")
    if not (node and os.path.exists(MCP_JS)):
        sys.stderr.write("chrome-devtools-mcp yok: araclar/cli klasöründe `npm i chrome-devtools-mcp` çalıştır.\n")
        sys.exit(1)
    args = [node, MCP_JS, "--userDataDir", PROFIL, "--viewport", "1440x900",
            # Google girişleri "bu tarayıcı güvenli olmayabilir" demesin: otomasyon işaretini kaldır
            "--ignoreDefaultChromeArg=--enable-automation", "--chromeArg=--disable-blink-features=AutomationControlled",
            "--screenshotFormat", "webp", "--screenshotMaxWidth", "1600", "--no-page-id-routing"]
    c = chrome_yolu()
    if c:
        args += ["--executablePath", c]
    # stdin/stdout doğrudan devredilir (MCP stdio)
    sys.exit(subprocess.call(args))


def ac(url="https://flow.google.com"):
    c = chrome_yolu()
    if not c:
        raise SystemExit("Chrome bulunamadı")
    os.makedirs(PROFIL, exist_ok=True)
    subprocess.Popen([c, f"--user-data-dir={PROFIL}", "--no-first-run", "--no-default-browser-check", url])
    return {"profil": PROFIL, "url": url}


ONBELLEK = os.path.join(os.path.dirname(PROFIL), "tarayici_durum.json")  # yalnız site ADLARI


def _google_profil():
    """Chrome profiline Google hesabıyla girilmiş mi (Preferences › account_info; e-posta okunmaz, yalnız var/yok)."""
    try:
        with open(os.path.join(PROFIL, "Default", "Preferences"), encoding="utf-8") as f:
            ai = json.load(f).get("account_info") or []
        return any(isinstance(x, dict) and (x.get("gaia") or x.get("account_id")) for x in ai)
    except Exception:  # noqa: BLE001
        return False


def durum():
    """Profil var mı, hangi sitelerde oturum var (çerez değeri okunmaz, yalnız çerez/site adı).
    Fabrika Chrome'u açıkken çerez dosyası kilitlidir: o zaman son başarılı okuma + profilin Google girişi kullanılır."""
    cerez = os.path.join(PROFIL, "Default", "Network", "Cookies")
    siteler, kilitli = [], False
    if os.path.exists(cerez):
        gecici = os.path.join(os.path.dirname(PROFIL), "_cerez_kopya")
        try:
            import sqlite3
            shutil.copy2(cerez, gecici)
            db = sqlite3.connect(gecici)
            # yalnız çerez ADLARI: oturum açıkken konan çerezler (değerler okunmaz)
            cift = {(r[0], r[1]) for r in db.execute("select host_key, name from cookies")}
            db.close()
            for ad, host, isimler in (("Google", "google.com", {"SAPISID", "__Secure-3PSID", "SID"}),
                                      ("Instagram", "instagram.com", {"sessionid"})):
                if any(host in h and n in isimler for h, n in cift):
                    siteler.append(ad)
            try:
                with open(ONBELLEK, "w", encoding="utf-8") as f:
                    json.dump({"siteler": siteler}, f)
            except OSError:
                pass
        except Exception:  # noqa: BLE001 — Chrome açıkken dosya kilitli
            kilitli = True
            try:
                with open(ONBELLEK, encoding="utf-8") as f:
                    siteler = list(json.load(f).get("siteler") or [])
            except Exception:  # noqa: BLE001
                siteler = []
        finally:
            try:
                os.remove(gecici)
            except OSError:
                pass
    if "Google" not in siteler and _google_profil():
        siteler.insert(0, "Google")
    return {"profil": PROFIL, "var": os.path.isdir(os.path.join(PROFIL, "Default")), "chrome": bool(chrome_yolu()),
            "mcp": os.path.exists(MCP_JS), "siteler": siteler, "kilitli": kilitli}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ac":
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(ac(*(sys.argv[2:3] or [])), ensure_ascii=False))
    elif len(sys.argv) > 1 and sys.argv[1] == "durum":
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(durum(), ensure_ascii=False))
    else:
        sunucu()
