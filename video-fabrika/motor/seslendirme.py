# -*- coding: utf-8 -*-
"""Seslendirme (dış ses) + kelime zamanları → kelime kelime altyazı.

Sağlayıcılar (plan: "seslendirme": {"saglayici": "...", ...})
  • elevenlabs : ElevenLabs API (asıl kullanım). Anahtar: panel › Ayarlar › Bağlantılar (Windows Kimlik Bilgisi Yöneticisi) ya da ELEVENLABS_API_KEY.
                 "ses_id" (voice id) YA DA "ses_adi" (ElevenLabs'teki ad; kitaplıktan bulunur, önbelleğe yazılır),
                 YA DA "profil": "anlatici" | "<ses adı>" + "marka": "<kod>" → marka.json › ses_profili (CapCut'tan ölçülen sesler)
                 "model" (varsayılan eleven_multilingual_v2), "ayar": {stability, similarity_boost, style, speed}
                 /with-timestamps uç noktası harf zamanlarını verir → kelime zamanlarına çevrilir.
  • edge       : Microsoft Edge TTS (ücretsiz, deneme/taslak için) — pip install edge-tts.
                 "ses": tr-TR-AhmetNeural | tr-TR-EmelNeural, "hiz": "+8%"
  • dosya      : hazır kayıt: "dosya": "ses.wav", isteğe bağlı "kelimeler": [[t0,t1,"kelime"], ...]

Her cümle ayrı üretilir (konsept cümleleri kurgu bölümlerine oturtur); sonuç önbelleğe alınır:
  <kurgu>/seslendirme/<özet>.mp3 + .json  (metin+ayar değişmedikçe API'ye tekrar gidilmez = kredi harcanmaz)
"""
import asyncio
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

from .temel import KOK, ffprobe

ELEVEN_URL = "https://api.elevenlabs.io/v1/text-to-speech/{ses}/with-timestamps?output_format=mp3_44100_128"


def _ozet(*parcalar):
    return hashlib.md5(json.dumps(parcalar, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def sure_olc(yol):
    p = subprocess.run([ffprobe(), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", yol],
                       capture_output=True, text=True)
    return float(p.stdout.strip() or 0)


def harften_kelime(karakterler, baslar, bitisler):
    """ElevenLabs hizalaması (harf harf) → [[t0, t1, kelime]]"""
    out, kel, t0, t1 = [], "", None, None
    for c, a, b in zip(karakterler, baslar, bitisler):
        if c.isspace():
            if kel:
                out.append([round(t0, 3), round(t1, 3), kel])
            kel, t0 = "", None
            continue
        if t0 is None:
            t0 = a
        kel += c
        t1 = b
    if kel:
        out.append([round(t0, 3), round(t1, 3), kel])
    return out


def _kayitli(ad):
    """Ortam değişkeni ya da Windows Kimlik Bilgisi Yöneticisi (fabrika/anahtar.py; panel › Ayarlar › Bağlantılar)."""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(KOK), "fabrika"))
        import anahtar
        return anahtar.oku(ad)
    except Exception:
        return os.environ.get({"elevenlabs": "ELEVENLABS_API_KEY", "elevenlabs_ses": "ELEVENLABS_VOICE_ID"}[ad])


SES_ONBELLEK = os.path.join(os.path.expanduser("~"), ".videofabrika", "eleven_sesler.json")


def _ad_esit(a, b):
    a, b = a.strip().lower(), b.strip().lower()
    return a == b or a.split(" - ")[0].strip() == b.split(" - ")[0].strip()


def ses_bul(ad, anahtar=None):
    """ElevenLabs ses ADI ('Feronia - Energetic, Enthusiastic') → voice_id. Önce kullanıcının ses kitaplığı (v2 arama),
    bulunca ~/.videofabrika/eleven_sesler.json'a yazar (bir daha sorulmaz). Kitaplıkta yoksa açıklayıcı hata."""
    try:
        onb = json.load(open(SES_ONBELLEK, encoding="utf-8"))
    except Exception:
        onb = {}
    if ad in onb:
        return onb[ad]
    anahtar = anahtar or _kayitli("elevenlabs")
    if not anahtar:
        raise RuntimeError("ElevenLabs anahtarı yok: panel › Ayarlar › Bağlantılar")
    import urllib.parse
    bulunan = None
    for url in (f"https://api.elevenlabs.io/v2/voices?page_size=100&search={urllib.parse.quote(ad.split(' - ')[0])}",
                "https://api.elevenlabs.io/v1/voices"):
        try:
            req = urllib.request.Request(url, headers={"xi-api-key": anahtar, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                sesler = json.loads(r.read().decode("utf-8")).get("voices", [])
        except Exception:
            continue
        bulunan = next((v["voice_id"] for v in sesler if _ad_esit(v.get("name", ""), ad)), None)
        if bulunan:
            break
    if not bulunan:
        raise RuntimeError(f"'{ad}' sesi ElevenLabs kitaplığında yok: elevenlabs.io › Voices › Voice Library'den "
                           "'Add to my voices' ile ekle (ya da seslendirmede ses_id ver)")
    onb[ad] = bulunan
    os.makedirs(os.path.dirname(SES_ONBELLEK), exist_ok=True)
    json.dump(onb, open(SES_ONBELLEK, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return bulunan


def profil_coz(ayar):
    """"profil": "anlatici" | "<ses adı ya da adın ilk kısmı>" + "marka": "<kod|marka.json>" → markanın ses_profili'nden
    ses_adi / model / ayar doldurulur (ayarda açıkça yazan kazanır)."""
    p = ayar.get("profil")
    if not p or not ayar.get("marka"):
        return ayar
    m = ayar["marka"]
    yol = m if str(m).endswith(".json") else os.path.join(os.path.dirname(KOK), m, "marka.json")
    sp = (json.load(open(yol, encoding="utf-8")).get("ses_profili") or {})
    aday = sp.get("anlatici") if p == "anlatici" else next(
        (k for k in (sp.get("karakterler") or []) + [sp.get("anlatici") or {}] if k.get("ses_adi") and _ad_esit(k["ses_adi"], p)), None)
    if not aday:
        raise RuntimeError(f"markanın ses_profili'nde '{p}' yok — kullanıcıya sor")
    out = {"ses_adi": aday.get("ses_adi"), "model": aday.get("model"), "ayar": aday.get("ayar")}
    out = {k: v for k, v in out.items() if v}
    out.update({k: v for k, v in ayar.items() if k not in ("profil",)})
    return out


def _elevenlabs(metin, ayar, cikti):
    ayar = profil_coz(ayar)
    anahtar, varsayilan_ses = _kayitli("elevenlabs"), _kayitli("elevenlabs_ses")
    if not anahtar:
        raise RuntimeError("ElevenLabs anahtarı yok: panel › Ayarlar › Bağlantılar (ya da ELEVENLABS_API_KEY ortam değişkeni)")
    ses = ayar.get("ses_id") or (ses_bul(ayar["ses_adi"], anahtar) if ayar.get("ses_adi") else None) or varsayilan_ses
    if not ses:
        raise RuntimeError("seslendirme.ses_id ya da ses_adi gerekli (ElevenLabs sesi; markanın ses_profili'nde olabilir)")
    vs = dict(ayar.get("ayar") or {"stability": 0.45, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True})
    modeller = [ayar.get("model") or "eleven_multilingual_v2"]
    if modeller[0] != "eleven_multilingual_v2":
        modeller.append("eleven_multilingual_v2")  # zaman damgası/ayar desteklenmezse yedek
    d, son_hata = None, None
    for model in modeller:
        govde = {"text": metin, "model_id": model, "voice_settings": vs}
        if ayar.get("dil"):
            govde["language_code"] = ayar["dil"]
        req = urllib.request.Request(ELEVEN_URL.format(ses=ses), data=json.dumps(govde).encode("utf-8"), method="POST",
                                     headers={"xi-api-key": anahtar, "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.loads(r.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            son_hata = f"HTTP {e.code}"
            if e.code not in (400, 422):
                raise RuntimeError(f"ElevenLabs reddetti ({son_hata})") from None
    if d is None:
        raise RuntimeError(f"ElevenLabs reddetti ({son_hata})")
    with open(cikti, "wb") as fh:
        fh.write(base64.b64decode(d["audio_base64"]))
    al = d.get("normalized_alignment") or d.get("alignment") or {}
    return harften_kelime(al.get("characters", []), al.get("character_start_times_seconds", []),
                          al.get("character_end_times_seconds", []))


def _edge(metin, ayar, cikti):
    import edge_tts

    async def calis():
        c = edge_tts.Communicate(metin, ayar.get("ses", "tr-TR-AhmetNeural"), rate=ayar.get("hiz", "+0%"),
                                 pitch=ayar.get("perde", "+0Hz"), boundary="WordBoundary")
        kel = []
        with open(cikti, "wb") as fh:
            async for p in c.stream():
                if p["type"] == "audio":
                    fh.write(p["data"])
                elif p["type"] == "WordBoundary":
                    a = p["offset"] / 1e7
                    kel.append([round(a, 3), round(a + p["duration"] / 1e7, 3), p["text"]])
        return kel

    return asyncio.run(calis())


SAGLAYICILAR = {"elevenlabs": _elevenlabs, "edge": _edge}


def cumle_uret(metin, ayar, klasor):
    """Tek cümle → {"dosya", "sure", "kelimeler":[[t0,t1,w]]} (önbellekli)."""
    s = ayar.get("saglayici", "elevenlabs")
    if s == "dosya":
        raise ValueError("'dosya' sağlayıcısında cümleler üretilmez; tek kayıt kullanılır")
    os.makedirs(klasor, exist_ok=True)
    ayar = profil_coz(ayar)
    anahtar = _ozet(s, metin, {k: v for k, v in ayar.items() if k not in ("cumleler",)})
    yol = os.path.join(klasor, f"{anahtar}.mp3")
    meta = yol + ".json"
    if os.path.exists(yol) and os.path.exists(meta):
        return json.load(open(meta, encoding="utf-8"))
    kel = SAGLAYICILAR[s](metin, ayar, yol)
    d = {"dosya": yol, "metin": metin, "sure": round(sure_olc(yol), 3), "kelimeler": kel, "saglayici": s}
    json.dump(d, open(meta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return d


def tahmini_sure(metin, hiz_kelime_sn=2.6):
    """Seslendirme yokken / sağlayıcıya gitmeden önce: Türkçe ortalama ~2,6 kelime/sn."""
    return max(0.8, len(metin.split()) / hiz_kelime_sn + 0.25)


def kelime_parcala(metin, t0, t1):
    """Zaman bilgisi yoksa kelimeleri harf sayısına göre [t0,t1] aralığına dağıt."""
    ks = metin.split()
    if not ks:
        return []
    agirlik = [len(re.sub(r"\W", "", k)) + 2 for k in ks]
    top = sum(agirlik)
    out, t = [], t0
    for k, a in zip(ks, agirlik):
        d = (t1 - t0) * a / top
        out.append([round(t, 3), round(t + d, 3), k])
        t += d
    return out
