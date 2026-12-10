# Ajanları marka hafızasına bağlama

Hepsi aynı sunucuyu kullanır: `fabrika/mcp_sunucu.py` (MCP, sunucu adı `video-fabrika`, 16 araç).
Bağlanan ajan ilk iş olarak `istek_coz` / `marka_ozeti` çağırır; talimatlar sunucunun kendisinde (initialize → instructions).

| Ajan | Nereye | Durum |
|---|---|---|
| Claude Code (bu klasörde) | `<proje klasörü>\.mcp.json` | hazır (ilk açılışta Claude Code onay sorar) |
| Claude Desktop | `%APPDATA%\Claude\claude_desktop_config.json` | eklenmedi — kullanıcı onayı bekliyor |
| Codex | `%USERPROFILE%\.codex\config.toml` | eklenmedi — kullanıcı onayı bekliyor |
| Antigravity | `%USERPROFILE%\.gemini\antigravity\mcp_config.json` | eklenmedi — kullanıcı onayı bekliyor |
| Panel, HTTP isteyen ajanlar | `python fabrika/mcp_sunucu.py --http 8765` → `http://127.0.0.1:8765/mcp` | salt okuma, `VF_MCP_HTTP_TOKEN` ile Bearer kimlik doğrulaması |
| MCP'siz ajan (Hermes, betikler) | `python fabrika/fabrika.py …` | hazır |

## Panel sohbetinde Claude (Claude Desktop'un motoru)
Ayar gerekmez: `fabrika/ajan_kopru.py` Claude Desktop'un paketlediği Claude Code'u bulur ve kullanıcının Claude oturumuyla
proje kökünde çalıştırır (`.mcp.json` ile marka hafızası bağlı). Deneme:
```
python fabrika/ajan_kopru.py "Güler yüz için broşür tasarlayacağım, nelere dikkat etmeliyim?"
python fabrika/ajan_kopru.py "devam" --oturum <önceki çıktıdaki oturum kimliği>
```
Kullanım Claude aboneliğinin sınırından düşer.

## Claude Desktop
`claude_desktop_config.json` içindeki `"mcpServers"` nesnesine ekle (dosyadaki diğer sunuculara dokunma), sonra uygulamayı
tamamen kapatıp aç:
```json
"video-fabrika": {
  "command": "<kullanıcı klasörü>\\AppData\\Local\\Microsoft\\WindowsApps\\PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0\\python.exe",
  "args": ["<proje klasörü>\\fabrika\\mcp_sunucu.py"],
  "env": { "PYTHONIOENCODING": "utf-8" }
}
```

## Codex (CLI / IDE)
`~/.codex/config.toml` sonuna:
```toml
[mcp_servers.video-fabrika]
command = "python"
args = ["<proje klasörü>/fabrika/mcp_sunucu.py"]
env = { PYTHONIOENCODING = "utf-8" }
```
Codex bu klasörde açıldığında `AGENTS.md`'yi de okur.

## Antigravity
`~/.gemini/antigravity/mcp_config.json` içindeki `"mcpServers"` nesnesine (Antigravity › MCP Servers › Manage › View raw config):
```json
"video-fabrika": {
  "command": "python",
  "args": ["<proje klasörü>/fabrika/mcp_sunucu.py"],
  "env": { "PYTHONIOENCODING": "utf-8" }
}
```

## Proxy API modelleri (ChatGPT/Codex vb.) ve yerel modeller (Hermes, Ollama)
- MCP destekleyen istemci: yukarıdaki stdio tanımı ya da HTTP adresi.
- MCP desteklemeyen: panel (Aşama 1) modelin araç çağrılarını MCP sunucusuna yönlendirir; o zamana kadar
  `fabrika.py istek "…"` çıktısını modelin bağlamına koy.

## Doğrulama
```
python fabrika/fabrika.py istek "Güler yüz için animasyon oluşturacağım"
```
→ `marka: Örnek Klinik … · bölüm: animasyon · yönlendir: ornekklinik/animasyon` ve bilgi ağacı.
