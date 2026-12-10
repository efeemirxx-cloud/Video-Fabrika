# -*- coding: utf-8 -*-
"""Takvim: geçmişte yapılan işler + ileriye planlanan Claude görevleri.

Planlanan görev Windows Görev Zamanlayıcısı'na yazılır (\\VideoFabrika\\<id>; bilgisayarı uykudan uyandırır, kaçırılırsa
ilk fırsatta çalışır). Zamanı gelince `takvim.py calistir <id>` başsız Claude Code'u (kullanıcının Claude oturumu, panel
köprüsü) yazma iznini vererek çalıştırır; ajan işi baştan sona yürütür, kalite kapısından geçirir, teslim raporu yazar.
Sonuç `takvim/gorevler/<id>.json`'a, olaylar `<id>.log.jsonl`'a; bitince Windows bildirimi.

    python fabrika/takvim.py planla <marka> "<istem>" --zaman 2026-12-10T15:00 [--baslik ..] [--tekrar gunluk|haftalik]
    python fabrika/takvim.py liste [--marka m]
    python fabrika/takvim.py gecmis [--marka m] [--gun 60]
    python fabrika/takvim.py iptal|simdi|sil <id>
    python fabrika/takvim.py calistir <id>          (Görev Zamanlayıcısı çağırır)
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
import time
import uuid

import hafiza as H
from guvenlik import cli_utf8, dosya_kilidi, json_yaz, maskele, olay_ayikla

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOREVLER = os.path.join(KOK, "takvim", "gorevler")
GIZLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
KLASOR = "\\VideoFabrika\\"

TALIMAT = (
    "[Zamanlanmış görev · {id} · marka: {marka_ad} ({marka}) · planlanan: {zaman}]\n"
    "Kullanıcı şu an başında değil. Kullanıcı kararı gerekiyorsa ilgili aşamayı kontrol durumunda bırak: hafızadaki bilgilerle (Kural 0: önce istek_coz / "
    "marka_ozeti) ve makul varsayımlarla işi baştan sona yürüt; ilgili skill'i kullan (video-fabrika, kurgu, arastirma, "
    "tasarim, animasyon, tarayici, web-sitesi). Çıktılar markanın klasörüne (<marka>/kurgu/, <marka>/tasarim/ …). "
    "Teslimden önce kalite kapısı zorunlu (`python fabrika/kalite.py <çıktı> --marka {marka} --kaydet`); HATA varsa düzelt.\n"
    "Sınırlar: hiçbir şeyi yayınlama, paylaşma, gönderme, yükleme; hesap açma, ödeme, şifre girme yok; site değişikliğini "
    "commit/deploy etme (yalnız dosyada bırak). Belirsiz bir karar varsa en güvenli seçeneği uygula ve raporda yaz.\n"
    "En sonda 'TESLİM' başlıklı kısa bir rapor yaz: ne yapıldı, çıktı dosyaları (tam yol), kalite sonucu, kullanıcının "
    "karar vermesi gerekenler.\n\nGörev: {istem}"
)


def _yol(gid, uzanti=".json"):
    if not isinstance(gid, str) or not re.fullmatch(r"[0-9]{8}-[0-9]{4}-[0-9a-f]{6}", gid):
        raise ValueError("geçersiz görev kimliği")
    kok = H.marka_yolu(KOK, GOREVLER)
    if os.path.normcase(kok) != os.path.normcase(os.path.abspath(GOREVLER)):
        raise ValueError("görev klasörü başka bir konuma bağlı")
    hedef = os.path.join(kok, gid + uzanti)
    if os.path.lexists(hedef) and os.path.normcase(os.path.realpath(hedef)) != os.path.normcase(hedef):
        raise ValueError("görev dosyası başka bir konuma bağlı")
    return hedef


def _oku(gid):
    with open(_yol(gid), encoding="utf-8") as f:
        g = json.load(f)
    if not isinstance(g, dict) or g.get("id") != gid:
        raise ValueError("bozuk görev kaydı")
    return g


def _yaz(g):
    json_yaz(_yol(g["id"]), g)


def _marka_ad(kod):
    try:
        with open(os.path.join(KOK, kod, "marka.json"), encoding="utf-8") as f:
            m = json.load(f)
        return m.get("kisa_ad") or m.get("ad") or kod
    except OSError:
        return kod


def _ps(betik, **veri):
    env = os.environ | {"VF_GOREV_" + k.upper(): str(v) for k, v in veri.items()}
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "$ErrorActionPreference='Stop'; " + betik],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=GIZLE,
                       env=env, timeout=30)
    if r.returncode != 0:
        raise RuntimeError(maskele((r.stderr or r.stdout).strip()[-600:]))
    return r.stdout


def _pythonw():
    w = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return w if os.path.exists(w) else sys.executable


def _zamanla(g):
    """Windows Görev Zamanlayıcısı'na kaydet."""
    _yol(g["id"])
    betik = r"""
    $when = [datetime]::ParseExact($env:VF_GOREV_ZAMAN, 'yyyy-MM-ddTHH:mm', [Globalization.CultureInfo]::InvariantCulture)
    $trigger = switch ($env:VF_GOREV_TEKRAR) {
        'gunluk' { New-ScheduledTaskTrigger -Daily -At $when }
        'haftalik' { New-ScheduledTaskTrigger -Weekly -WeeksInterval 1 -DaysOfWeek $when.DayOfWeek -At $when }
        default { New-ScheduledTaskTrigger -Once -At $when }
    }
    $action = New-ScheduledTaskAction -Execute $env:VF_GOREV_PYTHON -Argument $env:VF_GOREV_ARG -WorkingDirectory $env:VF_GOREV_KOK
    $settings = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 4) -MultipleInstances IgnoreNew
    $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskPath $env:VF_GOREV_KLASOR -TaskName $env:VF_GOREV_ID -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description $env:VF_GOREV_BASLIK -Force | Out-Null
    """
    arg = subprocess.list2cmdline([os.path.abspath(__file__), "calistir", g["id"]])
    _ps(betik, zaman=g["zaman"], tekrar=g.get("tekrar") or "", python=_pythonw(), arg=arg,
        kok=KOK, klasor=KLASOR, id=g["id"], baslik="Video Fabrika: " + g["baslik"][:80])


def _zamanlamayi_sil(gid):
    _yol(gid)
    _ps(r"""
        $task = Get-ScheduledTask -TaskPath $env:VF_GOREV_KLASOR -TaskName $env:VF_GOREV_ID -ErrorAction SilentlyContinue
        if ($task) { Unregister-ScheduledTask -InputObject $task -Confirm:$false }
        """, klasor=KLASOR, id=gid)


def planla(marka, istem, zaman, baslik=None, tekrar=None, model=None, kim="panel", uretim_turu=None):
    if not istem or not istem.strip():
        raise ValueError("görev isteği boş olamaz")
    if tekrar not in (None, "", "gunluk", "haftalik"):
        raise ValueError("tekrar: gunluk | haftalik")
    marka = os.path.basename(H.marka_klasoru(marka))
    z = dt.datetime.fromisoformat(zaman)
    if z.tzinfo:
        z = z.astimezone().replace(tzinfo=None)
    if not tekrar and z < dt.datetime.now() - dt.timedelta(minutes=1):
        raise SystemExit("zaman geçmişte")
    gid = z.strftime("%Y%m%d-%H%M") + "-" + uuid.uuid4().hex[:6]
    g = {"id": gid, "marka": marka, "baslik": maskele((baslik or istem.strip().splitlines()[0])[:120]), "istem": maskele(istem.strip()),
         "zaman": z.isoformat(timespec="minutes"), "tekrar": tekrar or None, "model": model, "durum": "planlandi",
         "uretim_turu": uretim_turu,
         "olusturan": kim, "olusturma": dt.datetime.now().isoformat(timespec="seconds"), "calismalar": []}
    os.makedirs(os.path.dirname(_yol(gid)), exist_ok=True)
    with dosya_kilidi(_yol(gid, ".lock")):
        _yaz(g)
        try:
            _zamanla(g)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            g["durum"] = "hata"
            g["hata"] = maskele(f"Görev Zamanlayıcısı: {e}")
            _yaz(g)
            raise SystemExit(g["hata"]) from e
    return g


def sonraki_zaman(g, simdi=None):
    if g.get("durum") not in ("planlandi", "tekrar", "calisiyor"):
        return None
    z = dt.datetime.fromisoformat(g["zaman"])
    simdi = simdi or dt.datetime.now()
    gun = {"gunluk": 1, "haftalik": 7}.get(g.get("tekrar"))
    if gun and z <= simdi:
        adim = dt.timedelta(days=gun)
        z += ((simdi - z) // adim + 1) * adim
    return z.isoformat(timespec="minutes")


def liste(marka=None):
    out = []
    for y in glob.glob(os.path.join(GOREVLER, "*.json")):
        try:
            g = _oku(os.path.splitext(os.path.basename(y))[0])
            g["sonraki"] = sonraki_zaman(g)
        except (OSError, ValueError, KeyError, H.HafizaHatasi):
            continue
        if not marka or g.get("marka") == marka:
            out.append(g)
    return sorted(out, key=lambda g: g["sonraki"] or g["zaman"])


def _calisiyor(g):
    son = (g.get("calismalar") or [{}])[-1]
    if son.get("durum") != "calisiyor":
        return False
    return dt.datetime.now() - dt.datetime.fromisoformat(son["bas"]) < dt.timedelta(hours=4, minutes=5)


def iptal(gid):
    with dosya_kilidi(_yol(gid, ".lock")):
        g = _oku(gid)
        _zamanlamayi_sil(gid)
        g["durum"] = "iptal"
        _yaz(g)
        return g


def sil(gid):
    with dosya_kilidi(_yol(gid, ".lock")):
        g = _oku(gid)
        if _calisiyor(g):
            raise ValueError("çalışan görev silinemez")
        _zamanlamayi_sil(gid)
        for u in (".json", ".log.jsonl"):
            yol = _yol(gid, u)
            if os.path.exists(yol):
                os.remove(yol)
    return {"silindi": gid}


def simdi(gid):
    """Hemen arka planda çalıştır (panel kapansa da sürer)."""
    with dosya_kilidi(_yol(gid, ".lock")):
        g = _oku(gid)
        if g["durum"] == "iptal" or _calisiyor(g):
            raise ValueError("iptal edilmiş ya da çalışan görev başlatılamaz")
        bayrak = GIZLE | getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen([_pythonw(), os.path.abspath(__file__), "calistir", gid], cwd=KOK, creationflags=bayrak,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    return {"basladi": gid}


def _bildir(baslik, metin):
    try:
        _ps(r"""
            [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
            $x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
            $t = $x.GetElementsByTagName('text')
            $t.Item(0).AppendChild($x.CreateTextNode($env:VF_GOREV_BASLIK)) | Out-Null
            $t.Item(1).AppendChild($x.CreateTextNode($env:VF_GOREV_METIN)) | Out-Null
            $id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
            [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show([Windows.UI.Notifications.ToastNotification]::new($x))
            """, baslik=maskele(baslik)[:60], metin=maskele(metin).replace("\n", " ")[:180])
        return True
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return False


def _yeni_dosyalar(marka, bas):
    atla = ("\\hafiza\\.gecmis", "\\_panel\\", "\\.vf_onbellek", "\\.panel\\")
    out = []
    for y in glob.glob(os.path.join(KOK, marka, "**", "*.*"), recursive=True):
        if any(a in y for a in atla) or y.endswith((".ilerleme.json", ".log", ".tmp")):
            continue
        try:
            if os.path.getmtime(y) >= bas:
                out.append(y)
        except OSError:
            pass
    return sorted(out)


def _ajan_calismasi(g, istem, log):
    import ajan_kopru as AK
    import hesap as HS

    metin, oturum, hata = [], None, None
    mesaj = TALIMAT.format(id=g["id"], marka=g["marka"], marka_ad=_marka_ad(g["marka"]),
                            zaman=g["zaman"], istem=istem)
    hs = HS.aktif()
    for deneme in range(3):
        try:
            ajan = AK.ClaudeAjan(model=g.get("model"), izinler=AK.GENIS_IZINLER + ["mcp__claude-in-chrome", "mcp__tarayici"],
                                 chrome=True, hesap=hs, oturum=oturum, mcp_yetki="genis",
                                 ek_talimat=AK.PANEL_TALIMATI + " Bu bir zamanlanmış görev: kullanıcı başında değil.")
            try:
                hata = "ajan olumlu bir sonuç olayı göndermedi"
                for o in ajan.gonder(mesaj):
                    if o["tur"] != "metin_parca":
                        log.write(json.dumps(olay_ayikla(o), ensure_ascii=False) + "\n")
                        log.flush()
                    if o["tur"] == "basladi":
                        oturum = o.get("oturum")
                    elif o["tur"] == "metin":
                        metin.append(maskele(o.get("metin") or ""))
                    elif o["tur"] == "hata":
                        hata = o.get("metin") or "ajan hata verdi"
                        break
                    elif o["tur"] == "bitti":
                        hata = None if o.get("basarili") else o.get("sonuc") or "ajan turu başarısız"
                        if not hata and not metin and o.get("sonuc"):
                            metin.append(maskele(o["sonuc"]))
                        break
            finally:
                ajan.kapat()
        except Exception as e:
            hata = f"{type(e).__name__}: {e}"
        if not HS.limit_mi(hata) or deneme == 2:
            break
        yeni = HS.gecis_yap(hs, hata)
        if not yeni:
            break
        log.write(json.dumps({"tur": "hesap_degisti", "onceki": hs, "yeni": yeni}) + "\n")
        hs = yeni
    rapor = "\n".join(metin)
    i = rapor.rfind("TESLİM")
    return (rapor[i:] if i >= 0 else rapor)[-6000:], oturum, maskele(hata)


def _kaliteli_video_var(dosyalar):
    for yol in dosyalar:
        if not yol.lower().endswith(".mp4"):
            continue
        try:
            rapor = H.marka_yolu(os.path.dirname(yol), yol + ".kalite.json")
            if os.path.getmtime(rapor) >= os.path.getmtime(yol):
                with open(rapor, encoding="utf-8") as f:
                    if json.load(f).get("durum") in ("GEÇTİ", "BAK"):
                        return True
        except (OSError, ValueError, H.HafizaHatasi):
            continue
    return False


def calistir(gid):
    kilit = _yol(gid, ".lock")
    with dosya_kilidi(kilit):
        g = _oku(gid)
        if g["durum"] == "iptal" or _calisiyor(g):
            return g
        bas = time.time()
        calisma = {"bas": dt.datetime.now().isoformat(timespec="seconds"), "durum": "calisiyor"}
        g["calismalar"].append(calisma)
        g["durum"] = "calisiyor"
        _yaz(g)

    rapor, oturum, hata, bekliyor, ciktilar = "", None, None, False, []
    try:
        marka = os.path.basename(H.marka_klasoru(g["marka"]))
        if marka != g["marka"]:
            raise ValueError("görevin marka kodu değişmiş")
        otopilot = g.get("olusturan") == "uretim otopilot"
        istem = g["istem"]
        if otopilot:
            from uretim import otopilot_istemi
            istem = otopilot_istemi(g)
        bekliyor = istem is None
        if bekliyor:
            rapor = "Otopilot müzik onayı bekliyor."
        else:
            with open(_yol(gid, ".log.jsonl"), "a", encoding="utf-8") as log:
                rapor, oturum, hata = _ajan_calismasi(g, istem, log)
            ciktilar = _yeni_dosyalar(marka, bas)
            if not hata and not rapor.strip():
                hata = "ajan teslim raporu bırakmadı"
            if otopilot and not hata and not _kaliteli_video_var(ciktilar):
                hata = "bu çalışmada kalite kapısından geçmiş video bulunamadı"
    except Exception as e:
        hata = maskele(f"{type(e).__name__}: {e}")

    calisma.update({"bit": dt.datetime.now().isoformat(timespec="seconds"), "sure_sn": round(time.time() - bas),
                    "durum": "hata" if hata else "bekliyor" if bekliyor else "bitti", "oturum": oturum,
                    "hata": hata, "rapor": rapor, "ciktilar": sorted(ciktilar, key=lambda p: not p.lower().endswith(".mp4"))[:60]})
    with dosya_kilidi(kilit):
        g = _oku(gid)
        g["calismalar"][-1] = calisma
        if g["durum"] != "iptal":
            g["durum"] = "tekrar" if g.get("tekrar") else calisma["durum"]
        _yaz(g)
        if not g.get("tekrar"):
            try:
                _zamanlamayi_sil(gid)
            except (RuntimeError, OSError, subprocess.TimeoutExpired):
                pass
    _bildir(f"Video Fabrika · {_marka_ad(g['marka'])}",
            ("Görev hata verdi: " + hata) if hata else rapor if bekliyor else f"Teslim: {g['baslik']} ({len(ciktilar)} dosya)")
    return g


# ---- geçmiş --------------------------------------------------------------------------------------------------------

def _olay(z, tur, baslik, marka, yol=None, alt=None):
    return {"zaman": dt.datetime.fromtimestamp(z).isoformat(timespec="minutes") if isinstance(z, (int, float)) else z,
            "tur": tur, "baslik": baslik, "marka": marka, "yol": yol, "alt": alt}


def _hafiza_ozet(metin):
    """'marka.json site_proje: "eski" → yeni' gibi satırları okunur kısalt."""
    if metin.startswith("marka.json "):
        return "Marka bilgisi: " + metin[11:].split(":", 1)[0]
    return metin.split(" → ")[0][:90]


KONSEPT_AD = {"ritim": "Ritim videosu", "vitrin": "Vitrin videosu", "sehir": "Şehir tanıtımı", "sehir_kanca": "Şehir tanıtımı",
              "animasyon": "Animasyon"}


def _video_baslik(y):
    """Dosya adı yerine okunur başlık: kurgu.json konu/başlık, yoksa konsept + seri numarası."""
    k = {}
    for kj in (os.path.join(os.path.dirname(os.path.dirname(y)), "kurgu.json"), os.path.join(os.path.dirname(y), "kurgu.json")):
        try:
            k = json.load(open(kj, encoding="utf-8"))
            break
        except (OSError, ValueError):
            pass
    if k.get("konu") or k.get("baslik"):
        return str(k.get("konu") or k.get("baslik"))
    ad = os.path.splitext(os.path.basename(y))[0]
    import re
    m = re.search(r"[Ss]eri[_ ]?(\d+)", ad)
    if k.get("konsept") and m:
        return f"{KONSEPT_AD.get(k['konsept'], k['konsept'].capitalize())} · seri {int(m.group(1))}"
    return ad.replace("_", " ")


def _md_baslik(y, yedek):
    try:
        with open(y, encoding="utf-8") as f:
            for satir in f:
                if satir.startswith("# "):
                    return satir[2:].strip()
    except OSError:
        pass
    return yedek


def gecmis(marka=None, gun=90):
    sinir = time.time() - gun * 86400
    markalar = [marka] if marka else [os.path.basename(os.path.dirname(y)) for y in glob.glob(os.path.join(KOK, "*", "marka.json"))]
    olaylar = []
    for kod in markalar:
        mk = os.path.join(KOK, kod)
        for y in glob.glob(os.path.join(mk, "kurgu", "**", "*.mp4"), recursive=True):
            if "_motor_karsilastirma" in y or "\\_panel\\" in y:
                continue
            z = os.path.getmtime(y)
            if z >= sinir:
                olaylar.append(_olay(z, "video", _video_baslik(y), kod, y,
                                     os.path.basename(os.path.dirname(os.path.dirname(y)))))
        for y in glob.glob(os.path.join(mk, "**", "*.pdf"), recursive=True):
            if "\\fontlar\\" in y or "\\ilham\\" in y:
                continue
            z = os.path.getmtime(y)
            if z >= sinir:
                ad = os.path.splitext(os.path.basename(y))[0]
                ad = ad.replace("_baski", " · baskı").replace("_", " ")
                olaylar.append(_olay(z, "tasarim", ad[:1].upper() + ad[1:], kod, y))
        for y in glob.glob(os.path.join(mk, "hafiza", "analizler", "*.md")):
            z = os.path.getmtime(y)
            if z >= sinir:
                olaylar.append(_olay(z, "analiz", _md_baslik(y, os.path.basename(y)[11:-3].replace("-", " ").replace("_", " · ")), kod, y))
        try:
            with open(os.path.join(mk, "hafiza", "degisiklikler.log"), encoding="utf-8") as f:
                for satir in f:
                    p = satir.rstrip("\n").split("\t")
                    if len(p) >= 3:
                        try:
                            z = dt.datetime.fromisoformat(p[0].replace(" ", "T")[:19]).timestamp()
                        except ValueError:
                            continue
                        if z >= sinir:
                            olaylar.append(_olay(z, "hafiza", _hafiza_ozet(p[2]), kod, None, p[1]))
        except OSError:
            pass
        try:
            with open(os.path.join(mk, "marka.json"), encoding="utf-8") as f:
                sk = (json.load(f).get("site_proje") or {}).get("klasor")
        except (OSError, ValueError):
            sk = None
        if sk and os.path.isdir(sk):
            r = subprocess.run(["git", "-C", sk, "log", f"--since={gun}.days", "--date=iso-strict", "--pretty=format:%ad\x1f%s"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=GIZLE)
            for s in r.stdout.splitlines():
                if "\x1f" in s:
                    t, msj = s.split("\x1f", 1)
                    olaylar.append(_olay(dt.datetime.fromisoformat(t).astimezone().replace(tzinfo=None).isoformat(timespec="minutes"),
                                         "site", msj[:100], kod))
    for g in liste(marka):
        for c in g.get("calismalar", []):
            olaylar.append(_olay(c.get("bit") or c["bas"], "gorev", g["baslik"], g["marka"], None, c.get("durum")))
    olaylar.sort(key=lambda o: o["zaman"], reverse=True)
    return olaylar[:400]


def main():
    cli_utf8()
    if sys.stdout:  # pythonw (Görev Zamanlayıcısı) altında konsol yok
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest="k", required=True)
    x = s.add_parser("planla"); x.add_argument("marka"); x.add_argument("istem"); x.add_argument("--zaman", required=True)
    x.add_argument("--baslik"); x.add_argument("--tekrar", choices=["gunluk", "haftalik"]); x.add_argument("--model")
    x.add_argument("--kim", default="panel")
    x = s.add_parser("liste"); x.add_argument("--marka")
    x = s.add_parser("gecmis"); x.add_argument("--marka"); x.add_argument("--gun", type=int, default=90)
    for ad in ("iptal", "simdi", "sil", "calistir"):
        s.add_parser(ad).add_argument("id")
    a = p.parse_args()
    if a.k == "planla":
        r = planla(a.marka, a.istem, a.zaman, a.baslik, a.tekrar, a.model, a.kim)
    elif a.k == "liste":
        r = liste(a.marka)
    elif a.k == "gecmis":
        r = gecmis(a.marka, a.gun)
    else:
        r = {"iptal": iptal, "simdi": simdi, "sil": sil, "calistir": calistir}[a.k](a.id)
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
