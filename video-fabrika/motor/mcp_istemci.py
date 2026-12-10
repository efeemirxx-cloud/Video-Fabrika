"""Küçük stdio MCP istemcisi: Craft uygulamalarının `<app>-cli mcp` sunucusunu bir ajan gibi sürmek için."""
import json
import subprocess
import sys
import threading
import queue


class MCP:
    def __init__(self, komut, env=None, cwd=None):
        self.p = subprocess.Popen(komut, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  env=env, cwd=cwd, bufsize=0)
        self.q = queue.Queue()
        self.hata = []
        threading.Thread(target=self._oku, daemon=True).start()
        threading.Thread(target=self._hata_oku, daemon=True).start()
        self.n = 0
        r = self.istek("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                      "clientInfo": {"name": "video-fabrika", "version": "0.1"}})
        self.sunucu = r.get("serverInfo")
        self._yaz({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _oku(self):
        for satir in self.p.stdout:
            satir = satir.strip()
            if satir:
                try:
                    self.q.put(json.loads(satir))
                except json.JSONDecodeError:
                    pass

    def _hata_oku(self):
        for satir in self.p.stderr:
            self.hata.append(satir.decode("utf-8", "replace").rstrip())

    def _yaz(self, msj):
        self.p.stdin.write((json.dumps(msj, ensure_ascii=False) + "\n").encode("utf-8"))
        self.p.stdin.flush()

    def istek(self, yontem, params=None, zaman=600):
        self.n += 1
        kimlik = self.n
        self._yaz({"jsonrpc": "2.0", "id": kimlik, "method": yontem, "params": params or {}})
        while True:
            m = self.q.get(timeout=zaman)
            if m.get("id") == kimlik:
                if "error" in m:
                    raise RuntimeError(f"{yontem}: {m['error']}")
                return m.get("result", {})

    def araclar(self):
        return self.istek("tools/list").get("tools", [])

    def cagir(self, ad, args=None, zaman=1800):
        r = self.istek("tools/call", {"name": ad, "arguments": args or {}}, zaman)
        metin = "\n".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
        if r.get("isError"):
            raise RuntimeError(f"{ad} {json.dumps(args, ensure_ascii=False)[:300]} → {metin[:800]}")
        try:
            return json.loads(metin)
        except (json.JSONDecodeError, TypeError):
            return metin

    def kapat(self):
        try:
            self.p.stdin.close()
            self.p.wait(10)
        except Exception:
            self.p.kill()


if __name__ == "__main__":
    m = MCP(sys.argv[1:])
    print("sunucu:", m.sunucu)
    for a in m.araclar():
        print(f"- {a['name']}: {a.get('description', '')[:160]}")
    m.kapat()
