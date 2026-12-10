"""Altyazıyı konuşmaya oturtma — kurgu.json'daki altyazı parçalarının zamanlarını sesten bulur.

Animasyonda diyalog çoğunlukla Flow/Veo klibinin kendi sesindedir; seslendirmede (ElevenLabs) kelime zamanları zaten gelir.
İki kullanım:
  • replikler ZAMANSIZ ("parcalar": ["Usta!", "bize *köfte* …", …]) → sıraya göre konuşmaya tam yerleştirir
    (kullanıcının 1116 animasyonunda 12 parçanın 11'i ±0.25 sn içinde),
  • zamanlar KABA ([[t0,t1,metin], …]) → her parçayı yalnız ±0.5 sn içindeki konuşma başına oturtur, gerisine dokunmaz.
ÖNCE yerel Whisper (fabrika/konusma.py, GPU) konuşmayı kelime kelime döker ve her repliği söylendiği kelimelere oturtur
(yöntem "kelime"); döküm altyazının yarısını tutmazsa ya da model yoksa aşağıdaki enerji yöntemine düşer.
Söylenenle uyuşmayan replik not olarak raporlanır (yanlış yazılmış altyazı).
Bu araç kurgudaki konuşma katmanını yeniden kurar (seslendirme + sesi açık klipler; kalite_ek.ses_katmanlari), konuşma
bölümlerini bulur ve parçaları metin uzunluğuna göre bu bölümlere dağıtır:
  • her konuşma bölümünün başında bir parça başlar (kalite kapısı ±0.25 sn ister),
  • bir parça iki konuşma bölümü arasındaki boşluğa düşmez,
  • parça süreleri markanın CapCut ölçüsüne (marka.json › animasyon_altyazi.parca_sn) çekilir; sığmayanı raporlar.

    python fabrika/altyazi_zamanla.py <kurgu.json> [--yaz] [--katman N]
    python fabrika/fabrika.py altyazi-zamanla <kurgu.json> [--yaz]

--yaz yoksa yalnız önerir (kurgu değişmez). --yaz eski kurguyu <klasör>/.gecmis/ altına saklar.
"""
import datetime as dt
import json
import os
import shutil
import uuid
from guvenlik import dosya_kilidi, json_yaz
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

YAKALA = 0.6   # parça sınırı, konuşma bölümü başına bu kadar (parça payı cinsinden) yakınsa oraya çekilir
SON_TUT = 0.12  # konuşma bittikten sonra yazının ekranda kalma payı (sn)


def _agirlik(metin):
    return max(4, len(metin.replace("*", "").strip()))


def konusma_ayir(x, sr=48000, adim=0.02):
    """konuşma sesinden konuşma bölümleri [(a,b)]: konuşma bandı (300–3400 Hz) enerjisi + hece ritmi (dalgalanma).
    Veo/Flow kliplerindeki ortam sesi ve tek düze fon müziği enerjili ama dalgalanmasız olduğu için elenir."""
    import numpy as np

    x = np.asarray(x, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(0)
    h = int(sr * adim)
    w = 2 * h
    n = max(0, (len(x) - w) // h)
    if n < 10:
        return []
    pen = np.hanning(w)
    idx = np.arange(w)[None, :] + h * np.arange(n)[:, None]
    S = np.abs(np.fft.rfft(x[idx] * pen, axis=1)) ** 2
    f = np.fft.rfftfreq(w, 1 / sr)
    bant = S[:, (f >= 300) & (f <= 3400)].sum(1)
    tum = S[:, f >= 60].sum(1) + 1e-12
    e = 10 * np.log10(bant + 1e-12)
    oran = bant / tum
    taban = np.percentile(e, 10)
    tepe = np.percentile(e, 99)
    k = 15  # 0.3 sn
    pad = np.pad(e, (k // 2, k - 1 - k // 2), mode="edge")
    oynak = np.lib.stride_tricks.sliding_window_view(pad, k).std(1)
    aktif = (e > max(taban + 10, tepe - 32)) & (oynak > 3.0) & (oran > 0.35)
    # 0.25 sn'den kısa boşlukları kapat, 0.15 sn'den kısa parçaları at
    bol, bas = [], None
    for i, a in enumerate(np.append(aktif, False)):
        if a and bas is None:
            bas = i
        elif not a and bas is not None:
            bol.append([bas * adim, i * adim + adim])
            bas = None
    out = []
    for b in bol:
        if out and b[0] - out[-1][1] < 0.25:
            out[-1][1] = b[1]
        else:
            out.append(b)
    return [(round(a, 2), round(b, 2)) for a, b in out if b - a >= 0.15]


def _zaman(u, bol, kum, bas_mi):
    """konuşma ekseni u (konuşmalar art arda dizilmiş, sn) → gerçek zaman; sınırdaki başlangıç sonraki bölüme, bitiş öncekine düşer"""
    for j, (a, _b) in enumerate(bol):
        u0, u1 = kum[j], kum[j + 1]
        icinde = (u0 - 1e-6 <= u < u1 - 1e-6) if bas_mi else (u0 + 1e-6 < u <= u1 + 1e-6)
        if icinde:
            return a + (u - u0)
    return bol[0][0] if u <= 1e-6 else bol[-1][1]


def _grupla(w, bol, onsel=None, sigma=1.0):
    """parçaları (ağırlık w) konuşma bölümlerine dinamik programlamayla eşle: her grup = ardışık parçalar ↔ ardışık bölümler.
    Bölüm atlanabilir (gürültü ya da altyazısız konuşma; süresiyle orantılı ceza). onsel: parçaların kaba başlangıçları
    (ajanın sahneye göre yazdığı zamanlar) — eşleme bunlardan uzaklaştıkça ceza artar. Dönen: [(p0, p1, j0, j1)]"""
    import math

    n, m = len(w), len(bol)
    dur = [b - a for a, b in bol]
    hiz = sum(w) / max(1e-6, sum(dur))  # karakter / sn
    INF = float("inf")
    for _tur in range(2):
        C = [[INF] * (m + 1) for _ in range(n + 1)]
        G = [[None] * (m + 1) for _ in range(n + 1)]
        C[0][0] = 0.0
        for i in range(n + 1):
            for j in range(m + 1):
                c = C[i][j]
                if c == INF:
                    continue
                atla = ((0.5 if onsel else 1.2) * dur[j] + 0.2) if j < m else INF
                if j < m and c + atla < C[i][j + 1]:  # bölümü atla
                    C[i][j + 1] = c + atla
                    G[i][j + 1] = ("atla", i, j)
                for i2 in range(i + 1, min(n, i + 6) + 1):
                    beklenen = sum(w[i:i2]) / hiz
                    for j2 in range(j + 1, min(m, j + 6) + 1):
                        gercek = bol[j2 - 1][1] - bol[j][0]
                        icbosluk = gercek - sum(dur[j:j2])
                        maliyet = (math.log(max(gercek - 0.5 * icbosluk, 0.05) / beklenen)) ** 2 * (i2 - i) + 0.15 * (j2 - j - 1)
                        if onsel:
                            maliyet += 0.8 * ((bol[j][0] - onsel[i]) / sigma) ** 2 + 0.4 * ((bol[j2 - 1][1] - onsel[i2]) / sigma) ** 2
                        if c + maliyet < C[i2][j2]:
                            C[i2][j2] = c + maliyet
                            G[i2][j2] = ("grup", i, j)
        if C[n][m] == INF:
            return None
        gruplar, i, j = [], n, m
        while i or j:
            tur, pi, pj = G[i][j]
            if tur == "grup":
                gruplar.append((pi, i, pj, j))
            i, j = pi, pj
        gruplar.reverse()
        kullan = sum(bol[g[3] - 1][1] - bol[g[2]][0] for g in gruplar)
        hiz = sum(w) / max(1e-6, kullan)
    return gruplar


def hizala(parcalar, bol, sp=None):
    """parcalar [[t0,t1,metin],…], bol [(a,b),…] → (yeni parçalar, notlar)"""
    sp = sp or {}
    notlar = []
    if not parcalar or not bol:
        return [list(p) for p in parcalar], ["konuşma bulunamadı; zamanlar değişmedi"]
    w = [_agirlik(p[2]) for p in parcalar]
    bas = [float(p[0]) for p in parcalar]
    # kaba zamanlar anlamlıysa (artan, sıfır değil) öncül olarak kullan
    onsel = None
    if len(bas) > 1 and all(b2 > b1 for b1, b2 in zip(bas, bas[1:])):
        onsel = bas + [float(parcalar[-1][1])]
    gruplar = _grupla(w, bol, onsel) if onsel else None
    if not gruplar:
        gruplar = _grupla(w, bol)
    if not gruplar:
        return [list(p) for p in parcalar], ["konuşma ile metin eşlenemedi; zamanlar değişmedi"]
    n = len(parcalar)
    yeni = [None] * n
    atlanan = set(range(len(bol))) - {j for g in gruplar for j in range(g[2], g[3])}
    for p0, p1, j0, j1 in gruplar:
        ic = bol[j0:j1]
        kum = [0.0]
        for a, b in ic:
            kum.append(kum[-1] + (b - a))
        T = kum[-1]
        W = float(sum(w[p0:p1]))
        sinir = [0.0]
        for x in w[p0:p1]:
            sinir.append(sinir[-1] + T * x / W)
        # grup içindeki konuşma aralarına parça sınırı çek
        for jj in range(1, len(ic)):
            k = min(range(1, len(sinir) - 1), key=lambda q: abs(sinir[q] - kum[jj]), default=None)
            if k is not None and sinir[k - 1] < kum[jj] < sinir[k + 1] and abs(sinir[k] - kum[jj]) <= YAKALA * T / (p1 - p0):
                sinir[k] = kum[jj]
        for q in range(p1 - p0):
            t0 = _zaman(sinir[q], ic, kum, True)
            t1 = _zaman(sinir[q + 1], ic, kum, False)
            yeni[p0 + q] = [round(t0, 2), round(t1, 2), parcalar[p0 + q][2]]
    for j in sorted(atlanan):
        a, b = bol[j]
        if b - a >= 0.6:
            notlar.append(f"{a:.2f}–{b:.2f} sn arası ses konuşma sayılmadı (metinde karşılığı yok; ortam sesi/şarkı olabilir) — bak")
    for i, p in enumerate(yeni):
        if i + 1 < n:
            p[1] = round(min(p[1] + SON_TUT, yeni[i + 1][0] - 0.02), 2)
        else:
            p[1] = round(p[1] + SON_TUT, 2)
    lo, hi = (sp.get("parca_sn") or [None, None])[:2]
    for i, p in enumerate(yeni):
        d = p[1] - p[0]
        if lo and d < lo:
            sinir_son = yeni[i + 1][0] - 0.02 if i + 1 < n else p[0] + lo
            p[1] = round(max(p[1], min(p[0] + lo, sinir_son)), 2)
            if p[1] - p[0] < lo - 0.05:
                notlar.append(f"parça {i + 1} ({p[2][:30]!r}) {p[1] - p[0]:.2f} sn: markanın alt sınırı {lo} sn, okunamayabilir")
        elif hi and d > hi + 0.3:
            notlar.append(f"parça {i + 1} ({p[2][:30]!r}) {d:.2f} sn: markada en uzun {hi} sn — metni ikiye böl")
    return yeni, notlar


def yakala(parcalar, bol, pencere=0.9, ara_doldur=True):
    """Kaba zamanları korur, her parçanın başını ±pencere içindeki konuşma başlangıcına (onset) oturtur (sıra bozulmadan,
    dinamik programlama); oturmayan parçalar (cümle ortası) iki oturan komşu arasında, konuşma süresinde metin uzunluğuyla
    yerleşir. Dönen: (yeni, oturan parça sayısı)"""
    n = len(parcalar)
    r = [float(p[0]) for p in parcalar]
    on = [a for a, _ in bol]
    m = len(on)
    INF = float("inf")
    C = [[INF] * (m + 1) for _ in range(n + 1)]
    G = [[None] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        C[0][j] = 0.0
    for i in range(1, n + 1):
        for j in range(m + 1):
            # parça i oturmaz (onset kullanmaz): ceza pencere * 0.75
            if C[i - 1][j] + 0.75 * pencere < C[i][j]:
                C[i][j] = C[i - 1][j] + 0.75 * pencere
                G[i][j] = (i - 1, j, None)
            if j > 0:
                d = abs(on[j - 1] - r[i - 1])
                if d <= pencere:
                    best = min(range(j), key=lambda q: C[i - 1][q])
                    if C[i - 1][best] + d < C[i][j]:
                        C[i][j] = C[i - 1][best] + d
                        G[i][j] = (i - 1, best, j - 1)
    j = min(range(m + 1), key=lambda q: C[n][q])
    otur = [None] * n
    i = n
    while i > 0:
        pi, pj, o = G[i][j]
        otur[i - 1] = o
        i, j = pi, pj
    bas = [on[o] if o is not None else None for o in otur]
    # oturmayanlar: komşu oturan başlangıçlar arasında, konuşma ekseninde metin uzunluğuyla
    kum_bol = bol
    def u_of(t):
        u = 0.0
        for a, b in kum_bol:
            if t >= b:
                u += b - a
            elif t > a:
                u += t - a
        return u
    def t_of(u):
        for a, b in kum_bol:
            if u <= b - a + 1e-9:
                return a + u
            u -= b - a
        return kum_bol[-1][1] if kum_bol else 0.0
    w = [_agirlik(p[2]) for p in parcalar]
    i = 0
    while i < n:
        if bas[i] is not None:
            i += 1
            continue
        k = i
        while k < n and bas[k] is None:
            k += 1
        sol = bas[i - 1] if i > 0 else None
        sag = bas[k] if k < n else None
        if sol is None or sag is None or not ara_doldur:
            for q in range(i, k):
                bas[q] = r[q]
        else:
            u0, u1 = u_of(sol), u_of(sag)
            W = float(sum(w[i - 1:k]))
            acc = sum(w[i - 1:i])
            for q in range(i, k):
                bas[q] = t_of(u0 + (u1 - u0) * acc / W)
                acc += w[q]
        i = k
    yeni = []
    for q in range(n):
        son = bas[q + 1] - 0.02 if q + 1 < n else float(parcalar[q][1])
        # konuşma biterse orada bitir (+pay)
        for a, b in bol:
            if a <= bas[q] < b and b + SON_TUT < son:
                son = b + SON_TUT
                break
        yeni.append([round(bas[q], 2), round(max(son, bas[q] + 0.3), 2), parcalar[q][2]])
    return yeni, sum(o is not None for o in otur)


def _kelimeler(ses, sr, marka, sonuc):
    """Konuşma katmanının Whisper dökümü (model yoksa enerji yöntemi)."""
    if "kelimeler" in sonuc:
        return sonuc["kelimeler"]
    kel = []
    try:
        import konusma as KN
        if KN.var_mi():
            ipucu = ", ".join(x for x in [marka.get("ad"), marka.get("kisa_ad")] + list(marka.get("takma_adlar") or []) if x)
            kel = KN.dok_dizi(ses, sr, ipucu=ipucu or None)
    except Exception as e:
        sonuc.setdefault("uyari", []).append(f"Whisper çalışmadı ({type(e).__name__}); enerji yöntemi")
    sonuc["kelimeler"] = kel
    return kel


def zamanla(kurgu_yolu, yaz=False, katman=None):
    import kalite_ek as KE

    kurgu_yolu = os.path.abspath(kurgu_yolu)
    with open(kurgu_yolu, encoding="utf-8") as f:
        onceki_json = f.read()
    kd = json.loads(onceki_json)
    taban = os.path.dirname(kurgu_yolu)
    sure = float(kd.get("sure") or max([float(k.get("son", 0)) for k in kd.get("klipler", [])] or [0]))
    ses, _ = KE.ses_katmanlari(kd, taban, sure)
    if ses is None:
        return {"degisti": False, "not": "kurguda konuşma yok (seslendirme ya da sesi açık klip)"}
    bol = konusma_ayir(ses, KE.SR)
    from motor.kompozit import marka_yukle
    marka = marka_yukle(kd.get("marka"), taban)
    sp = marka.get("animasyon_altyazi") or {}
    sonuc = {"konusma": bol, "katmanlar": []}
    for i, k in enumerate(kd.get("katmanlar", [])):
        if k.get("tip") != "altyazi" or not k.get("parcalar") or (katman is not None and i != katman):
            continue
        a0, a1 = float(k.get("bas", 0)), float(k.get("son", sure))
        ic = [(max(a, a0), min(b, a1)) for a, b in bol if b > a0 and a < a1]
        parcalar = [p if isinstance(p, list) else [None, None, p] for p in k["parcalar"]]
        zamansiz = any(p[0] is None for p in parcalar)
        kel = _kelimeler(ses, KE.SR, marka, sonuc)
        kel = [w for w in kel if w["b"] > a0 and w["a"] < a1]
        hz = None
        if kel:
            import konusma as KN
            hz, kapsama, ayr = KN.hizala_metin([p[2] for p in parcalar], kel, SON_TUT)
            if kapsama < 0.5:  # döküm altyazıyla uyuşmuyor (müzik, başka dil): enerji yöntemine düş
                sonuc.setdefault("uyari", []).append(f"konuşma dökümü altyazının %{int(kapsama*100)}'ini tuttu; enerji yöntemi kullanıldı")
                hz = None
        if hz is not None:
            # Whisper sırayı ve kelimeyi kesin bilir; kelime başları ~0.1–0.3 sn erken düşebilir → enerji başına ince ayar
            yeni, _ = yakala(hz, ic, float(os.environ.get("VF_KELIME_YAKALA", "0.5")), ara_doldur=False)
            notlar = [f"“{x['satir']}”: söylenenle {x['eslesen']}/{x['toplam']} kelime uyuştu — metni ya da sesi kontrol et"
                      for x in ayr if x["toplam"] and x["eslesen"] / x["toplam"] < 0.5]
            yontem = f"kelime (Whisper, kapsama %{int(kapsama*100)})"
        elif zamansiz:
            # yalnız replik sırası biliniyor: tamamını konuşmaya göre yerleştir (dinamik programlama)
            yeni, notlar = hizala([[0, 0, p[2]] for p in parcalar], ic, sp if k.get("stil") == "animasyon" else {})
            yontem = "tam"
        else:
            # kaba zamanlar var: yalnız yakındaki konuşma başına oturt (±0.5 sn), gerisine dokunma
            yeni, oturan = yakala(parcalar, ic, 0.5, ara_doldur=False)
            notlar = [] if oturan else ["hiçbir parça konuşma başına oturmadı; zamanlar korundu"]
            yontem = f"ince ({oturan}/{len(parcalar)} parça oturdu)"
        yeni = [p[:3] + eski[3:] for p, eski in zip(yeni, parcalar, strict=True)]
        sonuc["katmanlar"].append({"katman": i, "yontem": yontem, "onceki": parcalar, "yeni": yeni, "notlar": notlar})
        k["parcalar"] = yeni
    sonuc["degisti"] = any(x["onceki"] != x["yeni"] for x in sonuc["katmanlar"])
    if yaz and sonuc["degisti"]:
        with dosya_kilidi(kurgu_yolu + ".lock"):
            with open(kurgu_yolu, encoding="utf-8") as f:
                if f.read() != onceki_json:
                    raise ValueError("kurgu zamanlama sırasında değişti, yeni sürüm üzerinden tekrar dene")
            g = os.path.join(taban, ".gecmis")
            os.makedirs(g, exist_ok=True)
            yedek = os.path.join(g, f"kurgu_{dt.datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}.json")
            shutil.copy2(kurgu_yolu, yedek)
            json_yaz(kurgu_yolu, kd)
            sonuc["yedek"] = yedek
    sonuc["yazildi"] = bool(yaz and sonuc["degisti"])
    return sonuc


def main(argv=None):
    import argparse

    p = argparse.ArgumentParser(description="altyazıyı konuşmaya oturt")
    p.add_argument("kurgu")
    p.add_argument("--yaz", action="store_true")
    p.add_argument("--katman", type=int)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    s = zamanla(a.kurgu, a.yaz, a.katman)
    if a.json:
        print(json.dumps(s, ensure_ascii=False, indent=1))
        return
    if "konusma" not in s:
        print(s["not"])
        return
    print("konuşma bölümleri:", ", ".join(f"{x:.2f}–{y:.2f}" for x, y in s["konusma"]))
    if s.get("kelimeler"):
        print("döküm:", " ".join(w["k"] for w in s["kelimeler"]))
    for u in s.get("uyari", []):
        print("! " + u)
    for k in s["katmanlar"]:
        print(f"\naltyazı katmanı {k['katman']} · {k['yontem']}:")
        for o, y in zip(k["onceki"], k["yeni"]):
            once = f"{o[0]:5.2f}–{o[1]:5.2f}" if o[0] is not None else "  zamansız "
            print(f"  {once} → {y[0]:5.2f}–{y[1]:5.2f}  {y[2]}")
        for n in k["notlar"]:
            print("  ! " + n)
    print("\nkurgu güncellendi (eski: " + s["yedek"] + ")" if s.get("yazildi") else "\nyalnız öneri; yazmak için --yaz")


if __name__ == "__main__":
    main()
