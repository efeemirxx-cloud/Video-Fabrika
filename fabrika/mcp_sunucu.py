#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Video Fabrika MCP sunucusu — marka hafızasını bütün ajanlara açar (Claude Code/Desktop, Codex, Antigravity, yerel ajanlar).

  python fabrika/mcp_sunucu.py                 stdio (Claude Code, Claude Desktop, Codex, Antigravity)
  python fabrika/mcp_sunucu.py --yaz          güvenilen yerel stdio bağlantısında yazma araçları
  python fabrika/mcp_sunucu.py --http 8765     salt-okuma HTTP, VF_MCP_HTTP_TOKEN ile Bearer kimliği
"""
import argparse
import json
import os
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402

import bilgi_agaci as B  # noqa: E402
import hafiza as H  # noqa: E402
from guvenlik import cli_utf8, maskele

OKUMA = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
EKLEME = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
DEGISTIRME = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False)

TALIMAT = """Video Fabrika marka hafızası: Örnek Diş Kliniği, Örnek Kasap (Örnek Kasap), Örnek Lokanta ve
eklenecek markaların TEK doğruluk kaynağı (fontlar, renkler, logolar, ton, kurallar, mevzuat, öğrenilenler, ilham analizleri).
0) Kullanıcı serbest bir istek yazdığında ("Örnek Klinik için animasyon oluşturacağım") önce `istek_coz` çağır: marka, bölüm
   (tasarım/video/animasyon) ve markanın tam özeti + bilgi ağacı gelir. Kullanıcıya markayı yeniden anlattırma.
   Ağaçtaki her yaprağı `dugum_oku` ile aç (ör. "hafiza/stil.md#Animasyon", "marka.json#renkler").
1) Bir marka için tasarım / video / animasyon / metin işine başlamadan önce `marka_ozeti` çağır ve yazanı uygula.
   Fontu, rengi, tarzı hafızadan al; hafızada yoksa kullanıcıya sor, TAHMİN ETME. Bir markanın tarzını başka markaya uygulama.
2) Kullanıcı yeni bir bilgi ya da karar verdiğinde hemen kaydet: kesin bilgi → `marka_alani_guncelle` (kaynağıyla),
   kural/karar → `kural_ekle`, gözlem → `ogrenilen_ekle`, uzun inceleme (Instagram, Search Console, mevzuat) → `analiz_kaydet`.
   Kaynağı "onay bekliyor" olan bilgiyi (⚠ Onay bekleyenler) kullanmadan önce kullanıcıya sor.
3) İlham klasöründe analiz edilmemiş dosya varsa incele, `ilham_analizi_kaydet` ile yaz, ortak bulguyu stil.md'ye işle.
Her değişikliğin eski sürümü saklanır; kullanıcı hepsini panelden okuyup düzenler. 'kim' alanına kendi adını yaz
(ör. "Claude Code", "Codex", "Antigravity")."""

def _http_port(argv):
    for i, a in enumerate(argv):
        if a.startswith("--http="):
            return a.partition("=")[2]
        if a == "--http":
            return argv[i + 1] if i + 1 < len(argv) else ""
    return None


class _YerelJeton:
    def __init__(self, beklenen, kaynak):
        self.beklenen = beklenen
        self.kaynak = kaynak

    async def verify_token(self, token):
        if self.beklenen and secrets.compare_digest(token.encode("utf-8"), self.beklenen.encode("utf-8")):
            return AccessToken(token=token, client_id="yerel", scopes=["hafiza:oku"], resource=self.kaynak)
        return None


_HTTP = _http_port(sys.argv[1:])
_HTTP_JETON = os.environ.get("VF_MCP_HTTP_TOKEN", "") if _HTTP is not None else ""
_HTTP_KOK = f"http://127.0.0.1:{_HTTP}" if _HTTP and _HTTP.isascii() and _HTTP.isdigit() and len(_HTTP) <= 5 and 0 < int(_HTTP) < 65536 else None
_HTTP_URL = f"{_HTTP_KOK}/mcp" if _HTTP_KOK else None
sunucu = MCPServer(
    name="video-fabrika", title="Video Fabrika — marka hafızası", instructions=TALIMAT, version="0.2.0",
    auth=AuthSettings(issuer_url=_HTTP_KOK, resource_server_url=_HTTP_URL, required_scopes=["hafiza:oku"], validate_token_resource=True) if _HTTP_KOK else None,
    token_verifier=_YerelJeton(_HTTP_JETON, _HTTP_URL) if _HTTP_URL else None,
)


def _yazma_araci(annotations):
    # HTTP ve varsayılan stdio yalnız okuma. Yazma, güvenilen yerel stdio başlatıcısının seçimi.
    if _HTTP is None and ("--yaz" in sys.argv or os.environ.get("VF_MCP_YAZ") == "1"):
        return sunucu.tool(annotations=annotations)
    return lambda fn: fn


def _hata(e):
    return maskele(f"HATA: {e}")


@sunucu.tool(annotations=OKUMA)
def marka_listesi() -> str:
    """Hafızadaki markalar: kod, ad, şehir, sektör. Marka kodunu diğer araçlarda kullan."""
    return json.dumps(H.markalar(), ensure_ascii=False, indent=1)


@sunucu.tool(annotations=OKUMA)
def istek_coz(istek: str) -> str:
    """Kullanıcının serbest isteğini çöz (panelin istek kutusu): hangi marka (takma adlarla: "örnek klinik", "örnek kasap",
    "lokanta"…), hangi bölüm (tasarim | video | animasyon | ilham | hafiza), iş türü (uretim, duzenleme, arastirma, analiz),
    panel yönlendirmesi ("ornekklinik/animasyon") ve marka bulunduysa markanın TAM özeti + bilgi ağacı dizini.
    'eksik' doluysa 'sorulacak' alanındaki soruyu kullanıcıya sor."""
    try:
        r = B.istek_coz(istek)
        ozet, agac = r.pop("ozet", ""), r.pop("bilgi_agaci", "")
        parcalar = [json.dumps(r, ensure_ascii=False, indent=1)]
        if agac:
            parcalar.append("## Bilgi ağacı (yaprakları dugum_oku ile aç)\n" + agac)
        if ozet:
            parcalar.append(ozet)
        return "\n\n".join(parcalar)
    except H.HafizaHatasi as e:
        return _hata(e)


@sunucu.tool(annotations=OKUMA)
def bilgi_agaci(marka: str, bicim: str = "metin", derinlik: int = 3) -> str:
    """Markanın bütün bilgisi ağaç olarak: kimlik, kesin bilgiler (font, renk, iletişim, anlatım), stil (genel/tasarım/video/
    animasyon), ton, kurallar, öğrenilenler, analizler, varlıklar (logo, font, görsel, çekim, müzik), ilham, geçmiş işler,
    onay bekleyenler. Her düğümün [yol]'u `dugum_oku` ile açılır. bicim: metin | json."""
    try:
        if bicim == "json":
            return json.dumps(B.bilgi_agaci(marka), ensure_ascii=False, indent=1)
        return B.agac_metni(marka, derinlik=derinlik)
    except H.HafizaHatasi as e:
        return _hata(e)


@sunucu.tool(annotations=OKUMA)
def dugum_oku(marka: str, yol: str) -> str:
    """Bilgi ağacındaki bir yaprağı aç. yol örnekleri: 'hafiza/stil.md#Video', 'hafiza/kurallar.md', 'marka.json#renkler',
    'marka.json#anlatim.yasak', 'marka.json#iletisim', 'gorseller/gorseller.json', 'ilham/animasyon' (klasör listesi).
    Görüntü/video dosyası için yolu ve varsa analizini döndürür."""
    try:
        return B.dugum_oku(marka, yol)
    except H.HafizaHatasi as e:
        return _hata(e)


@sunucu.tool(annotations=OKUMA)
def marka_ozeti(marka: str) -> str:
    """Bir marka için iş yapmadan ÖNCE okunacak tek sayfa: fontlar, renkler, logolar, iletişim (kaynaklarıyla), onay bekleyenler,
    kurallar, stil (tasarım/video/animasyon), ton, son öğrenilenler, ilham ve analizler, ortak kurallar.
    marka: marka kodu (ornekklinik, ornekkasap, orneklokanta) ya da adının başı."""
    try:
        return H.ozet(marka)
    except H.HafizaHatasi as e:
        return _hata(e)


@sunucu.tool(annotations=OKUMA)
def hafiza_oku(marka: str, dosya: str) -> str:
    """Hafıza dosyasını tam oku. marka: marka kodu ya da 'ortak'. dosya: kimlik | stil | ton | kurallar | ogrenilenler |
    marka.json | analizler/<dosya adı>."""
    try:
        return H.oku(marka, dosya)
    except H.HafizaHatasi as e:
        return _hata(e)


@_yazma_araci(EKLEME)
def ogrenilen_ekle(marka: str, metin: str, kaynak: str, kim: str, konu: str = "Genel") -> str:
    """Öğrenme günlüğüne tarihli kayıt ekle (marka ya da 'ortak'). kaynak: bilginin nereden geldiği (kullanıcı, Instagram
    gönderisi, site, ölçüm…). kim: kaydı yazan ajan. konu: ogrenilenler.md'deki bölüm (Genel, Video, Tasarım, Animasyon…)."""
    try:
        return "kaydedildi: " + H.ogrenilen_ekle(marka, metin, kaynak, kim, konu)
    except H.HafizaHatasi as e:
        return _hata(e)


@_yazma_araci(EKLEME)
def kural_ekle(marka: str, metin: str, kim: str, kaynak: str = "kullanıcı") -> str:
    """Kesin kural ya da kullanıcı kararı ekle (kurallar.md › Kullanıcı kararları). marka: kod ya da 'ortak'.
    Kullanıcının 'bundan sonra hep…', 'şunu asla…' gibi her kararı buraya."""
    try:
        return "kaydedildi: " + H.kural_ekle(marka, metin, kaynak, kim)
    except H.HafizaHatasi as e:
        return _hata(e)


@_yazma_araci(DEGISTIRME)
def marka_alani_guncelle(marka: str, alan: str, deger: str, kaynak: str, kim: str) -> str:
    """marka.json'da kesin bilgi güncelle (eski sürüm saklanır, kaynak _kaynaklar'a yazılır).
    alan: noktalı yol, ör. 'renkler.ana', 'telefon', 'yazi.baslik.aile', 'saatler'. deger: metin ya da JSON
    (ör. '["Bozon Black"]'). kaynak: 'kullanıcı' / 'site' / 'onay bekliyor: …'."""
    try:
        return "güncellendi: " + H.alan_guncelle(marka, alan, deger, kaynak, kim)
    except (H.HafizaHatasi, ValueError) as e:
        return _hata(e)


@_yazma_araci(DEGISTIRME)
def kaynak_isaretle(marka: str, alan: str, kaynak: str, kim: str) -> str:
    """Değeri değiştirmeden bir marka.json alanının kaynağını/durumunu yaz. Kullanıcı bir bilgiyi onayladığında
    kaynak='kullanıcı onayladı'; şüpheli bilgi için 'onay bekliyor: …'."""
    try:
        return "işaretlendi: " + H.kaynak_isaretle(marka, alan, kaynak, kim)
    except H.HafizaHatasi as e:
        return _hata(e)


@_yazma_araci(DEGISTIRME)
def hafiza_bolum_yaz(marka: str, dosya: str, baslik: str, icerik: str, kim: str) -> str:
    """Markdown hafıza dosyasında '## baslik' bölümünün içeriğini değiştir (yoksa ekler; eski sürüm saklanır).
    Ör. stil.md › Video bölümüne Instagram analizinden çıkan video tarzını yaz. dosya: stil | ton | kimlik | kurallar."""
    try:
        return "yazıldı: " + H.bolum_yaz(marka, dosya, baslik, icerik, kim)
    except H.HafizaHatasi as e:
        return _hata(e)


@_yazma_araci(EKLEME)
def analiz_kaydet(marka: str, baslik: str, icerik: str, kim: str, tur: str = "genel") -> str:
    """Uzun bir incelemeyi tarihli rapor olarak kaydet (hafiza/analizler/). tur: instagram | search-console | trend | mevzuat |
    rakip | ilham | genel. Rapordan çıkan kalıcı sonuçları ayrıca stil/kural/öğrenilen olarak yaz."""
    try:
        return "kaydedildi: " + H.analiz_kaydet(marka, baslik, icerik, tur, kim)
    except H.HafizaHatasi as e:
        return _hata(e)


@sunucu.tool(annotations=OKUMA)
def ilham_listesi(marka: str, tur: str = "") -> str:
    """Kullanıcının ilham klasörüne bıraktığı örnekler (tur: tasarim | video | animasyon; boş = hepsi), analiz edildi mi.
    Dosya yolları marka klasörüne göredir."""
    try:
        return json.dumps(H.ilham(marka, tur or None), ensure_ascii=False, indent=1)
    except H.HafizaHatasi as e:
        return _hata(e)


@_yazma_araci(EKLEME)
def ilham_analizi_kaydet(marka: str, dosya: str, icerik: str, kim: str) -> str:
    """Bir ilham dosyasının analizini yanına <dosya>.analiz.md olarak yaz (renk, font, yerleşim, kurgu temposu, geçişler,
    yazı animasyonu, ne iyi çalışıyor). dosya: ilham_listesi'ndeki yol."""
    try:
        return "kaydedildi: " + H.ilham_analizi_kaydet(marka, dosya, icerik, kim)
    except H.HafizaHatasi as e:
        return _hata(e)


@sunucu.tool(annotations=OKUMA)
def hafiza_ara(sorgu: str, marka: str = "") -> str:
    """Hafızada ara (marka.json, md dosyaları, analizler, ilham analizleri). marka boşsa hepsinde + ortakta."""
    try:
        r = H.ara(sorgu, marka or None)
        return "\n".join(f"{d}:{n}: {s}" for d, n, s in r[:200]) or "sonuç yok"
    except H.HafizaHatasi as e:
        return _hata(e)


@sunucu.tool(annotations=OKUMA)
def medya_ara(marka: str, sorgu: str, n: int = 8, tur: str = "", dikey: bool = False) -> str:
    """Markanın medya bankasında anlamla ara (çekimler, görseller, stok, Flow klipleri, kurgularda kullanılan dış
    klasörler). Türkçe sorgu yerelde İngilizceye çevrilir; İngilizce sorgu daha isabetlidir. Videoda sahne aralığı
    (bas–son sn), netlik, yüz sayısı ve sahnedeki konuşma döner. tur: "video" | "gorsel"; dikey: yalnız dikey malzeme.
    Kurguya malzeme seçerken dosya adına bakmak yerine bunu kullan. Dizin yoksa: python fabrika/fabrika.py medya dizinle <marka>."""
    try:
        import medya as MD
        r = MD.ara(marka, sorgu, n, tur or None, dikey, onbellek_yaz=False)
        return json.dumps(r, ensure_ascii=False)
    except Exception as e:
        return _hata(e)


@sunucu.tool(annotations=OKUMA)
def konusma_dok(dosya: str) -> str:
    """Ses/video dosyasındaki konuşmayı yerel Whisper ile kelime kelime zaman damgalı dök (Türkçe). Seslendirme kontrolü,
    çekimdeki sözü bulma, altyazı üretme için. Önbellekli; kaynak dosyaya dokunmaz."""
    try:
        import konusma as KN
        k = KN.dok(KN.medya_yolu(dosya), onbellek_yaz=False)
        return json.dumps({"metin": " ".join(w["k"] for w in k), "kelimeler": k}, ensure_ascii=False)
    except Exception as e:
        return _hata(e)


@_yazma_araci(EKLEME)
def marka_olustur(kod: str, ad: str) -> str:
    """Yeni marka klasörü + hafıza iskeleti (marka.json, hafiza/, fontlar/, ilham/). Sonra web sitesi / Instagram / kullanıcıdan
    bilgileri doldur; fontu kullanıcıya sor."""
    try:
        return "oluşturuldu: " + H.marka_olustur(kod, ad)
    except H.HafizaHatasi as e:
        return _hata(e)


def main():
    cli_utf8()
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--http", type=int, help="streamable HTTP portu (varsayılan: stdio)")
    p.add_argument("--yaz", action="store_true", help="güvenilen yerel stdio istemcisine yazma araçlarını aç")
    a = p.parse_args()
    if a.yaz and a.http is not None:
        p.error("HTTP taşıması yalnız okuma")
    if a.http is not None:
        if not _HTTP_URL or len(_HTTP_JETON) < 24:
            p.error("HTTP için geçerli bir port ve en az 24 karakterlik VF_MCP_HTTP_TOKEN gerekli")
        sunucu.run("streamable-http", host="127.0.0.1", port=a.http)
    else:
        sunucu.run("stdio")


if __name__ == "__main__":
    main()
