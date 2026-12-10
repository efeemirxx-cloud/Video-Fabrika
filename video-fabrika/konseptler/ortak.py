# -*- coding: utf-8 -*-
"""Konseptlerin ortak yardımcıları: müzik ızgarası, süre dağıtımı, klip/geçiş/hareket seçimi, SFX bütçesi."""
import copy
import os

from motor import ritim
from motor.kompozit import stil_yukle, marka_yukle
from motor.temel import coz_yol, oku_json, yaz_json


class Izgara:
    """Müziğin vuruş ızgarası, çıktı zaman çizgisinde (müzik 'giris' saniyesinden başlatılmış olarak)."""

    def __init__(self, analiz=None, giris=0.0, varsayilan_bpm=100):
        if analiz:
            self.T = analiz["T"]
            t0 = analiz["t0"] - giris
            self.olcu = [t - giris for t in analiz["olcu_baslari"] if t - giris >= -1e-3]
            self.guclu = [g["t"] - giris for g in analiz["guclu"] if g["t"] - giris >= 0]
            self.muzik_sure = analiz["son_ses"] - giris
        else:
            self.T = 60.0 / varsayilan_bpm
            t0 = 0.0
            self.olcu = [i * 4 * self.T for i in range(200)]
            self.guclu = []
            self.muzik_sure = None
        while t0 < 0:
            t0 += self.T
        while t0 - self.T >= 0:
            t0 -= self.T
        self.t0 = t0  # 0'dan sonraki ilk vuruş

    def t(self, vurus):
        """vurus: ilk vuruştan itibaren (kesirli olabilir) vuruş sayısı → saniye."""
        return self.t0 + vurus * self.T

    def vurus(self, t):
        return (t - self.t0) / self.T

    def sonraki_olcu(self, t):
        for o in self.olcu:
            if o >= t - 1e-3:
                return o
        n = int((t - self.t0) / (4 * self.T)) + 1
        return self.t0 + n * 4 * self.T


def muzik_analizi(plan, taban, kurgu_klasor):
    m = plan.get("muzik") or {}
    if not m.get("dosya"):
        return None
    yol = coz_yol(m["dosya"], taban)
    if not os.path.exists(yol):
        raise FileNotFoundError("Müzik dosyası yok: " + yol)
    onb = os.path.join(kurgu_klasor, "ritim.json")
    if os.path.exists(onb):
        d = oku_json(onb)
        if d.get("dosya") == yol and abs(d.get("_mtime", 0) - os.path.getmtime(yol)) < 1:
            return d
    d = ritim.analiz(yol)
    d["_mtime"] = os.path.getmtime(yol)
    yaz_json(onb, d)
    return d


def dagit(istenen, butce, birim, en_az):
    """İstenen süreleri (vuruş) bütçeye ölçekle, 'birim' katlarına yuvarla, toplamı bütçeye eşitle."""
    top = sum(istenen) or 1
    olc = butce / top
    out = [max(en_az, round(x * olc / birim) * birim) for x in istenen]
    fark = round((butce - sum(out)) / birim)
    i = 0
    guvenlik = 0
    while fark != 0 and guvenlik < 1000:
        j = i % len(out)
        if fark > 0:
            out[j] += birim
            fark -= 1
        elif out[j] - birim >= en_az:
            out[j] -= birim
            fark += 1
        i += 1
        guvenlik += 1
    return out


def hareket_sec(stil, rol, i, tur=None):
    """Stilin hareket tablosu: önce rol ("kanca", "urun"...), sonra kaynak türü ("video" / "foto"), sonra "varsayilan"."""
    H = stil.get("hareket", {})
    h = copy.deepcopy(H.get(rol) or (H.get(tur) if tur else None) or H.get("varsayilan") or {"tip": "itme"})
    if h.get("tip", "").startswith("kaydir_") and i % 2 == 1:  # yönleri dönüşümlü yap
        ters = {"kaydir_sag": "kaydir_sol", "kaydir_sol": "kaydir_sag", "kaydir_yukari": "kaydir_asagi", "kaydir_asagi": "kaydir_yukari"}
        h["tip"] = ters.get(h["tip"], h["tip"])
    if h.get("tip") == "el":
        h["tohum"] = i + 1
    return h


def gecis_sec(stil, kesme_no, vurgu=False):
    g = stil.get("gecisler", {})
    her = g.get("vurgu_her", 3)
    liste = g.get("vurgu", [])
    if liste and (vurgu or (her and kesme_no % her == 0)):
        sec = liste[(kesme_no // max(1, her)) % len(liste)]
    else:
        sec = g.get("normal", "kesme")
    return copy.deepcopy(sec) if isinstance(sec, dict) else {"tip": sec}


def kaynak_turu(kaynak, taban):
    from motor.medya import tur_bul
    return tur_bul(coz_yol(kaynak, taban))


def klip(c, bas, son, stil, i, rol=None, taban=None):
    rol = rol or c.get("rol", "varsayilan")
    tur = kaynak_turu(c["kaynak"], taban) if taban else None
    k = {"kaynak": c["kaynak"], "giris": float(c.get("giris", 0.0)), "bas": round(bas, 4), "son": round(son, 4),
         "rol": rol, "hareket": c.get("hareket") or hareket_sec(stil, rol, i, tur), "odak": c.get("odak", [0.5, 0.5])}
    for alan in ("hiz", "renk", "ses", "ayna", "not"):
        if alan in c:
            k[alan] = c[alan]
    return k


class SfxButce:
    def __init__(self, azami):
        self.azami = azami
        self.liste = []

    def ekle(self, t, tanim, db=None, oncelik=0):
        if not tanim:
            return
        if isinstance(tanim, str):
            tanim = {"tur": tanim}
        d = dict(tanim)
        d["t"] = round(t, 4)
        if db is not None:
            d.setdefault("db", db)
        d.setdefault("db", -12)
        d["_o"] = oncelik
        self.liste.append(d)

    def sonuc(self):
        sec = sorted(self.liste, key=lambda s: -s["_o"])[: self.azami]
        for s in sec:
            s.pop("_o", None)
        return sorted(sec, key=lambda s: s["t"])


def temel_kurgu(plan, stil_ad, taban):
    fps = stil_yukle(stil_ad).get("fps", 30)
    k = {"surum": 1, "konsept": plan.get("konsept"), "stil": stil_ad,
         "format": plan.get("format", {"en": 1080, "boy": 1920, "fps": fps}),
         "marka": plan.get("marka")}
    if plan.get("renk"):
        k["renk"] = plan["renk"]
    if plan.get("efektler"):
        k["efektler"] = plan["efektler"]
    return k


def muzik_alani(plan, stil):
    m = dict(plan.get("muzik") or {})
    if not m:
        return None
    m.setdefault("bitis_fade", stil.get("muzik", {}).get("bitis_fade", 1.0))
    return m


# ------------------------------------------------------------------ çekim farkındalığı
def vurus_gucu(izg, t):
    """Kesme anı t'nin ritimdeki ağırlığı: ölçü başı 1, vuruş 0.7, yarım vuruş 0.35, diğer 0.05 (+ güçlü vurgu)."""
    T = izg.T
    v = izg.vurus(t)
    yakin = lambda x, tol=0.08: abs(x - round(x)) < tol
    if any(abs(t - o) < 0.06 for o in izg.olcu):
        g = 1.0
    elif yakin(v):
        g = 0.7
    elif yakin(v * 2):
        g = 0.35
    else:
        g = 0.05
    if any(abs(t - x) < 0.06 for x in izg.guclu):
        g += 0.3
    return g


def _bol(c, parca):
    """Uzun ham çekimi (tek uzun telefon çekimi) ~parca sn'lik ardışık parçalara böl: her parça ayrı 'sahne' olur,
    DP aynı çekimden birden çok an seçebilir (kullanıcının CapCut kurgusunda olduğu gibi: aynı dosya 0, 2, 3.9 sn)."""
    n = int(c["sure"] // parca)
    if n < 2:
        return [c]
    L = c["sure"] / n
    return [dict(c, bas=round(c["bas"] + i * L, 4), son=round(c["bas"] + (i + 1) * L, 4), sure=round(L, 4), parca=i,
                 kok=c.get("kok", c["bas"])) for i in range(n)]


def _an_bol(c, anlar):
    """Çekimi katalogdaki an sınırlarından böl (her parça tek bir 'an': ne oluyor, ölçek, güç). kok korunur → aynı çekim grubu."""
    if not anlar:
        return [c]
    sinir = sorted({round(x, 4) for a in anlar for x in (a["bas"], a["son"]) if c["bas"] + 0.05 < x < c["son"] - 0.05})
    if not sinir:
        return [c]
    noktalar = [c["bas"]] + sinir + [c["son"]]
    return [dict(c, bas=a, son=b, sure=round(b - a, 4), kok=c.get("kok", c["bas"])) for a, b in zip(noktalar, noktalar[1:])]


def _haric_kirp(c, haric):
    """Parçadan hariç aralıkları çıkar → kalan alt parçalar (kok korunur)"""
    parcalar = [(c["bas"], c["son"])]
    for a, z in haric:
        yeni = []
        for b_, s_ in parcalar:
            if z <= b_ or a >= s_:
                yeni.append((b_, s_))
                continue
            if a > b_:
                yeni.append((b_, a))
            if z < s_:
                yeni.append((z, s_))
        parcalar = yeni
    if parcalar == [(c["bas"], c["son"])]:
        return [c]
    return [dict(c, bas=round(b_, 4), son=round(s_, 4), sure=round(s_ - b_, 4), kok=c.get("kok", c["bas"]))
            for b_, s_ in parcalar if s_ - b_ > 0.05]


def _an_of(c, anlar):
    """Parçayla en çok örtüşen an (yoksa None)"""
    en, en_o = None, 0.0
    for a in anlar or []:
        o = min(c["son"], a["son"]) - max(c["bas"], a["bas"])
        if o > en_o:
            en, en_o = a, o
    return en


def cekim_havuzu(kaynaklar, taban, haric=(), en_kisa=0.0, hiz=1.0, parca_sn=None, sahne_basina=None, kullanilan=None,
                 sahne_sirasi=0, odak=None):
    """Video kaynaklarını çekimlere böl → [{"kaynak","analiz","cekim","hiz","sahne","bonus"}] (hikâye/dosya sırası + zaman sırası).
    kaynaklar: dosya / {"dosya","hiz","haric"} / klasör (içindeki tüm videolar, ad sırasıyla).
    hiz: varsayılan oynatma hızı (ham telefon çekimi 1.2–1.6 ile canlanır). parca_sn: daha uzun sahneler bölünür.
    Çekim kataloğu (motor/katalog.py, klasördeki vf_katalog.json; yoksa otomatik üretilir):
      - aynı SAHNE (aynı mekân) birden çok dosyadaysa yalnız en iyi `sahne_basina` dosya kullanılır → kamera bir dosyada
        ilerleyip öbüründe geri sıçramaz (ileri-geri akış bozukluğu)
      - kalite 0 dosya atlanır; kalite → pencere puanına bonus 0,06·(kalite−3); 'haric' aralıkları atlanır
      - 'hikaye' (sahne adları listesi) varsa havuz o sırayla dizilir
    kullanilan: {(dosya_adı, giriş_sn[, çıkış_sn])} önceki videolarda kullanılan anlar → seri üretimde ceza.
    odak: videonun odağı (katalog 'odaklar' adı, konu adı ya da sözlük; motor/katalog.py odak_coz): odak konusu +0,18,
      kurulum konuları (dış cephe) aynen, final konusu aynen (konsept hazırlık dizisine alır), öteki konulardan yalnız en
      güçlü 'diger_sahne' (2) sahne −0,10 ile kalır."""
    from motor import cekim as C
    from motor import katalog as KT
    from motor.medya import tara, tur_bul
    acik = []
    for kay in kaynaklar:
        d = kay["dosya"] if isinstance(kay, dict) else kay
        y = coz_yol(d, taban)
        if os.path.isdir(y):
            for f in tara(y):
                if tur_bul(f) == "video" and os.path.dirname(f) == y:
                    acik.append(dict(kay, dosya=f) if isinstance(kay, dict) else f)
        else:
            acik.append(kay)
    yol_of = lambda kay: coz_yol(kay["dosya"] if isinstance(kay, dict) else kay, taban)
    # katalog: her klasör için bir kez (yoksa otomatik sahne gruplamasıyla üretilir)
    kataloglar = {}
    for kay in acik:
        kl = os.path.dirname(os.path.abspath(yol_of(kay)))
        if kl not in kataloglar:
            k = KT.yukle(kl)
            if k is None and sum(1 for x in acik if os.path.dirname(os.path.abspath(yol_of(x))) == kl) > 1:
                KT.olustur(kl)
                k = KT.yukle(kl)
            kataloglar[kl] = k or {}
    bilgi = {}
    for kay in acik:
        y = os.path.abspath(yol_of(kay))
        kat = kataloglar.get(os.path.dirname(y), {})
        kb = kat.get("dosyalar", {}).get(os.path.basename(y), {})
        bilgi[y] = {"sahne": kb.get("sahne") or kb.get("oto_sahne") or y, "kalite": kb.get("kalite", 3),
                    "haric": kb.get("haric", []), "hikaye": kat.get("hikaye", []), "sure": kb.get("sure", 0),
                    "rol": kb.get("rol"), "onayli": kb.get("onayli") or [], "anlar": kb.get("anlar") or [],
                    "konu": KT.konu_of(kb)}
    acik = [k for k in acik if bilgi[os.path.abspath(yol_of(k))]["kalite"] != 0]
    od = None
    if odak:
        od = KT.odak_coz(next((k for k in kataloglar.values() if k.get("odaklar")), next(iter(kataloglar.values()), {})), odak)
        bl = lambda k: bilgi[os.path.abspath(yol_of(k))]
        diger = {}  # odak dışı sahneler → en güçlü an puanı
        for kay in acik:
            b = bl(kay)
            if b["konu"] in od["konular"] or b["konu"] in od["kurulum"] or b["rol"] == "final":
                continue
            p = max([a["guc"] for a in b["anlar"] if a["tur"] != "dolgu"] or [b["kalite"]])
            diger[b["sahne"]] = max(diger.get(b["sahne"], 0), p)
        tut_d = set(sorted(diger, key=lambda s_: -diger[s_])[:od["diger_sahne"]])
        acik = [k for k in acik if bl(k)["sahne"] not in diger or bl(k)["sahne"] in tut_d]
    if sahne_basina:  # sahne başına en iyi dosya(lar): kalite, sonra süre
        gruplar = {}
        for kay in acik:
            gruplar.setdefault(bilgi[os.path.abspath(yol_of(kay))]["sahne"], []).append(kay)
        tut = set()
        for sahne, ks in gruplar.items():
            ks = sorted(ks, key=lambda k: (-bilgi[os.path.abspath(yol_of(k))]["kalite"], -bilgi[os.path.abspath(yol_of(k))]["sure"]))
            bas_ = sahne_sirasi % len(ks)  # seri üretimde her video sahnenin sıradaki dosyasını alır
            tut.update(id(k) for k in (ks[bas_:] + ks[:bas_])[:sahne_basina])
        acik = [k for k in acik if id(k) in tut]

    def sira(kay):
        b = bilgi[os.path.abspath(yol_of(kay))]
        return b["hikaye"].index(b["sahne"]) if b["sahne"] in b["hikaye"] else len(b["hikaye"])
    acik = sorted(acik, key=sira)  # kararlı sıralama: hikâyede olmayanlar dosya sırasıyla sonda
    havuz = []
    for kay in acik:
        yol = yol_of(kay)
        b = bilgi[os.path.abspath(yol)]
        hz = kay.get("hiz", hiz) if isinstance(kay, dict) else hiz
        h_ = list(haric) + list(kay.get("haric", []) if isinstance(kay, dict) else []) + list(b["haric"])
        h_ += [[x["bas"], x["son"]] for x in b["anlar"] if x["tur"] == "dolgu"]  # hiçbir şey olmayan an: kurguya girmez
        a = C.cekimler(yol)
        parcalar = []
        for c0 in a["cekimler"]:
            for c1 in _an_bol(c0, b["anlar"]):
                parcalar += _bol(c1, parca_sn) if parca_sn else [c1]
        kirpik = []
        for c in parcalar:  # hariç aralığa değen parça atılmaz, kırpılır (2972: 4,59 sonrası hariç → 2,6–4,59 kalır)
            kirpik += _haric_kirp(c, h_)
        for c in kirpik:
            an = _an_of(c, b["anlar"])
            hz_ = hz
            if an:  # an etiketi dosya kalitesinden daha ince: güç puanı + aksiyon önceliği
                g_ = an["guc"]
                bonus = (0.07 * (g_ - 3) if g_ >= 3 else -0.15 * (3 - g_)) + {"aksiyon": 0.05, "insan": 0.02}.get(an["tur"], 0.0)
                if an["tur"] == "aksiyon" and g_ >= 4:
                    hz_ = max(1.0, hz * 0.85)  # aksiyon nefes alsın: kepçenin inişi hızlandırılmaz
            else:
                bonus = 0.06 * (b["kalite"] - 3)
            if c["sure"] < en_kisa * hz_:  # ekranda en kısa dilimi dolduramayan kırıntı (hariç kırpmasından kalan)
                continue
            if od:
                if b["konu"] in od["konular"]:
                    bonus += od.get("bonus", 0.18)
                elif not (b["konu"] in od["kurulum"] or b["rol"] == "final"):
                    bonus -= 0.10
            if any(c["bas"] < z_ and c["son"] > a_ for a_, z_ in b["onayli"]):  # kullanıcının CapCut'ta seçtiği an
                bonus += 0.10
            if kullanilan and any(u[0] == os.path.basename(yol) and c["bas"] - 0.3 <= u[1] < c["son"] if len(u) < 3 else
                                  u[0] == os.path.basename(yol) and min(c["son"], u[2]) - max(c["bas"], u[1]) > 0.15
                                  for u in kullanilan):
                bonus -= 0.2  # seride tekrar: zayıf (güç ≤ 2) yeni bir andan iyidir, güçlü bir anı tekrar etmekten kötü
            havuz.append({"kaynak": kay["dosya"] if isinstance(kay, dict) else kay, "yol": yol, "analiz": a, "cekim": c,
                          "hiz": hz_, "sahne": b["sahne"], "bonus": bonus, "rol": b["rol"], "an": an, "konu": b["konu"],
                          "odakta": bool(od and b["konu"] in od["konular"])})
    return havuz


def cekime_sigdir(cekimler, sureler, taban, birim_sn, uyarilar):
    """Elle verilen çekimleri kaynak sahne kesmesini geçmeyecek şekilde ayarla.
    sureler (sn) gerekirse kısaltılır; açılan süre, kapasitesi olan sonraki çekimlere (ya da fotoğraflara) aktarılır."""
    from motor import cekim as C
    n = len(cekimler)
    kap = [None] * n
    analiz = [None] * n
    for i, c in enumerate(cekimler):
        yol = coz_yol(c["kaynak"], taban)
        if kaynak_turu(c["kaynak"], taban) != "video":
            continue
        a = C.cekimler(yol)
        analiz[i] = a
        g = float(c.get("giris", 0.0))
        _, ck = C.cekim_bul(a, g)
        kap[i] = (ck["son"] - ck["bas"] - 2 * C.kenar_payi(a)) / float(c.get("hiz", 1.0))
    fazla = 0.0
    ilk = list(sureler)
    for i in range(n):
        if kap[i] is not None and sureler[i] > kap[i] + 1e-6:
            if sureler[i] <= kap[i] * C.ESNEME:  # biraz daha yavaşlatmak yeter (göz fark etmez)
                cekimler[i]["hiz"] = round(float(cekimler[i].get("hiz", 1.0)) * kap[i] / sureler[i] * 0.999, 4)
                kap[i] = sureler[i]
                continue
            yeni = max(birim_sn, int(kap[i] * C.ESNEME / birim_sn + 1e-6) * birim_sn)
            if yeni > kap[i] + 1e-6:  # sığması için biraz yavaşlat (ya da çok kısaysa hızlandır)
                cekimler[i]["hiz"] = round(float(cekimler[i].get("hiz", 1.0)) * kap[i] / yeni * 0.999, 4)
                kap[i] = yeni
            uyarilar.append(f"çekim {i+1}: {sureler[i]:.2f} → {yeni:.2f} sn (kaynakta sahne kesmesi var)")
            fazla += sureler[i] - yeni
            sureler[i] = yeni
    # fazlayı dağıt: önce kapasitesi olan videolara, sonra fotoğraflara (en çok 1,6 katına kadar);
    # yine artarsa video kısalır (kapanış öne gelir) — fotoğrafı uzun süre ekranda tutmaktan iyidir
    guvenlik = 0
    while fazla > birim_sn * 0.5 and guvenlik < 500:
        guvenlik += 1
        aday = [i for i in range(n) if kap[i] is not None and sureler[i] + birim_sn <= kap[i] + 1e-6]
        aday = aday or [i for i in range(n) if kap[i] is None and sureler[i] + birim_sn <= ilk[i] * 1.6 + 1e-6]
        if not aday:
            uyarilar.append(f"video {fazla:.2f} sn kısaldı: kaynak sahneleri kısa (daha çok çekim ekle)")
            break
        i = min(aday, key=lambda j: sureler[j] / max(ilk[j], 1e-6))
        sureler[i] += birim_sn
        fazla -= birim_sn
    # girişleri çekim içine kaydır
    for i, c in enumerate(cekimler):
        if analiz[i] is None:
            continue
        hz = float(c.get("hiz", 1.0))
        g, ok, _ = C.sigdir(analiz[i], float(c.get("giris", 0.0)), sureler[i] * hz)
        if abs(g - float(c.get("giris", 0.0))) > 0.005:
            c["giris"] = g
    return sureler
