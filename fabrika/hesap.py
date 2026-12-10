# -*- coding: utf-8 -*-
"""Claude hesapları: panelin ve zamanlanmış görevlerin "beyni" hangi Claude hesabıyla çalışsın.

Claude Desktop kendi sohbetlerine girişini doğrudan verir; panel ise Claude Code'un kendi kayıtlı girişini kullanır.
Birden çok hesap için her hesaba ayrı bir Claude Code profili (CLAUDE_CONFIG_DIR) açılır:
  - varsayılan hesap  → ~/.claude (her zamanki giriş)
  - diğerleri          → ~/.videofabrika/hesaplar/<id>/  (konuşmalar, skill'ler, eklentiler ~/.claude ile ortak: dizin bağlantısı)
Böylece giriş dosyaları hiç takas edilmez, iki hesap aynı anda da çalışabilir ve bir konuşma öbür hesapta sürer.

Otomatik uyum: hesap kullanım sınırına takılınca köprü (ajan_kopru) girişi açık öbür hesaba geçip aynı mesajı yeniden
gönderir; panel açılışta aktif hesabın değiştiğini görürse bildirir. Kayıt: ~/.videofabrika/hesaplar/hesaplar.json
(e-posta/plan gibi görünen bilgiler; şifre, jeton yok — jetonlar Claude Code'un kendi dosyasında kalır).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

from guvenlik import json_yaz, maskele

EV = os.path.expanduser("~")
VARSAYILAN_KLASOR = os.path.join(EV, ".claude")
KOK = os.path.join(EV, ".videofabrika", "hesaplar")
KAYIT = os.path.join(KOK, "hesaplar.json")
# Hesaplar arasında ortak kalanlar (konuşmalar öbür hesapta da sürsün, skill/eklenti bir kez kurulsun)
ORTAK_KLASORLER = ["projects", "skills", "plugins", "agents", "commands", "file-history", "todos"]
ORTAK_DOSYALAR = ["CLAUDE.md", "keybindings.json"]
LIMIT_DESENI = re.compile(r"usage limit|hit your (usage )?limit|limit reached|rate.?limit|out of (extra )?usage|kullanım sınır", re.I)
LIMIT_BEKLE_SN = 60 * 60  # sınıra takılan hesap bu süre yedek olarak seçilmez (sıfırlanma saati bilinmiyorsa)
GIZLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_kilit = threading.Lock()


def _oku():
    try:
        with open(KAYIT, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("aktif", "varsayilan")
    d.setdefault("otomatik", True)
    h = d.setdefault("hesaplar", {})
    h.setdefault("varsayilan", {"ad": "Hesap 1", "klasor": None})
    return d


def _yaz(d):
    os.makedirs(KOK, exist_ok=True)
    gecici = KAYIT + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(gecici, KAYIT)


def klasor(hid, d=None):
    d = d or _oku()
    k = (d["hesaplar"].get(hid) or {}).get("klasor")
    return k or VARSAYILAN_KLASOR


def _profili_tazele(hedef):
    """Ek hesabın profilinde ortak klasörleri bağla, ortak ayar dosyalarını güncel tut."""
    hedef = os.path.normpath(hedef)
    os.makedirs(hedef, exist_ok=True)
    for ad in ORTAK_KLASORLER:
        kaynak, yer = os.path.join(VARSAYILAN_KLASOR, ad), os.path.join(hedef, ad)
        os.makedirs(kaynak, exist_ok=True)
        if not os.path.exists(yer):
            r = subprocess.run(["cmd", "/c", "mklink", "/J", yer, kaynak], capture_output=True, creationflags=GIZLE)
            if r.returncode != 0:
                raise OSError(f"{ad} bağlanamadı: {(r.stdout + r.stderr).decode('mbcs', 'replace').strip()}")
    for ad in ORTAK_DOSYALAR:
        kaynak, yer = os.path.join(VARSAYILAN_KLASOR, ad), os.path.join(hedef, ad)
        if os.path.exists(kaynak) and (not os.path.exists(yer) or os.path.getmtime(kaynak) > os.path.getmtime(yer)):
            shutil.copy2(kaynak, yer)
    # Hesap profili kendi MCP bağlantılarını, yetkilerini ve kimlik bilgilerini taşır.
    cj = os.path.join(hedef, ".claude.json")
    if not os.path.exists(cj):
        json_yaz(cj, {"hasCompletedOnboarding": True})


def ortam(hid=None):
    """Claude Code sürecine verilecek ortam eklemeleri (varsayılan hesapta CLAUDE_CONFIG_DIR yok)."""
    d = _oku()
    hid = hid or d["aktif"]
    k = (d["hesaplar"].get(hid) or {}).get("klasor")
    if not k:
        return {}
    _profili_tazele(k)
    return {"CLAUDE_CONFIG_DIR": k}


def _claude():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ajan_kopru
    return ajan_kopru.claude_komut()


def _temiz_ortam(hid):
    env = {k: v for k, v in os.environ.items() if not (k in ("CLAUDECODE", "CLAUDE_CONFIG_DIR") or k.startswith("CLAUDE_CODE_")
                                                        or k.startswith("CLAUDE_AGENT_") or k in ("ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"))}
    env.update(ortam(hid))
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def kontrol(hid):
    """`claude auth status` → hesabın giriş durumu (e-posta, kuruluş, plan)."""
    try:
        r = subprocess.run([*_claude(), "auth", "status", "--json"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=30, env=_temiz_ortam(hid), creationflags=GIZLE)
        o = json.loads(r.stdout[r.stdout.find("{"):])
    except Exception as e:  # noqa: BLE001
        return {"giris": False, "hata": str(e)[:200]}
    return {"giris": bool(o.get("loggedIn")), "eposta": o.get("email"), "org": o.get("orgId"), "org_ad": o.get("orgName"),
            "plan": o.get("planTier") or o.get("subscriptionType"), "bitis": o.get("loginExpiresAt"), "yontem": o.get("authMethod")}


def durum(tazele=True):
    """Bütün hesaplar + aktif hesap + değişiklik bilgisi (panelin Ayarlar › Hesaplar bölümü ve açılış kontrolü)."""
    with _kilit:
        d = _oku()
    sonuc = {}
    if tazele:
        isler = [threading.Thread(target=lambda h=h: sonuc.__setitem__(h, kontrol(h))) for h in d["hesaplar"]]
        [t.start() for t in isler]
        [t.join() for t in isler]
    with _kilit:
        d = _oku()
        for hid, k in sonuc.items():
            if hid in d["hesaplar"]:
                d["hesaplar"][hid].update(k, son_kontrol=time.time())
        aktif = d["hesaplar"].get(d["aktif"]) or {}
        kimlik = aktif.get("org") or aktif.get("eposta")
        degisti = None
        if kimlik and d.get("son_gorulen") and d["son_gorulen"] != kimlik:
            degisti = {"onceki": d.get("son_gorulen_ad"), "simdiki": aktif.get("eposta") or aktif.get("ad")}
        if kimlik:
            d["son_gorulen"], d["son_gorulen_ad"] = kimlik, aktif.get("eposta") or aktif.get("ad")
        _yaz(d)
    simdi = time.time()
    liste = [{"id": hid, **{k: v for k, v in h.items() if k != "klasor"}, "aktif": hid == d["aktif"],
              "sinirda": bool(h.get("limit_zaman") and simdi - h["limit_zaman"] < LIMIT_BEKLE_SN)}
             for hid, h in d["hesaplar"].items()]
    return {"aktif": d["aktif"], "otomatik": d["otomatik"], "hesaplar": liste, "degisti": degisti}


def sec(hid):
    with _kilit:
        d = _oku()
        if hid not in d["hesaplar"]:
            raise SystemExit(f"hesap yok: {hid}")
        d["aktif"] = hid
        _yaz(d)
    return durum()


def otomatik(acik):
    with _kilit:
        d = _oku()
        d["otomatik"] = bool(acik)
        _yaz(d)
    return {"otomatik": d["otomatik"]}


def _giris_penceresi(hid):
    """Görünür bir konsolda `claude auth login` (tarayıcıda Claude hesabına giriş; şifreyi kullanıcı girer)."""
    env = _temiz_ortam(hid)
    subprocess.Popen([*_claude(), "auth", "login"], env=env, cwd=EV,
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def ekle(ad=None):
    """Yeni hesap profili aç ve giriş penceresini başlat. Giriş bitince panel durumu yeniler."""
    with _kilit:
        d = _oku()
        n = 2
        while f"hesap{n}" in d["hesaplar"]:
            n += 1
        hid = f"hesap{n}"
        k = os.path.join(KOK, hid)
        _profili_tazele(k)
        d["hesaplar"][hid] = {"ad": ad or f"Hesap {n}", "klasor": k}
        _yaz(d)
    _giris_penceresi(hid)
    return {"id": hid, "not": "Açılan pencerede tarayıcıdan Claude hesabına giriş yap; bitince panel kendisi görür."}


def giris(hid):
    _giris_penceresi(hid)
    return {"id": hid}


def sil(hid):
    if hid == "varsayilan":
        raise SystemExit("varsayılan hesap silinmez")
    with _kilit:
        d = _oku()
        h = d["hesaplar"].pop(hid, None)
        if d["aktif"] == hid:
            d["aktif"] = "varsayilan"
        _yaz(d)
    if h and h.get("klasor") and os.path.isdir(h["klasor"]):
        # önce dizin bağlantılarını kaldır (ortak klasörlerin içi silinmesin), sonra profili
        for ad in ORTAK_KLASORLER:
            yer = os.path.normpath(os.path.join(h["klasor"], ad))
            if os.path.isdir(yer):
                subprocess.run(["cmd", "/c", "rmdir", yer], capture_output=True, creationflags=GIZLE)
        shutil.rmtree(h["klasor"], ignore_errors=True)
    return durum(tazele=False)


def limit_mi(metin):
    return bool(metin and LIMIT_DESENI.search(str(metin)))


def limit_isaretle(hid, metin=""):
    with _kilit:
        d = _oku()
        if hid in d["hesaplar"]:
            d["hesaplar"][hid].update(limit_zaman=time.time(), limit_not=maskele(str(metin))[:200])
            _yaz(d)


def yedek(haric):
    """Sınıra takılmamış, girişi açık başka hesap (otomatik geçiş kapalıysa None)."""
    d = _oku()
    if not d.get("otomatik", True):
        return None
    simdi = time.time()
    adaylar = [h for h, v in d["hesaplar"].items() if h != haric and v.get("giris")
               and not (v.get("limit_zaman") and simdi - v["limit_zaman"] < LIMIT_BEKLE_SN)]
    for hid in adaylar:  # kayıttaki giriş eski olabilir: gerçekten açık mı bak
        if kontrol(hid).get("giris"):
            return hid
    return None


def gecis_yap(eski, neden=""):
    """Sınıra takılan hesaptan yedeğe geç ve aktif yap. → yeni hesap kimliği ya da None."""
    limit_isaretle(eski, neden)
    yeni = yedek(eski)
    if yeni:
        with _kilit:
            d = _oku()
            d["aktif"] = yeni
            _yaz(d)
    return yeni


def ad(hid):
    h = _oku()["hesaplar"].get(hid) or {}
    return h.get("eposta") or h.get("ad") or hid


def aktif():
    return _oku()["aktif"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    k = sys.argv[1] if len(sys.argv) > 1 else "durum"
    a = sys.argv[2] if len(sys.argv) > 2 else None
    f = {"durum": lambda: durum(), "sec": lambda: sec(a), "ekle": lambda: ekle(a), "giris": lambda: giris(a or aktif()),
         "sil": lambda: sil(a), "otomatik": lambda: otomatik(a in ("1", "acik", "true"))}[k]
    print(json.dumps(f(), ensure_ascii=False))
