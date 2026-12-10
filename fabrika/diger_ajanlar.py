# -*- coding: utf-8 -*-
"""Panel sohbeti için Claude dışı ajanlar: ChatGPT (Codex CLI) ve Gemini (Antigravity CLI `agy`; yoksa eski Gemini CLI).

İkisi de kullanıcının kendi oturumuyla çalışır (Codex: `codex login` · ChatGPT hesabı; Gemini: Antigravity uygulaması/IDE
girişi `agy` ile paylaşılır). 2026-06-18'den beri kişisel Google hesapları (ücretsiz, AI Pro/Ultra) eski Gemini CLI'de
çalışmıyor ve Gemini 4 modelleri yalnız Antigravity CLI'de; eski CLI yalnız Code Assist kurumsal lisansları için kaldı. Olayları ajan_kopru.ClaudeAjan ile aynı panel biçimine çevirir: basladi, metin_parca, metin, arac,
arac_sonuc, bitti, hata. Her mesaj ayrı süreçtir; konuşma oturum kimliğiyle sürer (Codex thread_id, Gemini session_id).
İstem standart girişten verilir (Windows'ta cmd.exe tırnak/özel karakter bozmasın diye CLI'ler node ile doğrudan açılır).

Yetki: okuma ve "sorarak" → salt okuma (bu CLI'ler başsız modda onay kartı desteklemez); serbest → çalışma klasörüne yazma.
"""
import json
import os
import shutil
import subprocess
import threading
import time

FABRIKA = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(FABRIKA)
NPM = os.path.join(os.environ.get("APPDATA", ""), "npm")
GIZLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# Önce projenin kendi kopyası (araclar/cli): Microsoft Store Python'u %APPDATA%/npm klasörünü göremiyor.
YEREL_CLI = os.path.join(KOK, "araclar", "cli", "node_modules")


def _node_cli(paket_js, ad):
    node = shutil.which("node")
    for kok in (YEREL_CLI, os.path.join(NPM, "node_modules")):
        js = os.path.join(kok, *paket_js.split("/"))
        if os.path.exists(js) and node:
            return [node, js]
    y = shutil.which(ad + ".exe" if os.name == "nt" else ad)
    if y:
        return [y]
    raise FileNotFoundError(f"{ad} bulunamadı: araclar/cli klasöründe `npm i {'@openai/codex' if ad == 'codex' else '@google/gemini-cli'}` ile kur.")


def codex_komut():
    return _node_cli("@openai/codex/bin/codex.js", "codex")


def gemini_komut():
    return _node_cli("@google/gemini-cli/bundle/gemini.js", "gemini")


AGY_KUR = "PowerShell'de: irm https://antigravity.google/cli/install.ps1 | iex"


def agy_komut():
    """Antigravity CLI: kurucu %LOCALAPPDATA%/agy/bin altına koyar (Store Python PATH'i görmeyebilir)."""
    for y in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "agy", "bin", "agy.exe"), shutil.which("agy.exe" if os.name == "nt" else "agy")):
        if y and os.path.exists(y):
            return [y]
    raise FileNotFoundError("Antigravity CLI (agy) kurulu değil. " + AGY_KUR)


# agy model kimliği çabayı da taşır (gemini-4-neon-high); modelin desteklemediği çaba en yakın alta iner
AGY_CABA = {"gemini-4-neon": ["low", "medium", "high", "xhigh"], "gemini-4-carbon": ["low", "medium", "high"],
            "gemini-4-hydrogen": ["low", "medium", "high", "xhigh"]}


def agy_model(model, caba):
    if not model or model == "gemini":
        model = "gemini-4-hydrogen"
    seviyeler = AGY_CABA.get(model)
    if not seviyeler:  # tam kimlik verilmiş (ör. gemini-3.6-flash-high)
        return model
    sira = ["low", "medium", "high", "xhigh"]
    c = caba if caba in sira else "high"
    while c not in seviyeler:
        c = sira[sira.index(c) - 1]
    return f"{model}-{c}"


def durum():
    """Ayarlar için: kurulu mu, oturum açık mı."""
    out = {}
    try:
        k = codex_komut()
        r = subprocess.run(k + ["login", "status"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=30, creationflags=GIZLE)
        metin = (r.stdout + r.stderr).strip()
        out["chatgpt"] = {"kurulu": True, "oturum": "Logged in" in metin, "not": metin.splitlines()[-1] if metin else ""}
    except Exception as e:  # noqa: BLE001
        out["chatgpt"] = {"kurulu": False, "oturum": False, "not": str(e)}
    try:
        agy_komut()
        out["gemini"] = {"kurulu": True, "oturum": True, "arac": "agy",
                         "not": "Antigravity uygulamasının Google girişini kullanır"}
        return out
    except FileNotFoundError:
        pass
    try:
        gemini_komut()
        ayar = os.path.join(os.path.expanduser("~"), ".gemini", "settings.json")
        kimlik = os.path.join(os.path.expanduser("~"), ".gemini", "oauth_creds.json")
        oturum = bool(os.environ.get("GEMINI_API_KEY")) or os.path.exists(kimlik)
        if not oturum and os.path.exists(ayar):
            try:
                oturum = bool(json.load(open(ayar, encoding="utf-8")).get("security", {}).get("auth", {}).get("selectedType"))
            except (OSError, ValueError):
                pass
        out["gemini"] = {"kurulu": True, "oturum": oturum, "arac": "gemini",
                         "not": "Kişisel Google hesapları için Antigravity CLI gerekir. " + AGY_KUR}
    except Exception as e:  # noqa: BLE001
        out["gemini"] = {"kurulu": False, "oturum": False, "not": str(e)}
    return out


def giris(ad):
    """Görünür konsolda ChatGPT (codex login) ya da Gemini (etkileşimli; ilk açılışta Google ile giriş) girişini başlat."""
    if ad == "chatgpt":
        k, baslik = codex_komut() + ["login"], "ChatGPT girisi"
    else:
        try:
            k, baslik = agy_komut(), "Antigravity girisi - Google ile giris yap, sonra /quit"
        except FileNotFoundError:
            k, baslik = ["powershell", "-NoProfile", "-Command", "irm https://antigravity.google/cli/install.ps1 | iex"], "Antigravity CLI kurulumu"
    subprocess.Popen(["cmd", "/c", "start", baslik, "cmd", "/k", *k], cwd=KOK)
    return {"ad": ad}


class _CliAjan:
    ad = "cli"

    def __init__(self, oturum=None, model=None, caba=None, yetki="okuma", ek_talimat=""):
        self.oturum, self.model, self.caba, self.yetki, self.ek_talimat = oturum, model, caba, yetki, ek_talimat
        self.p = None
        self.ilk = not oturum

    def _baslat(self, args, istem):
        self.p = subprocess.Popen(args, cwd=KOK, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=GIZLE,
                                  env={**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1",
                                       "VF_MCP_YAZ": "1" if self.yetki == "genis" else "0"})
        self._hata = []
        threading.Thread(target=lambda: self._hata.extend(self.p.stderr), daemon=True).start()
        self.p.stdin.write(istem)
        self.p.stdin.close()

    def _istem(self, metin):
        if self.ilk and self.ek_talimat:
            self.ilk = False
            return f"{self.ek_talimat}\n\n---\n\n{metin}"
        self.ilk = False
        return metin

    def kapat(self):
        if self.p and self.p.poll() is None:
            try:
                self.p.kill()
            except OSError:
                pass


class CodexAjan(_CliAjan):
    ad = "chatgpt"

    def gonder(self, metin):
        bas = time.time()
        args = codex_komut() + ["exec", "--json", "--skip-git-repo-check", "-C", KOK,
                                "-s", "workspace-write" if self.yetki == "genis" else "read-only",
                                "-c", 'approval_policy="never"']
        for ad, betik in (("video-fabrika", "mcp_sunucu.py"), ("tarayici", "tarayici_mcp.py")):
            komut = json.dumps(sys.executable)
            mcp_args = [os.path.join(FABRIKA, betik)]
            if ad == "video-fabrika" and self.yetki == "genis":
                mcp_args.append("--yaz")
            args += ["-c", f"mcp_servers.{ad}.command={komut}",
                     "-c", f"mcp_servers.{ad}.args={json.dumps(mcp_args)}"]
        if self.model and self.model != "chatgpt":
            args += ["-m", self.model]
        if self.caba in ("low", "medium", "high", "xhigh", "max"):  # GPT-6.x: low…max (ultra alt ajan açar, burada kullanılmaz)
            args += ["-c", f'model_reasoning_effort="{self.caba}"']
        if self.oturum:
            args += ["resume", self.oturum]
        args += ["-"]
        try:
            self._baslat(args, self._istem(metin))
        except FileNotFoundError as e:
            yield {"tur": "hata", "metin": str(e)}
            return
        for satir in self.p.stdout:
            satir = satir.strip()
            if not satir.startswith("{"):
                continue
            try:
                o = json.loads(satir)
            except json.JSONDecodeError:
                continue
            t = o.get("type")
            if t == "thread.started":
                self.oturum = o.get("thread_id") or self.oturum
                yield {"tur": "basladi", "oturum": self.oturum, "model": self.model or "chatgpt", "mcp": {}, "arac_sayisi": 0}
            elif t in ("item.started", "item.completed"):
                yield from self._oge(o.get("item") or {}, t == "item.completed")
            elif t == "turn.completed":
                yield {"tur": "bitti", "oturum": self.oturum, "basarili": True, "sonuc": None,
                       "sure_sn": round(time.time() - bas, 1), "tur_sayisi": None}
                return
            elif t in ("turn.failed", "error"):
                m = (o.get("error") or {}).get("message") if t == "turn.failed" else o.get("message")
                if t == "turn.failed" or "limit" in str(m).lower():
                    yield {"tur": "hata", "metin": f"ChatGPT: {m}"}
                    return
        self.p.wait()
        hata = "".join(self._hata).strip()
        yield {"tur": "hata", "metin": "ChatGPT süreci beklenmedik biçimde kapandı. " + hata[-500:]}

    def _oge(self, it, bitti):
        tur, iid = it.get("type"), it.get("id")
        if tur == "agent_message" and bitti:
            yield {"tur": "metin", "metin": it.get("text", "")}
        elif tur == "command_execution":
            if not bitti:
                yield {"tur": "arac", "id": iid, "ad": "Bash", "girdi": {"command": it.get("command", ""), "description": it.get("command", "")[:80]}}
            else:
                yield {"tur": "arac_sonuc", "id": iid, "hata": (it.get("exit_code") or 0) != 0, "ozet": str(it.get("aggregated_output", ""))[:300]}
        elif tur == "mcp_tool_call":
            if not bitti:
                yield {"tur": "arac", "id": iid, "ad": f"mcp__{it.get('server')}__{it.get('tool')}", "girdi": it.get("arguments") or {}}
            else:
                yield {"tur": "arac_sonuc", "id": iid, "hata": it.get("status") == "failed", "ozet": str(it.get("result") or it.get("error") or "")[:300]}
        elif tur == "file_change" and bitti:
            for i, c in enumerate(it.get("changes") or []):
                yield {"tur": "arac", "id": f"{iid}-{i}", "ad": "Edit" if c.get("kind") == "update" else "Write", "girdi": {"file_path": c.get("path", "")}}
                yield {"tur": "arac_sonuc", "id": f"{iid}-{i}", "hata": it.get("status") == "failed", "ozet": c.get("kind", "")}
        elif tur == "web_search" and bitti:
            yield {"tur": "arac", "id": iid, "ad": "WebSearch", "girdi": {"query": it.get("query", "")}}
            yield {"tur": "arac_sonuc", "id": iid, "hata": False, "ozet": ""}
        elif tur == "todo_list":
            yield {"tur": "arac", "id": f"{iid}-{int(time.time() * 1000)}", "ad": "TodoWrite",
                   "girdi": {"todos": [{"content": x.get("text", ""), "status": "completed" if x.get("completed") else "pending"} for x in it.get("items") or []]}}


GEMINI_ARAC = {"run_shell_command": "Bash", "write_file": "Write", "replace": "Edit", "read_file": "Read", "read_many_files": "Read",
               "google_web_search": "WebSearch", "web_fetch": "WebFetch", "glob": "Glob", "search_file_content": "Grep", "list_directory": "Glob",
               "write_todos": "TodoWrite"}


class GeminiAjan(_CliAjan):
    ad = "gemini"

    def gonder(self, metin):
        try:
            agy = agy_komut()
        except FileNotFoundError:
            agy = None
        if agy:
            yield from self._agy(agy, metin)
        else:
            yield from self._eski(metin)

    def _agy(self, agy, metin):
        """Antigravity CLI başsız: tek JSON zarfı (conversation_id, status, response, error, usage)."""
        bas = time.time()
        args = agy + ["-p", self._istem(metin), "--output-format", "json", "--model", agy_model(self.model, self.caba)]
        args += ["--dangerously-skip-permissions"] if self.yetki == "genis" else ["--mode", "plan"]
        if self.oturum:
            args += ["--conversation", self.oturum]
        yield {"tur": "basladi", "oturum": self.oturum, "model": self.model or "gemini-4-hydrogen", "mcp": {}, "arac_sayisi": 0}
        self.p = subprocess.Popen(args, cwd=KOK, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, encoding="utf-8", errors="replace", creationflags=GIZLE,
                                  env={**os.environ, "NO_COLOR": "1"})
        out, err = self.p.communicate()
        try:
            o = json.loads(out[out.index("{"):])
        except ValueError:
            hata = (err or out).strip()
            if "authentication required" in hata.lower():
                hata = "Antigravity'ye giriş yapılmamış: Ayarlar › Kurulum rehberi › Gemini › Giriş yap."
            yield {"tur": "hata", "metin": "Gemini: " + (hata[-500:] or "süreç beklenmedik biçimde kapandı")}
            return
        self.oturum = o.get("conversation_id") or self.oturum
        if o.get("error") or str(o.get("status", "")).upper() not in ("SUCCESS", "OK", "COMPLETED", ""):
            yield {"tur": "hata", "metin": f"Gemini: {o.get('error') or o.get('status')}"}
            return
        yield {"tur": "metin", "metin": o.get("response") or ""}
        yield {"tur": "bitti", "oturum": self.oturum, "basarili": True, "sonuc": None,
               "sure_sn": round(time.time() - bas, 1), "tur_sayisi": None}

    def _eski(self, metin):
        """Eski Gemini CLI (yalnız Code Assist kurumsal lisansı)."""
        bas = time.time()
        args = gemini_komut() + ["-p", "", "-o", "stream-json", "--approval-mode", "yolo" if self.yetki == "genis" else "plan",
                                 "--allowed-mcp-server-names", "video-fabrika", "tarayici"]
        if self.model and self.model != "gemini":
            args += ["-m", self.model]
        if self.oturum:
            args += ["--resume", self.oturum]
        try:
            self._baslat(args, self._istem(metin))
        except FileNotFoundError as e:
            yield {"tur": "hata", "metin": str(e)}
            return
        for satir in self.p.stdout:
            satir = satir.strip()
            if not satir.startswith("{"):
                continue
            try:
                o = json.loads(satir)
            except json.JSONDecodeError:
                continue
            t = o.get("type")
            if t == "init":
                self.oturum = o.get("session_id") or self.oturum
                yield {"tur": "basladi", "oturum": self.oturum, "model": o.get("model") or self.model or "gemini", "mcp": {}, "arac_sayisi": 0}
            elif t == "message" and o.get("role") == "assistant":
                yield {"tur": "metin_parca", "metin": o.get("content", "")}
            elif t == "tool_use":
                ad = o.get("tool_name", "")
                ad = GEMINI_ARAC.get(ad) or (f"mcp__video-fabrika__{ad}" if not ad.startswith("mcp") else ad)
                g = o.get("parameters") or {}
                if ad == "Bash":
                    g = {"command": g.get("command", ""), "description": g.get("description", "")}
                elif "absolute_path" in g or "path" in g:
                    g = {**g, "file_path": g.get("absolute_path") or g.get("file_path") or g.get("path")}
                yield {"tur": "arac", "id": o.get("tool_id"), "ad": ad, "girdi": g}
            elif t == "tool_result":
                yield {"tur": "arac_sonuc", "id": o.get("tool_id"), "hata": o.get("status") == "error",
                       "ozet": str(o.get("output") or (o.get("error") or {}).get("message") or "")[:300]}
            elif t == "error" and o.get("severity") != "warning":
                yield {"tur": "hata", "metin": f"Gemini: {o.get('message')}"}
                return
            elif t == "result":
                yield {"tur": "bitti", "oturum": self.oturum, "basarili": o.get("status") == "success", "sonuc": None,
                       "sure_sn": round(time.time() - bas, 1), "tur_sayisi": None}
                return
        self.p.wait()
        hata = "".join(self._hata).strip()
        if "Auth method" in hata or "auth" in hata.lower():
            hata = "Gemini'ye giriş yapılmamış: terminalde bir kez `gemini` çalıştırıp Google hesabınla giriş yap."
        yield {"tur": "hata", "metin": "Gemini: " + (hata[-500:] or "süreç beklenmedik biçimde kapandı")}


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(durum(), ensure_ascii=False, indent=1))
