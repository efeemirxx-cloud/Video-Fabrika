"""Google Flow iş yardımcısı — istem yazma ve aday klip seçme (tarayıcı adımları skill'de; bu araç onların öncesi/sonrası).

1) İSTEM: senaryodan sahne sahne Flow istemi (görsel: Nano Banana · video: Veo). Karakter ve yer tarifleri markanın
   karakter kartından (<marka>/ilham/animasyon/karakterler.md › "## Flow (EN)") BİREBİR eklenir → her sahnede aynı Usta.
   Replikler Türkçe ve tırnak içinde (Veo konuşturur); ekranda yazı/altyazı yasağı her isteme eklenir (altyazı sonradan).

     python fabrika/flow_plan.py istem <marka> <senaryo.json> [--klasor <iş klasörü>]
   senaryo.json:
     {"sahneler": [{"yer": "dükkan", "karakterler": ["Usta", "arkadaşlar"],
                    "eylem": "the friends walk in and greet the butcher behind the counter",
                    "replikler": [["arkadaşlar", "Usta!"], ["Usta", "Hoş geldiniz gençler"]],
                    "kamera": "medium shot, slow push-in", "sure": 8}, …]}
   → <klasör>/flow_plan.json + prompts.md (her sahne için 2 aday üretilir: sNN_a, sNN_b)

2) SEÇ: indirilen adayları (klipler/s01_*.mp4, s01-2.mp4 …) puanlar, her sahnenin en iyisini seçer:
   bozuk tabela/ekran yazısı (OCR), çekim içi biçim sıçraması (el/yüz erimesi), netlik, dikey biçim, replik varsa konuşma.
     python fabrika/flow_plan.py sec <klipler klasörü> [--marka <kod>] [--plan flow_plan.json]
   → secim.json (sahne → seçilen dosya + puanlar) ; kötü sahne "yeniden üret" diye işaretlenir.
"""
import glob
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---- 1) istem ------------------------------------------------------------------------------------------------------

def kart_oku(kod):
    """karakterler.md › '## Flow (EN)' → {anahtar(küçük harf): tarif}"""
    yol = os.path.join(KOK, kod, "ilham", "animasyon", "karakterler.md")
    if not os.path.exists(yol):
        raise SystemExit(f"{kod}: karakter kartı yok ({yol}) — önce animasyon skill'iyle kartı çıkar")
    metin = open(yol, encoding="utf-8").read()
    i = metin.find("## Flow (EN)")
    if i < 0:
        raise SystemExit(f"{kod}: karakter kartında '## Flow (EN)' bölümü yok — Flow istemleri için İngilizce tarif ekle")
    kart = {}
    for satir in metin[i:].splitlines()[1:]:
        if satir.startswith("## "):
            break
        m = re.match(r"\s*-\s*([^:]+):\s*(.+)", satir)
        if m:
            kart[m.group(1).strip().lower()] = m.group(2).strip()
    return kart


def _bul(kart, ad):
    a = ad.strip().lower()
    if a in kart:
        return kart[a]
    for k, v in kart.items():
        if a in k or k in a:
            return v
    return None


def istem_yaz(kod, senaryo, klasor=None):
    kart = kart_oku(kod)
    stil = kart.get("stil", "")
    yasak = kart.get("yasak", "no on-screen text, no subtitles, no watermark")
    sahneler, eksik = [], set()
    for n, s in enumerate(senaryo.get("sahneler", []), 1):
        parcalar = []
        kisiler = []
        for k in s.get("karakterler", []):
            t = _bul(kart, k)
            if t:
                kisiler.append(t)
            else:
                eksik.add(k)
        yer = _bul(kart, s["yer"]) if s.get("yer") else None
        if s.get("yer") and not yer:
            yer = s["yer"]  # kartta yoksa sahnedeki serbest tarif
        if kisiler:
            parcalar.append("Characters: " + "; ".join(kisiler) + ".")
        if yer and yer not in kisiler:
            parcalar.append("Setting: " + yer + ".")
        if s.get("eylem"):
            parcalar.append("Action: " + s["eylem"].rstrip(".") + ".")
        gorsel = " ".join([stil + "."] + parcalar + [f"Camera: {s['kamera']}." if s.get("kamera") else "", yasak + "."]).strip()
        replik = ""
        if s.get("replikler"):
            replik = " Dialogue in Turkish, lip-synced, natural voices: " + " ".join(
                f'{r[0]} says: "{r[1]}"' for r in s["replikler"]) + "."
        video = gorsel.replace(yasak + ".", "") + replik + f" Duration about {s.get('sure', 8)} seconds. " + yasak + "."
        sahneler.append({"no": n, "ad": f"s{n:02d}", "gorsel_istem": re.sub(r"\s+", " ", gorsel),
                         "video_istem": re.sub(r"\s+", " ", video), "replikler": s.get("replikler", []),
                         "sure": s.get("sure", 8), "adaylar": [f"s{n:02d}_a", f"s{n:02d}_b"]})
    plan = {"marka": kod, "ayar": {"gorsel": "Nano Banana · 2k · 9:16", "video": "Veo · 9:16 · ses açık",
                                   "malzeme": "ilham/animasyon/ref_*.jpg (karakter/yer referansı)"},
            "sahneler": sahneler, "kartta_olmayan": sorted(eksik)}
    if klasor:
        os.makedirs(klasor, exist_ok=True)
        json.dump(plan, open(os.path.join(klasor, "flow_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        md = [f"# Flow istemleri — {kod}", "", f"Ayar: {plan['ayar']['gorsel']} (görsel) · {plan['ayar']['video']} (video). "
              f"Malzeme: {plan['ayar']['malzeme']}. Her sahneden 2 aday; indirilenler `klipler/sNN_a.mp4`, `sNN_b.mp4`.", ""]
        for s in sahneler:
            md += [f"## {s['ad']}", "", "**Görsel:**", "", s["gorsel_istem"], "", "**Video:**", "", s["video_istem"], ""]
        if eksik:
            md += ["", "⚠ Kartta olmayan karakter: " + ", ".join(sorted(eksik)) + " — kartı genişlet ya da kullanıcıya sor."]
        open(os.path.join(klasor, "prompts.md"), "w", encoding="utf-8").write("\n".join(md))
    return plan


# ---- 2) aday seçimi ------------------------------------------------------------------------------------------------

def _ff(ad="ffmpeg"):
    import kalite_ek as KE
    return KE._ff(ad)


def _bilgi(yol):
    r = subprocess.run([_ff("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                        "-of", "json", yol], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return {}
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    return {"en": v.get("width", 0), "boy": v.get("height", 0), "sure": float(d.get("format", {}).get("duration", 0) or 0),
            "ses": any(s.get("codec_type") == "audio" for s in d.get("streams", []))}


def klip_puanla(yol, bilinen=(), replik_var=False):
    import cv2
    import numpy as np
    import tempfile
    import kalite_ek as KE
    import altyazi_zamanla as AZ

    b = _bilgi(yol)
    puan, notlar = 100.0, []
    if not b or b.get("sure", 0) < 1:
        return {"puan": 0, "notlar": ["okunamadı"], **b}
    if b["boy"] < b["en"]:
        puan -= 30
        notlar.append("yatay (dikey 9:16 değil)")
    # netlik + morf
    r = subprocess.run([_ff(), "-v", "error", "-i", yol, "-vf", "fps=12,scale=240:-2", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True)
    boy = int(round(b["boy"] * 240 / max(1, b["en"]) / 2) * 2)
    n = len(r.stdout) // (240 * boy) if boy else 0
    morf = 0
    if n >= 6:
        f = np.frombuffer(r.stdout[:n * 240 * boy], np.uint8).reshape(n, boy, 240).astype(np.float32)
        net = float(np.median([cv2.Laplacian(x, cv2.CV_32F).var() for x in f[::3]]))
        dif, alan = [], []
        for f0, f1 in zip(f[:-1], f[1:]):
            (dx, dy), _ = cv2.phaseCorrelate(f0, f1)
            f0k = cv2.warpAffine(f0, np.float32([[1, 0, dx], [0, 1, dy]]), (240, boy), borderMode=cv2.BORDER_REPLICATE)
            dd = np.abs(f1[8:-8, 8:-8] - f0k[8:-8, 8:-8])
            dif.append(float(dd.mean()))
            alan.append(float((dd > 25).mean()))
        dif, alan = np.array(dif), np.array(alan)
        med = np.median(dif) + 0.5
        for t_ in np.nonzero((dif > med * 4) & (dif > 6))[0]:
            z = (t_ + 1) / 12
            if 0.25 < z < b["sure"] - 0.25 and alan[t_] <= 0.35:
                morf += 1
        if morf:
            puan -= min(45, 15 * morf)
            notlar.append(f"{morf} ani biçim sıçraması (el/yüz erimesi olabilir)")
        puan += min(8.0, net / 40)
        if net < 30:
            puan -= 10
            notlar.append("bulanık")
    # ekran yazısı (OCR)
    gecici = tempfile.mkdtemp(prefix="vf_flow_")
    kareler = []
    for j, u in enumerate((0.25, 0.6, 0.9)):
        p = os.path.join(gecici, f"{j}.png")
        subprocess.run([_ff(), "-v", "error", "-y", "-ss", f"{b['sure'] * u:.2f}", "-i", yol, "-frames:v", "1", p])
        if os.path.exists(p):
            kareler.append(p)
    okunan = KE.ocr(kareler)
    bozuk = sorted({w for p in kareler for s_ in okunan.get(p, []) for w in s_.split() if KE.bozuk_kelime_mi(w, set(bilinen))})
    yazi = sorted({s_ for p in kareler for s_ in okunan.get(p, [])})
    for p in kareler:
        try:
            os.remove(p)
        except OSError:
            pass
    try:
        os.rmdir(gecici)
    except OSError:
        pass
    if bozuk:
        puan -= min(40, 12 * len(bozuk))
        notlar.append("bozuk yazı: " + ", ".join(bozuk[:5]))
    # konuşma
    konusma = 0.0
    if b.get("ses"):
        import kalite_ek as KE2
        SS, _ = KE2._vf_ses()
        x = SS.coz(yol)
        konusma = sum(y - a for a, y in AZ.konusma_ayir(x, KE2.SR)) if x.size else 0.0
    if replik_var:
        if not b.get("ses"):
            puan -= 35
            notlar.append("replik bekleniyordu ama klipte ses yok")
        elif konusma < 0.6:
            puan -= 25
            notlar.append(f"replik bekleniyordu, konuşma çok az ({konusma:.1f} sn)")
    return {"puan": round(max(0.0, puan), 1), "notlar": notlar, "konusma_sn": round(konusma, 2), "yazilar": yazi[:6], **b}


def sec(klasor, kod=None, plan_yolu=None, esik=60):
    plan = None
    for aday in (plan_yolu, os.path.join(klasor, "flow_plan.json"), os.path.join(klasor, "..", "flow_plan.json")):
        if aday and os.path.exists(aday):
            plan = json.load(open(aday, encoding="utf-8"))
            kod = kod or plan.get("marka")
            break
    bilinen = set()
    if kod:
        import kalite_ek as KE
        try:
            m = json.load(open(os.path.join(KOK, kod, "marka.json"), encoding="utf-8"))
            for a_ in [m.get("ad"), m.get("kisa_ad"), m.get("sehir"), m.get("slogan")] + list(m.get("takma_adlar") or []):
                if isinstance(a_, str):
                    bilinen |= set(KE._kelimeler(a_))
        except (OSError, ValueError):
            pass
    replikli = {s["ad"]: bool(s.get("replikler")) for s in (plan or {}).get("sahneler", [])}
    gruplar = {}
    for y in sorted(glob.glob(os.path.join(klasor, "*.mp4"))):
        m = re.match(r"(s\d{2})", os.path.basename(y).lower())
        if m:
            gruplar.setdefault(m.group(1), []).append(y)
    sonuc = {"klasor": os.path.abspath(klasor), "sahneler": {}}
    for ad, dosyalar in sorted(gruplar.items()):
        puanlar = [(y, klip_puanla(y, bilinen, replikli.get(ad, False))) for y in dosyalar]
        puanlar.sort(key=lambda x: -x[1]["puan"])
        en = puanlar[0]
        sonuc["sahneler"][ad] = {"secilen": en[0], "puan": en[1]["puan"], "yeniden_uret": en[1]["puan"] < esik,
                                 "adaylar": [{"dosya": y, **p} for y, p in puanlar]}
    if plan:
        sonuc["eksik_sahne"] = [s["ad"] for s in plan["sahneler"] if s["ad"] not in gruplar]
    json.dump(sonuc, open(os.path.join(klasor, "secim.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return sonuc


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="Flow istem + aday seçimi")
    s = p.add_subparsers(dest="k", required=True)
    x = s.add_parser("istem"); x.add_argument("marka"); x.add_argument("senaryo"); x.add_argument("--klasor")
    x = s.add_parser("sec"); x.add_argument("klasor"); x.add_argument("--marka"); x.add_argument("--plan"); x.add_argument("--esik", type=float, default=60)
    a = p.parse_args(argv)
    if a.k == "istem":
        sen = json.load(open(a.senaryo, encoding="utf-8"))
        plan = istem_yaz(a.marka, sen, a.klasor or os.path.dirname(os.path.abspath(a.senaryo)))
        print(json.dumps({"sahne": len(plan["sahneler"]), "kartta_olmayan": plan["kartta_olmayan"],
                          "ornek": plan["sahneler"][0]["video_istem"] if plan["sahneler"] else ""}, ensure_ascii=False, indent=1))
    else:
        r = sec(a.klasor, a.marka, a.plan, a.esik)
        for ad, v in r["sahneler"].items():
            print(f"{ad}: {os.path.basename(v['secilen'])} ({v['puan']})" + ("  ⚠ yeniden üret" if v["yeniden_uret"] else ""))
            for c in v["adaylar"]:
                print(f"     {os.path.basename(c['dosya'])}: {c['puan']} {'; '.join(c['notlar'])}")
        if r.get("eksik_sahne"):
            print("eksik sahne:", ", ".join(r["eksik_sahne"]))


if __name__ == "__main__":
    main()
