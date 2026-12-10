#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Panel ↔ Claude ajan köprüsü.

Panelin sohbetinde "Claude" seçilince panel bu köprüyle Claude Desktop'un kendi Claude Code motorunu (aynı kurulum, aynı
Claude oturumu/aboneliği) başsız modda çalıştırır. Ajan proje kökünde (<proje klasörü>) açılır, böylece:
  - CLAUDE.md / AGENTS.md kurallarını ve kullanıcının Claude hafızasını (~/.claude/projects/...) otomatik okur,
  - video-fabrika MCP sunucusuyla marka hafızasına, bilgi ağacına ve öğrenme araçlarına bağlanır,
  - video-fabrika skill'ini ve dosya araçlarını kullanır.
Ajanın yaptığı her adım (yazı, araç çağrısı, araç sonucu, bitiş) yapılandırılmış olay olarak döner; panel tuvali bunları çizer.

  python fabrika/ajan_kopru.py "Örnek Klinik'ün fontu ne?"                 tek mesaj (yeni oturum)
  python fabrika/ajan_kopru.py "devam et" --oturum <id>                 aynı konuşmaya devam
  python fabrika/ajan_kopru.py "..." --model sonnet --olaylar           ham olayları JSON satırı olarak yaz
  python fabrika/ajan_kopru.py --stdio [--oturum id] [--model m] [--caba high] [--yetki genis]  panel modu: stdin'den {"mesaj": "..."} satırları,
                                                                        stdout'a olay satırları (konuşma açık kalır)
"""
import argparse
import glob
import json
from guvenlik import maskele, olay_ayikla
import os
import re
import shutil
import subprocess
import sys
import threading

FABRIKA = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(FABRIKA)

PANEL_TALIMATI = (
    "Bu konuşma kullanıcının kendi 'Video Fabrika' panelindeki sohbetten geliyor (Türkçe konuş). Kullanıcı bir marka ya da "
    "iş andığında markayı ona yeniden anlattırma: önce video-fabrika MCP sunucusunun istek_coz aracını çağır (marka, bölüm, "
    "tam özet ve bilgi ağacı gelir), ayrıntı için dugum_oku kullan. Font, renk, tarz ve kurallar yalnız hafızadan; hafızada "
    "yoksa sor. Kullanıcı yeni bir bilgi ya da karar verirse aynı anda hafızaya yaz (kim: \"Claude (panel)\"). "
    "Ne yapacağını kısa bir planla söyle; panel adımlarını görselleştiriyor. "
    "Üretim isteği (araştırıp video/animasyon çıkarma, 'baştan sona', 'bu haftanın içeriği') gelirse uretim skill'ini "
    "(fabrika/skills/uretim/SKILL.md) uygula: işi `fabrika.py uretim baslat` ile kaydet, her aşamayı `uretim asama` ile yaz. "
    "Mesajdaki '[Panel bağlamı … · mod: …]' modu belirler: 'yarı otomatik'te her aşamanın sonunda dur ve onay iste; "
    "'tam otomatik'te yalnız müziği (en başta) sor, gerisini kendin karar verip bitir."
)

# Onaysız çalışabilecek araçlar: marka hafızası + okuma.
MCP_OKUMA = ["marka_listesi", "istek_coz", "bilgi_agaci", "dugum_oku", "marka_ozeti", "hafiza_oku",
             "ilham_listesi", "hafiza_ara", "medya_ara", "konusma_dok"]
VARSAYILAN_IZINLER = ["Read", "Glob", "Grep", "WebSearch", "WebFetch"] + [f"mcp__video-fabrika__{a}" for a in MCP_OKUMA]
# "Sorarak" yetkisi: okuma + plan + skill + tarayıcı onaysız; dosya yazma, komut ve diğer her araç panelde onay kartıyla sorulur.
ONAYLI_IZINLER = VARSAYILAN_IZINLER + ["Skill", "TodoWrite", "mcp__claude-in-chrome", "mcp__tarayici"]
# Panel ayarı "Claude dosya yazabilsin ve render alabilsin" açıkken eklenir (kullanıcının kendi seçimi).
GENIS_IZINLER = VARSAYILAN_IZINLER + ["mcp__video-fabrika", "Write", "Edit", "Bash", "PowerShell", "Skill", "TodoWrite"]


def claude_yolu():
    """Claude Desktop'un paketlediği Claude Code (en yeni sürüm), yoksa PATH'teki `claude`."""
    kok = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Claude-Data")
    adaylar = glob.glob(os.path.join(kok, "claude_*", "claude-code", "*", "*", "claude.exe"))

    def surum(y):
        s = os.path.basename(os.path.dirname(os.path.dirname(y)))
        return tuple(int(x) for x in re.findall(r"\d+", s))

    if adaylar:
        return max(adaylar, key=lambda y: (surum(y), os.path.getmtime(y)))
    y = shutil.which("claude.exe" if os.name == "nt" else "claude")
    if y:
        return y
    npm = os.path.join(os.environ.get("APPDATA", ""), "npm", "node_modules", "@anthropic-ai", "claude-code", "cli.js")
    if os.path.isfile(npm) and shutil.which("node"):
        return npm
    raise FileNotFoundError("Claude Code bulunamadı: Claude Desktop kurulu mu? (ya da `npm i -g @anthropic-ai/claude-code`)")


def claude_komut():
    yol = claude_yolu()
    if yol.lower().endswith(".js"):
        node = shutil.which("node")
        if not node:
            raise FileNotFoundError("Claude Code için Node.js bulunamadı")
        return [node, yol]
    return [yol]


def _mcp_ayar(yetki):
    with open(os.path.join(KOK, ".mcp.json"), encoding="utf-8") as f:
        ayar = json.load(f)
    for ad, sunucu in ayar["mcpServers"].items():
        sunucu["command"] = sys.executable
        sunucu["args"] = [os.path.join(KOK, "fabrika", "mcp_sunucu.py" if ad == "video-fabrika" else "tarayici_mcp.py")]
        if ad == "video-fabrika" and yetki in ("genis", "onayli"):
            sunucu["args"].append("--yaz")
    if yetki == "okuma":
        ayar["mcpServers"].pop("tarayici", None)
    return json.dumps(ayar, ensure_ascii=False)


def _cocuk_ortami(hesap=None):
    """Başka bir Claude Code oturumunun içinden çalıştırılınca (ör. geliştirme sırasında) iç içe oturum işaretlerini temizle;
    seçili Claude hesabının profilini (CLAUDE_CONFIG_DIR) ekle (fabrika/hesap.py)."""
    env = {k: v for k, v in os.environ.items() if not (k in ("CLAUDECODE", "CLAUDE_CONFIG_DIR", "ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY",
                                                          "ANTHROPIC_AUTH_TOKEN", "VF_MCP_YAZ")
                                                        or k.startswith("CLAUDE_CODE_") or k.startswith("CLAUDE_AGENT_"))}
    try:
        import hesap as H
        env.update(H.ortam(hesap))
    except Exception:  # noqa: BLE001 — hesap kaydı bozuksa varsayılan girişle çalış
        pass
    env["PYTHONIOENCODING"] = "utf-8"
    return env


class ClaudeAjan:
    """Tek konuşma: süreç açık kalır, mesajlar sırayla gönderilir (stream-json giriş/çıkış)."""

    def __init__(self, oturum=None, model=None, izinler=None, ek_talimat=PANEL_TALIMATI, klasor=KOK, caba=None, chrome=False,
                 onay=None, hesap=None, mcp_yetki="okuma"):
        """onay: izin listesinde olmayan her araç için çağrılan fonksiyon (istek_id → {"karar": "izin"|"hep"|"red", "not": …}).
        Verilmezse liste dışı araçlar sessizce reddedilir (başsız mod)."""
        self.oturum = oturum
        self.onay = onay
        try:
            import hesap as H
            self.hesap = hesap or H.aktif()
        except Exception:  # noqa: BLE001
            self.hesap = hesap or "varsayilan"
        self.hep_izin = set()
        args = claude_komut() + ["-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
                "--include-partial-messages", "--strict-mcp-config", "--mcp-config", _mcp_ayar(mcp_yetki),
                "--allowedTools", *(izinler or VARSAYILAN_IZINLER)]
        # markaların web sitesi klasörleri (marka.json › site_proje.klasor): Web sitesi bölümünden revizyon yapılabilsin
        try:
            import site_pano
            ekler = list(dict.fromkeys(site_pano.site_klasorleri()))
        except Exception:  # noqa: BLE001 — site bilgisi bozuksa sohbet yine açılsın
            ekler = []
        if ekler:
            args += ["--add-dir", *ekler]
        if onay:  # izin istekleri stream-json üzerinden control_request olarak gelir; panel onay kartı gösterir
            args += ["--permission-prompt-tool", "stdio"]
        if chrome:  # Claude in Chrome: kullanıcının Chrome'u (Instagram, Google Flow, Search Console)
            args += ["--chrome"]
        if ek_talimat:
            args += ["--append-system-prompt", ek_talimat]
        if model:
            args += [f"--model={model}"]
        if caba:
            args += [f"--effort={caba}"]
        if oturum:
            args += [f"--resume={oturum}"]
        # Pencereli uygulamadan (panel) açılınca konsol penceresi çıkmasın.
        bayrak = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.p = subprocess.Popen(args, cwd=klasor, env=_cocuk_ortami(self.hesap), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1,
                                  creationflags=bayrak)
        self._hata = []
        threading.Thread(target=lambda: self._hata.extend(self.p.stderr), daemon=True).start()

    def gonder(self, metin):
        """Mesajı gönder; ajanın olaylarını (panel biçiminde) üret, tur bitince dur."""
        msg = {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": metin}]}}
        self.p.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
        self.p.stdin.flush()
        for satir in self.p.stdout:
            satir = satir.strip()
            if not satir:
                continue
            try:
                o = json.loads(satir)
            except json.JSONDecodeError:
                continue
            if o.get("type") == "control_request":
                yield from self._izin_sor(o)
                continue
            for olay in self._cevir(o):
                yield olay
                if olay["tur"] == "bitti":
                    return
        hata = "".join(self._hata).strip()
        yield {"tur": "hata", "metin": hata[-800:] or f"ajan süreci kapandı (kod {self.p.poll()})"}

    def _yanitla(self, istek_id, yanit):
        cevap = {"type": "control_response", "response": {"subtype": "success", "request_id": istek_id, "response": yanit}}
        self.p.stdin.write(json.dumps(cevap, ensure_ascii=False) + "\n")
        self.p.stdin.flush()

    def _izin_sor(self, o):
        """Claude Code'un izin isteği (can_use_tool) → panel onay kartı → yanıt."""
        r = o.get("request") or {}
        rid = o.get("request_id")
        if r.get("subtype") != "can_use_tool":
            cevap = {"type": "control_response", "response": {"subtype": "error", "request_id": rid, "error": "desteklenmiyor"}}
            self.p.stdin.write(json.dumps(cevap) + "\n"); self.p.stdin.flush()
            return
        arac, girdi = r.get("tool_name", ""), r.get("input") or {}
        if arac in self.hep_izin:
            self._yanitla(rid, {"behavior": "allow", "updatedInput": girdi})
            return
        if not self.onay:
            self._yanitla(rid, {"behavior": "deny", "message": "Bu araç bu oturumda izinli değil."})
            return
        yield {"tur": "onay_iste", "id": rid, "arac": arac, "girdi": girdi, "aciklama": r.get("description") or r.get("display_name") or "",
               "arac_id": r.get("tool_use_id")}
        k = self.onay(rid) or {}
        karar = k.get("karar")
        if karar in ("izin", "hep"):
            if karar == "hep":
                self.hep_izin.add(arac)
            self._yanitla(rid, {"behavior": "allow", "updatedInput": girdi})
        else:
            not_ = (k.get("not") or "").strip()
            self._yanitla(rid, {"behavior": "deny", "message": "Kullanıcı panelden reddetti." + (f" Notu: {not_}" if not_ else "")
                                + " Başka yoldan zorlama; gerekirse kullanıcıya sor."})
        yield {"tur": "onay_sonuc", "id": rid, "karar": karar or "red"}

    def _cevir(self, o):
        """Claude Code stream-json olayı → panel olayı."""
        t = o.get("type")
        if t == "system" and o.get("subtype") == "init":
            self.oturum = o.get("session_id") or self.oturum
            mcp = {s.get("name"): s.get("status") for s in o.get("mcp_servers", [])}
            yield {"tur": "basladi", "oturum": self.oturum, "model": o.get("model"), "mcp": mcp,
                   "arac_sayisi": len(o.get("tools", []))}
        elif t == "stream_event":
            e = o.get("event", {})
            if e.get("type") == "content_block_delta" and e.get("delta", {}).get("type") == "text_delta":
                yield {"tur": "metin_parca", "metin": e["delta"]["text"]}
        elif t == "assistant":
            for b in o.get("message", {}).get("content", []):
                if b.get("type") == "tool_use":
                    yield {"tur": "arac", "id": b.get("id"), "ad": b.get("name"), "girdi": b.get("input")}
                elif b.get("type") == "text":
                    yield {"tur": "metin", "metin": b.get("text", "")}
        elif t == "user":
            for b in o.get("message", {}).get("content", []) if isinstance(o.get("message", {}).get("content"), list) else []:
                if b.get("type") == "tool_result":
                    ic = b.get("content")
                    if isinstance(ic, list):
                        ic = "".join(x.get("text", "") for x in ic if isinstance(x, dict))
                    yield {"tur": "arac_sonuc", "id": b.get("tool_use_id"), "hata": bool(b.get("is_error")),
                           "ozet": str(ic)[:300]}
        elif t == "result":
            self.oturum = o.get("session_id") or self.oturum
            yield {"tur": "bitti", "oturum": self.oturum, "basarili": not o.get("is_error"), "sonuc": o.get("result"),
                   "sure_sn": round((o.get("duration_ms") or 0) / 1000, 1), "tur_sayisi": o.get("num_turns")}

    def kapat(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except Exception:
            self.p.kill()


def stdio_sunucu(oturum=None, model=None, caba=None, yetki=None, kullanici=None, saglayici="claude"):
    """Panel modu: her stdin satırı bir istek; olaylar JSON satırı olarak stdout'a. Süreç kapanınca konuşma oturum
    kimliğiyle sonra sürdürülebilir."""
    import queue
    kilit = threading.Lock()

    def yaz(o):
        with kilit:
            print(json.dumps(olay_ayikla(o, ayrinti=True), ensure_ascii=False), flush=True)

    mesajlar, onaylar = queue.Queue(), queue.Queue()
    bekleyen_onay = {}

    def oku():
        for satir in sys.stdin:
            satir = satir.strip()
            if not satir:
                continue
            try:
                istek = json.loads(satir)
            except json.JSONDecodeError:
                yaz({"tur": "hata", "metin": "geçersiz istek satırı"})
                continue
            if istek.get("onay"):
                onaylar.put(istek)
            elif istek.get("mesaj"):
                mesajlar.put(istek)
        mesajlar.put(None)
        onaylar.put(None)

    def onay_bekle(rid):
        """Paneldeki onay kartının yanıtını bekle (başka isteğin yanıtı gelirse sakla)."""
        if rid in bekleyen_onay:
            return bekleyen_onay.pop(rid)
        while True:
            k = onaylar.get()
            if k is None:
                return {"karar": "red", "not": "panel kapandı"}
            if k.get("onay") == rid:
                return k
            bekleyen_onay[k.get("onay")] = k

    try:
        talimat = PANEL_TALIMATI
        if kullanici:
            talimat += f" Kullanıcının adı: {kullanici}."
        if yetki == "onayli":
            talimat += (" Bu oturumda dosya yazma ve komut çalıştırma her seferinde kullanıcıya panelde sorulur (onay kartı);"
                        " reddedilirse nedenini sor, zorlama. Gerekmedikçe komut çalıştırma; okuyup planla, sonra yaz.")
        if yetki in ("genis", "onayli"):
            talimat += (" Dosya yazabilirsen: video için video-fabrika skill'ini ve "
                        "`python video-fabrika/vf.py` komutlarını kullan; çıktılar <marka>/kurgu/ altına. Önce TodoWrite ile plan yaz."
                        " Tarayıcı (Instagram, Google Flow, Search Console) için tarayici skill'i; web sitesi için web-sitesi skill'i"
                        " (site klasörü marka.json › site_proje; commit/yayın yalnız kullanıcı isteyince).")
        izinler = {"genis": GENIS_IZINLER + ["mcp__claude-in-chrome", "mcp__tarayici"], "onayli": ONAYLI_IZINLER}.get(yetki)
        if saglayici in ("chatgpt", "gemini"):
            import diger_ajanlar as DA
            sinif = DA.CodexAjan if saglayici == "chatgpt" else DA.GeminiAjan
            ajan = sinif(oturum=oturum, model=model, caba=caba, yetki=yetki,
                         ek_talimat=talimat.replace("video-fabrika MCP sunucusunun istek_coz aracını", "video-fabrika MCP aracı istek_coz'u (yoksa `python fabrika/fabrika.py istek \"…\"`)"))
            yaz({"tur": "hazir", "claude": None, "saglayici": saglayici, "oturum": oturum, "model": model, "caba": caba, "yetki": yetki})
            threading.Thread(target=oku, daemon=True).start()
            try:
                while True:
                    istek = mesajlar.get()
                    if istek is None:
                        break
                    for olay in ajan.gonder(istek["mesaj"]):
                        yaz(olay)
            finally:
                ajan.kapat()
            return
        def yeni_ajan(ot, hs=None):
            return ClaudeAjan(oturum=ot, model=model, caba=caba, ek_talimat=talimat, chrome=yetki in ("genis", "onayli"),
                              izinler=izinler, onay=onay_bekle if yetki == "onayli" else None, hesap=hs,
                              mcp_yetki=yetki or "okuma")
        ajan = yeni_ajan(oturum)
    except FileNotFoundError as e:
        yaz({"tur": "hata", "metin": str(e)})
        return
    import hesap as H
    yaz({"tur": "hazir", "claude": claude_yolu(), "oturum": oturum, "model": model, "caba": caba, "yetki": yetki,
         "hesap": {"id": ajan.hesap, "ad": H.ad(ajan.hesap)}})
    threading.Thread(target=oku, daemon=True).start()
    try:
        while True:
            istek = mesajlar.get()
            if istek is None:
                break
            if not istek.get("mesaj"):
                continue
            for deneme in range(3):  # hesap kullanım sınırına takılırsa yedek hesapla aynı mesajı yeniden gönder
                sinir = None
                for olay in ajan.gonder(istek["mesaj"]):
                    metin = olay.get("metin") if olay["tur"] == "hata" else (olay.get("sonuc") if olay["tur"] == "bitti" and not olay.get("basarili") else None)
                    if metin and H.limit_mi(metin):
                        sinir = metin
                        break
                    yaz(olay)
                    if olay["tur"] == "hata":
                        return
                if not sinir:
                    break
                eski = ajan.hesap
                if deneme == 2:
                    yaz({"tur": "hata", "metin": "Hesap denemeleri tükendi: " + maskele(sinir)})
                    return
                yeni = H.gecis_yap(eski, sinir)
                if not yeni:
                    yaz({"tur": "hata", "metin": f"Claude hesabı kullanım sınırında ({H.ad(eski)}): {sinir}"
                                                 " — Ayarlar › Profil › Claude hesapları'ndan başka hesap ekleyebilirsin."})
                    return
                ot = ajan.oturum
                ajan.kapat()
                yaz({"tur": "hesap_degisti", "onceki": H.ad(eski), "yeni": H.ad(yeni), "id": yeni, "neden": "sınır"})
                ajan = yeni_ajan(ot, yeni)
    finally:
        ajan.kapat()


def main():
    if "--stdio" in sys.argv:
        q = argparse.ArgumentParser()
        q.add_argument("--stdio", action="store_true")
        q.add_argument("--oturum")
        q.add_argument("--model")
        q.add_argument("--caba", choices=["low", "medium", "high", "xhigh", "max"])
        q.add_argument("--yetki", choices=["okuma", "onayli", "genis"], default="okuma")
        q.add_argument("--kullanici")
        q.add_argument("--saglayici", choices=["claude", "chatgpt", "gemini"], default="claude")
        a = q.parse_args()
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
        stdio_sunucu(a.oturum, a.model, a.caba, a.yetki, a.kullanici, a.saglayici)
        return
    p = argparse.ArgumentParser()
    p.add_argument("mesaj")
    p.add_argument("--oturum", help="devam edilecek konuşmanın kimliği")
    p.add_argument("--model")
    p.add_argument("--caba", choices=["low", "medium", "high", "xhigh", "max"], help="düşünme çabası")
    p.add_argument("--olaylar", action="store_true", help="panel olaylarını JSON satırı olarak yaz")
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    ajan = ClaudeAjan(oturum=a.oturum, model=a.model, caba=a.caba)
    try:
        for olay in ajan.gonder(a.mesaj):
            if a.olaylar:
                print(json.dumps(olay, ensure_ascii=False), flush=True)
            elif olay["tur"] == "basladi":
                print(f"[Claude · {olay['model']} · oturum {olay['oturum']} · MCP {olay['mcp']}]", flush=True)
            elif olay["tur"] == "metin_parca":
                print(olay["metin"], end="", flush=True)
            elif olay["tur"] == "arac":
                print(f"\n  ⚙ {olay['ad']} {json.dumps(olay['girdi'], ensure_ascii=False)[:120]}", flush=True)
            elif olay["tur"] == "arac_sonuc" and olay["hata"]:
                print(f"  ✗ {olay['ozet'][:200]}", flush=True)
            elif olay["tur"] == "bitti":
                print(f"\n[bitti · {olay['sure_sn']} sn · {olay['tur_sayisi']} adım · oturum {olay['oturum']}]")
            elif olay["tur"] == "hata":
                print(f"\n[HATA] {olay['metin']}")
    finally:
        ajan.kapat()


if __name__ == "__main__":
    main()
