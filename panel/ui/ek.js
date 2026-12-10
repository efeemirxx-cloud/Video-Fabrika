// Video Fabrika paneli — Aşama 2, 2. tur: Web sitesi bölümü · Pano takvimi + zamanlanmış Claude görevleri · sohbete dosya ekleme.
// app.js'ten sonra yüklenir; S, A, EYLEM, ikon, esc, md, invoke … app.js'in genel tanımlarıdır.

Object.assign(IKON, {
  site: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.6 3.9 5.6 3.9 9s-1.3 6.4-3.9 9M12 3C9.4 5.6 8.1 8.6 8.1 12s1.3 6.4 3.9 9"/>',
  takvim: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  atac: '<path d="M20.5 11.5 12.4 19.6a5 5 0 0 1-7.1-7.1l8.6-8.6a3.3 3.3 0 0 1 4.7 4.7l-8.6 8.6a1.7 1.7 0 0 1-2.4-2.4l7.9-7.9"/>',
  saat: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  mobil: '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M11 18.5h2"/>',
  masaustu: '<rect x="2.5" y="4" width="19" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  dis: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  sol: '<path d="m15 6-6 6 6 6"/>',
});

BOLUMLER.splice(BOLUMLER.findIndex(([k]) => k === "ilham"), 0, ["site", "Web sitesi"]);
BOLUM_AD.site = "Web sitesi";
ONERILER.site = [
  ["Sitede şunu değiştir: ", "Metin, görsel, fiyat, sayfa — yaz, Claude yerelde uygulayıp gösterir", true],
  ["Sitenin açık işlerinden en önemlisini yap", "Hafızadaki site bulgularından"],
  ["Siteyi SEO ve mevzuat açısından denetle", "Başlıklar, yapısal veri, NAP, sağlık kuralları"],
  ["Mobil görünümü kontrol et ve düzelt", "390 px ekran görüntüsüyle"],
  ["Yayın paketi (zip) hazırla", "Commit + zip; yüklemeyi sen yaparsın"],
];
ONERILER.pano = [
  ["Bu hafta ne paylaşalım?", "Markaya uygun 3 içerik fikri"],
  ["Instagram hesabını ve rakipleri araştır", "Tarayıcıdan, son 30 gönderi"],
  ["Markanın hafızasını özetle", "Ne biliyorsun, ne eksik?"],
  ["Onay bekleyen bilgileri listele", "Tahmin edilmiş ya da doğrulanmamış her şey"],
];
Object.assign(S, { site: {}, siteMod: "masaustu", siteSurer: null, takvim: {}, takvimAy: null, takvimGun: null, gorevZaman: "3s", gorevSurer: false, ekler: {}, surukleUstte: false });

const _cizTuval = cizTuval;
cizTuval = function (gir = false) {
  const k = $("#tuval");
  if (k && S.bolum === "site") {
    if (gir) { k.classList.remove("gir"); void k.offsetWidth; k.classList.add("gir"); setTimeout(() => k.classList.remove("gir"), 700); }
    return cizSite(k, S.marka);
  }
  return _cizTuval(gir);
};

// ------------------------------------------------------------------ yardımcılar
const _iki = (n) => String(n).padStart(2, "0");
const yerelIso = (d) => `${d.getFullYear()}-${_iki(d.getMonth() + 1)}-${_iki(d.getDate())}T${_iki(d.getHours())}:${_iki(d.getMinutes())}`;
const gunAnahtar = (d) => `${d.getFullYear()}-${_iki(d.getMonth() + 1)}-${_iki(d.getDate())}`;
const boyutYaz = (b) => b > 1e9 ? (b / 1e9).toFixed(1) + " GB" : b > 1e6 ? (b / 1e6).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1e3)) + " KB";
async function fabrikaJson(args) { return JSON.parse(await invoke("fabrika", { args })); }

// ------------------------------------------------------------------ Web sitesi bölümü
async function siteYukle(kod, zorla = false) {
  const v = S.site[kod];
  if (v && v.yukleniyor) return;
  if (v && !zorla && Date.now() - v.zaman < 20000) return;
  S.site[kod] = Object.assign(v || {}, { yukleniyor: true });
  try { S.site[kod] = { veri: await fabrikaJson(["site", kod]), zaman: Date.now() }; }
  catch (e) { S.site[kod] = { veri: null, hata: String(e), zaman: Date.now() }; }
  if (S.marka === kod && S.bolum === "site") cizTuval();
}

function siteOnizlemeHtml(d) {
  const url = d.yerel;
  const mobil = S.siteMod === "mobil";
  const ust = `<div class="site-arac">
      <div class="parca-sec">
        <button class="${!mobil ? "aktif" : ""}" data-eylem="siteMod" data-mod="masaustu">${ikon("masaustu", 15)} Masaüstü</button>
        <button class="${mobil ? "aktif" : ""}" data-eylem="siteMod" data-mod="mobil">${ikon("mobil", 15)} Mobil</button>
      </div>
      <span class="adres mono">${esc(url || d.canli || "")}</span>
      ${url ? `<button class="kucuk-dugme" data-eylem="siteYenile" title="Yenile">${ikon("yenile", 15)}</button>
               <button class="kucuk-dugme" data-eylem="dosyaAc" data-yol="${esc(url)}" title="Tarayıcıda aç">${ikon("dis", 15)}</button>` : ""}
    </div>`;
  if (!url) {
    return `<div class="kart site-onizleme">${ust}<div class="site-bos">
      <div class="halka">${ikon("site", 20)}</div>
      <div><b>Yerel önizleme kapalı</b><div class="cok-soluk">Sitenin bu bilgisayardaki son hâli (${esc(d.proje.tur || "")} · port ${esc(d.proje.port || "?")}). Revizyonlar burada görünür, canlı siteye dokunulmaz.</div></div>
      <button class="ana-dugme kucuk" data-eylem="siteSun" ${S.siteSurer ? "disabled" : ""}>${S.siteSurer ? '<span class="donen"></span> Başlatılıyor' : ikon("oynat", 15) + " Yerelde aç"}</button>
    </div></div>`;
  }
  return `<div class="kart site-onizleme">${ust}<div class="site-cerceve ${mobil ? "mobil" : ""}" id="siteCerceve"><iframe id="siteIframe" src="${esc(url)}" title="Site önizlemesi"></iframe></div></div>`;
}
function siteOlcekle() {
  const c = $("#siteCerceve"), f = $("#siteIframe");
  if (!c || !f) return;
  if (c.classList.contains("mobil")) { f.style.width = "390px"; f.style.height = "760px"; f.style.transform = ""; c.style.height = "760px"; return; }
  const g = 1440, o = Math.min(1, c.clientWidth / g);
  f.style.width = g + "px"; f.style.height = Math.round(560 / o) + "px"; f.style.transform = `scale(${o})`; c.style.height = "560px";
}

function siteSolHtml(kod, d) {
  const calisiyor = S.mesgul && S.ajanMarka === kod;
  let h = calisiyor ? canliHtml(kod) : "";
  h += siteOnizlemeHtml(d);
  h += `<div class="kart"><h3>Revizyon <span class="sag cok-soluk">soldaki sohbete yaz · görsel ya da not ekleyebilirsin (${ikon("atac", 12)})</span></h3>
    <div class="oneri-izgara">${ONERILER.site.map(([t, a, doldur]) => `<button class="oneri" data-eylem="${doldur ? "mesajDoldur" : "oneri"}" data-metin="${esc(t)}">${esc(t.replace(/: $/, "…"))}<small>${esc(a)}</small></button>`).join("")}</div></div>`;
  const c = d.commitler || [];
  h += `<div class="kart"><h3>Değişiklik geçmişi <span class="sag">${d.degisen_sayi ? `<span class="rozet uyari" title="${esc((d.degisen || []).join("\n"))}">${d.degisen_sayi} kaydedilmemiş değişiklik</span>` : '<span class="rozet iyi">temiz</span>'}</span></h3>
    ${c.length ? `<div class="zaman-liste">${c.map((x) => `<div class="zl-satir"><span class="zl-nokta"></span><div class="zl-ic"><div>${esc(x.mesaj)}</div><small class="cok-soluk">${esc(tarihYaz(x.tarih))} · <span class="mono">${esc(x.kisa)}</span></small></div></div>`).join("")}</div>` : '<span class="cok-soluk">Git geçmişi yok.</span>'}</div>`;
  return h;
}

function siteSagHtml(kod, d) {
  const p = d.proje || {};
  let h = `<div class="kart"><h3>Site</h3>
    <div class="bilgi-tablo">
      <span>Canlı adres</span><b>${d.canli ? `<a data-eylem="dosyaAc" data-yol="${esc(d.canli)}">${esc(d.canli.replace(/^https?:\/\//, ""))}</a>` : "—"}</b>
      <span>Proje</span><b><a data-eylem="klasorAc" data-yol="${esc(p.klasor)}">${esc(p.klasor)}</a></b>
      <span>Teknoloji</span><b>${esc(p.tur || "—")} · ${d.sayfa || 0} sayfa</b>
      <span>Yayın</span><b>${esc(p.yayin || "—")}</b>
      ${p.bilgi_dosyasi ? `<span>Bilgiler</span><b><a data-eylem="dosyaAc" data-yol="${esc(p.klasor + "\\" + p.bilgi_dosyasi.replace(/\//g, "\\"))}">${esc(p.bilgi_dosyasi)}</a></b>` : ""}
    </div>
    ${p.not ? `<div class="uyari-kutu" style="margin-top:12px">${esc(p.not)}</div>` : ""}
    <div class="dugme-sira" style="margin-top:12px">
      ${d.yerel ? `<button class="kucuk-dugme" data-eylem="siteDurdur">${ikon("dur", 14)} Önizlemeyi kapat</button>` : ""}
      ${d.canli ? `<button class="kucuk-dugme" data-eylem="dosyaAc" data-yol="${esc(d.canli)}">${ikon("dis", 14)} Canlı siteyi aç</button>` : ""}
    </div></div>`;
  const isler = d.isler || [];
  h += `<div class="kart"><h3>Açık işler <span class="sag cok-soluk">${isler.length}</span></h3>
    ${isler.length ? `<div class="is-liste">${isler.map((t) => `<div class="is-satir"><span class="is-metin">${md(t.replace(/^(\d+)\. /, "$1) "))}</span><button class="kucuk-dugme" data-eylem="oneri" data-metin="${esc("Sitenin açık işlerinden bunu yap: " + t.replace(/`/g, ""))}" title="Claude'a yaptır">${ikon("gonder", 13)}</button></div>`).join("")}</div>`
      : '<span class="cok-soluk">Kayıtlı bulgu yok. "Siteyi SEO ve mevzuat açısından denetle" ile başlat.</span>'}</div>`;
  if ((d.paketler || []).length) h += `<div class="kart"><h3>Yayın paketleri</h3>${d.paketler.map((z) => `<button class="dosya" data-eylem="dosyaGoster" data-yol="${esc(z.yol)}">${ikon("dosya", 15)}<span>${esc(z.ad)}</span><span class="cok-soluk" style="margin-left:auto">${boyutYaz(z.boyut)} · ${esc(tarihYaz(z.zaman * 1000))}</span></button>`).join("")}</div>`;
  const belge = [...(d.analizler || []).map((a) => [a.yol, a.ad.replace(/^\d{4}-\d\d-\d\d_site_/, "Analiz · ").replace(/-/g, " ")]), ...(d.belgeler || []).map((y) => [y, dosyaAdi(y)])];
  if (belge.length) h += `<div class="kart"><h3>Raporlar ve kurallar</h3>${belge.map(([y, ad]) => `<button class="dosya" data-eylem="dosyaAc" data-yol="${esc(y)}">${ikon("dosya", 15)}<span>${esc(ad)}</span></button>`).join("")}</div>`;
  return h;
}

function cizSite(k, kod) {
  siteYukle(kod);
  const v = S.site[kod];
  if (!v || (v.yukleniyor && !v.veri)) { k.innerHTML = `<div class="iki-kolon"><div class="kolon"><div class="kart"><span class="donen"></span></div></div><div class="kolon"></div></div>`; return; }
  const d = v.veri;
  if (!d || !d.var) {
    const m = markaBul(kod) || {};
    k.innerHTML = `<div class="iki-kolon"><div class="kolon"><div class="kart durum-kart"><div class="halka">${ikon("site", 18)}</div><div><div class="baslik">Site projesi tanımlı değil</div>
      <div class="alt">${esc(v.hata || "marka.json › site_proje.klasor boş ya da klasör yok.")} Sohbete sitenin klasörünü yaz; Claude hafızaya işler.</div></div></div>
      <div class="kart"><div class="oneri-izgara"><button class="oneri" data-eylem="mesajDoldur" data-metin="${esc((m.ad || kod) + " sitesinin proje klasörü: ")}">Site klasörünü tanıt<small>Klasör, teknoloji, canlı adres</small></button></div></div></div><div class="kolon"></div></div>`;
    return;
  }
  k.innerHTML = `<div class="iki-kolon"><div class="kolon">${siteSolHtml(kod, d)}</div><div class="kolon">${siteSagHtml(kod, d)}</div></div>`;
  siteOlcekle();
  fazla(k);
}

// ------------------------------------------------------------------ Pano: takvim + zamanlanmış görevler
async function takvimYukle(kod, zorla = false) {
  const v = S.takvim[kod];
  if (v && v.yukleniyor) return;
  if (v && !zorla && Date.now() - v.zaman < 20000) return;
  S.takvim[kod] = Object.assign(v || {}, { yukleniyor: true });
  try { S.takvim[kod] = { veri: await fabrikaJson(["takvim", "--marka", kod, "--gun", "120"]), zaman: Date.now() }; }
  catch (e) { S.takvim[kod] = { veri: null, hata: String(e), zaman: Date.now() }; }
  if (S.marka === kod && S.bolum === "pano") cizTuval();
}

const OLAY_AD = { video: "Video", tasarim: "Tasarım", analiz: "Analiz", hafiza: "Hafıza", site: "Site", gorev: "Görev" };
const GOREV_DURUM = { planlandi: ["Planlandı", ""], tekrar: ["Tekrarlı", ""], calisiyor: ["Çalışıyor", "uyari"], bitti: ["Teslim edildi", "iyi"], hata: ["Hata", "kotu"], iptal: ["İptal", ""] };
const ZAMAN_SECENEK = [["1s", "1 saat sonra"], ["3s", "3 saat sonra"], ["yarin", "Yarın 09:00"], ["2g", "2 gün sonra"], ["ozel", "Tarih seç"]];

function gorevZamani() {
  const n = new Date(), z = S.gorevZaman;
  if (z === "1s") return new Date(n.getTime() + 36e5);
  if (z === "3s") return new Date(n.getTime() + 3 * 36e5);
  if (z === "yarin") { const d = new Date(n); d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); return d; }
  if (z === "2g") { const d = new Date(n.getTime() + 2 * 864e5); d.setSeconds(0, 0); return d; }
  const el = $("#gorevTarih");
  return el && el.value ? new Date(el.value) : null;
}

function takvimHtml(kod) {
  const v = S.takvim[kod];
  const d = v && v.veri;
  const bugun = new Date();
  const ay = S.takvimAy || new Date(bugun.getFullYear(), bugun.getMonth(), 1);
  const gunler = {};
  const ekle = (k, o) => (gunler[k] = gunler[k] || []).push(o);
  if (d) {
    d.gecmis.forEach((o) => ekle(o.zaman.slice(0, 10), o));
    d.gorevler.filter((g) => ["planlandi", "tekrar", "calisiyor"].includes(g.durum)).forEach((g) => ekle(g.zaman.slice(0, 10), { tur: "plan", baslik: g.baslik, zaman: g.zaman, gorev: g.id }));
  }
  const ilk = new Date(ay.getFullYear(), ay.getMonth(), 1);
  const bas = new Date(ilk); bas.setDate(1 - ((ilk.getDay() + 6) % 7));
  let hucre = "";
  for (let i = 0; i < 42; i++) {
    const g = new Date(bas); g.setDate(bas.getDate() + i);
    const a = gunAnahtar(g), l = gunler[a] || [];
    const turler = [...new Set(l.map((o) => o.tur))].slice(0, 4);
    hucre += `<button class="gun ${g.getMonth() !== ay.getMonth() ? "disarida" : ""} ${a === gunAnahtar(bugun) ? "bugun" : ""} ${S.takvimGun === a ? "secili" : ""}" data-eylem="takvimGun" data-gun="${a}">
      <span class="no">${g.getDate()}</span><span class="noktalar">${turler.map((t) => `<i class="t-${t}"></i>`).join("")}</span></button>`;
  }
  const secili = S.takvimGun;
  let liste = "";
  if (secili) {
    const l = (gunler[secili] || []).slice().sort((a, b) => a.zaman < b.zaman ? -1 : 1);
    const gd = new Date(secili + "T12:00");
    liste = `<div class="gun-liste"><div class="gun-liste-bas"><b>${gd.toLocaleDateString("tr-TR", { day: "numeric", month: "long", weekday: "long" })}</b>
      ${gd >= new Date(gunAnahtar(bugun) + "T00:00") ? `<button class="kucuk-dugme" data-eylem="gunePlanla" data-gun="${secili}">${ikon("arti", 14)} Bu güne görev</button>` : ""}</div>
      ${l.length ? l.map((o) => `<div class="olay"><i class="t-${o.tur}"></i><span class="mono cok-soluk">${esc(o.zaman.slice(11, 16))}</span><span class="etiket">${esc(o.tur === "plan" ? "Planlı" : OLAY_AD[o.tur] || o.tur)}</span>
        ${o.yol ? `<a class="olay-ad" data-eylem="dosyaAc" data-yol="${esc(o.yol)}" title="${esc(o.baslik + (o.alt ? " · " + o.alt : ""))}">${esc(o.baslik)}</a>` : `<span class="olay-ad" title="${esc(o.baslik + (o.alt ? " · " + o.alt : ""))}">${esc(o.baslik)}</span>`}</div>`).join("") : '<div class="cok-soluk">Bu gün kayıt yok.</div>'}</div>`;
  }
  return `<div class="kart takvim-kart"><h3>${ikon("takvim", 16)} Takvim <span class="sag">
      <button class="kucuk-dugme ${S.gorevFormAcik ? "aktif" : ""}" data-eylem="gorevFormAc" title="Claude'a zamanlanmış görev ver">${ikon("arti", 14)} Görev</button>
      <button class="kucuk-dugme" data-eylem="takvimAy" data-yon="-1">${ikon("sol", 14)}</button>
      <b class="ay-ad">${ay.toLocaleDateString("tr-TR", { month: "long", year: "numeric" })}</b>
      <button class="kucuk-dugme" data-eylem="takvimAy" data-yon="1">${ikon("sag", 14)}</button></span></h3>
    ${!d ? (v && v.hata ? `<div class="uyari-kutu">${esc(v.hata)}</div>` : '<span class="donen"></span>') : `
    <div class="hafta">${["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"].map((x) => `<span>${x}</span>`).join("")}</div>
    <div class="ay-izgara">${hucre}</div>
    <div class="lejant">${Object.entries({ video: "Video", tasarim: "Tasarım", site: "Site", analiz: "Analiz", hafiza: "Hafıza", gorev: "Görev", plan: "Planlı" }).map(([t, a]) => `<span><i class="t-${t}"></i>${a}</span>`).join("")}</div>
    ${liste}`}</div>`;
}

function gorevFormHtml(kod) {
  const ozel = S.gorevZaman === "ozel";
  const z = gorevZamani();
  return `<div class="kart gorev-kart"><h3>${ikon("saat", 16)} Claude'a görev ver <span class="sag cok-soluk">zamanı gelince kendisi çalışır, teslim eder</span></h3>
    <textarea id="gorevMetin" rows="3" placeholder="Örn. Instagram'da rakipleri araştır, en güçlü konuyla 20 saniyelik bir reels kurgula ve kalite kapısından geçir."></textarea>
    <div class="zaman-cipler">${ZAMAN_SECENEK.map(([k, ad]) => `<button class="cip ${S.gorevZaman === k ? "aktif" : ""}" data-eylem="gorevZaman" data-z="${k}">${ad}</button>`).join("")}</div>
    ${ozel ? `<input type="datetime-local" id="gorevTarih" class="girdi" value="${esc(S.gorevTarih || yerelIso(new Date(Date.now() + 864e5)))}">` : ""}
    <div class="gorev-alt">
      <select id="gorevTekrar" class="girdi kucuk"><option value="">Bir kez</option><option value="gunluk">Her gün</option><option value="haftalik">Her hafta</option></select>
      <select id="gorevModel" class="girdi kucuk" title="Görevi çalıştıracak model">${SAGLAYICILAR[0].modeller.map((x) => `<option value="${x.id}" ${(S.gorevModel || A.model) === x.id ? "selected" : ""}>Claude ${esc(x.ad)}</option>`).join("")}</select>
      <span class="cok-soluk" id="gorevOzet">${z && !ozel ? esc(z.toLocaleString("tr-TR", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })) : ""}</span>
      <button class="ana-dugme kucuk" data-eylem="gorevPlanla" ${S.gorevSurer ? "disabled" : ""}>${S.gorevSurer ? '<span class="donen"></span>' : ikon("takvim", 15)} Planla</button>
    </div>
    <div class="cok-soluk kucuk-not">${ikon("kalkan", 12)} Görev bu bilgisayarda Windows Görev Zamanlayıcısı ile çalışır (uykudan uyandırır; kapalıysa açılınca çalışır). Claude dosya yazar ve render alır; yayınlamaz, paylaşmaz, bir şey göndermez.</div>
  </div>`;
}

function gorevlerHtml(kod) {
  const d = S.takvim[kod] && S.takvim[kod].veri;
  if (!d || !d.gorevler.length) return "";
  const gelecek = d.gorevler.filter((g) => ["planlandi", "tekrar", "calisiyor"].includes(g.durum));
  const gecmis = d.gorevler.filter((g) => !gelecek.includes(g)).reverse().slice(0, 8);
  const satir = (g) => {
    const [ad, renk] = GOREV_DURUM[g.durum] || [g.durum, ""];
    const c = (g.calismalar || []).slice(-1)[0];
    const ac = S.secili === "gorev:" + g.id;
    return `<div class="gorev ${ac ? "acik" : ""}">
      <button class="gorev-bas" data-eylem="gorevAc" data-id="${esc(g.id)}">
        <span class="mono gorev-zaman">${esc(new Date(g.sonraki || g.zaman).toLocaleString("tr-TR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }))}</span>
        <span class="gorev-ad">${esc(g.baslik)}${g.tekrar ? ` <small class="cok-soluk">· ${g.tekrar === "gunluk" ? "her gün" : "her hafta"}</small>` : ""}${g.model ? ` <small class="cok-soluk">· ${esc(modelAdi(g.model))}</small>` : ""}</span>
        <span class="rozet ${renk}">${g.durum === "calisiyor" ? '<span class="donen"></span> ' : ""}${esc(ad)}</span></button>
      ${ac ? `<div class="gorev-ic">
        <div class="md metin-blok">${md(g.istem)}</div>
        ${c && c.rapor ? `<div class="teslim"><b>Teslim raporu</b> <small class="cok-soluk">${esc(tarihYaz(c.bit || c.bas))} · ${sureYaz(c.sure_sn)}</small><div class="md metin-blok">${md(c.rapor)}</div></div>` : ""}
        ${c && c.hata ? `<div class="uyari-kutu">${esc(c.hata)}</div>` : ""}
        ${c && c.ciktilar && c.ciktilar.length ? `<div>${c.ciktilar.slice(0, 12).map((y) => `<button class="dosya" data-eylem="dosyaAc" data-yol="${esc(y)}">${ikon(videoMu(y) ? "video" : "dosya", 15)}<span>${esc(dosyaAdi(y))}</span></button>`).join("")}</div>` : ""}
        <div class="dugme-sira">
          ${!["calisiyor", "iptal"].includes(g.durum) ? `<button class="kucuk-dugme" data-eylem="gorevSimdi" data-id="${esc(g.id)}">${ikon("oynat", 14)} ${c ? "Yeniden çalıştır" : "Şimdi çalıştır"}</button>` : ""}
          ${["planlandi", "tekrar", "calisiyor"].includes(g.durum) ? `<button class="kucuk-dugme" data-eylem="gorevIptal" data-id="${esc(g.id)}">${ikon("kapat", 14)} İptal</button>` : ""}
          ${g.durum !== "calisiyor" ? `<button class="kucuk-dugme" data-eylem="gorevSil" data-id="${esc(g.id)}">${ikon("cop", 14)} Sil</button>` : ""}
          ${c && c.oturum ? `<button class="kucuk-dugme" data-eylem="gorevSohbet" data-id="${esc(g.id)}">${ikon("gonder", 14)} Sohbette sürdür</button>` : ""}
        </div></div>` : ""}
    </div>`;
  };
  return `<div class="kart"><h3>Görevler <span class="sag cok-soluk">${gelecek.length} planlı</span></h3>
    ${gelecek.map(satir).join("") || '<div class="cok-soluk" style="margin-bottom:8px">Planlı görev yok.</div>'}
    ${gecmis.length ? `<div class="alt-baslik">Geçmiş</div>${gecmis.map(satir).join("")}` : ""}</div>`;
}

function ozetHtml(kod) {
  const d = S.takvim[kod] && S.takvim[kod].veri;
  if (!d) return "";
  const sinir = Date.now() - 30 * 864e5;
  const say = (t) => d.gecmis.filter((o) => o.tur === t && new Date(o.zaman).getTime() >= sinir).length;
  const kutu = (n, ad, ik) => `<div class="sayac">${ikon(ik, 16)}<b>${n}</b><span>${ad}</span></div>`;
  const son = d.gecmis.filter((o) => o.tur !== "hafiza").slice(0, 6);
  return `<div class="kart"><h3>Son 30 gün</h3><div class="sayaclar">${kutu(say("video"), "video", "video")}${kutu(say("tasarim"), "tasarım", "tasarim")}${kutu(say("site"), "site değişikliği", "site")}${kutu(say("analiz") + say("gorev"), "analiz / görev", "kontrol")}</div>
    ${son.length ? `<div class="alt-baslik">Son işler</div><div class="zaman-liste">${son.map((o) => `<div class="zl-satir"><span class="zl-nokta t-${o.tur}"></span><div class="zl-ic">${o.yol ? `<a data-eylem="dosyaAc" data-yol="${esc(o.yol)}">${esc(kisa(o.baslik, 60))}</a>` : esc(kisa(o.baslik, 60))}<small class="cok-soluk">${esc(OLAY_AD[o.tur] || o.tur)} · ${esc(tarihYaz(o.zaman))}</small></div></div>`).join("")}</div>` : ""}</div>`;
}

// Pano: sol sütunun başına görev formu + görevler, sağ sütunun başına takvim + özet
const _cizIsPanosu = cizIsPanosu;
cizIsPanosu = function (k, kod) {
  _cizIsPanosu(k, kod);
  if (S.bolum !== "pano") return;
  takvimYukle(kod);
  const [sol, sag] = k.querySelectorAll(".iki-kolon > .kolon");
  if (!sol || !sag) return;
  const calisiyor = S.mesgul && S.ajanMarka === kod;
  sol.insertAdjacentHTML(calisiyor ? "beforeend" : "afterbegin", gorevFormHtml(kod) + gorevlerHtml(kod));
  sag.insertAdjacentHTML("afterbegin", takvimHtml(kod) + ozetHtml(kod));
  const t = $("#gorevMetin");
  if (t && S.gorevTaslak) t.value = S.gorevTaslak;
};

// ------------------------------------------------------------------ sohbete dosya ekleme (ataç + sürükle-bırak)
async function ekleriYerlestir(yollar) {
  const kod = S.marka;
  if (!kod || !yollar || !yollar.length) return;
  const l = (S.ekler[kod] = S.ekler[kod] || []);
  const bekleyen = yollar.map((y) => ({ kaynak: y, yukleniyor: true }));
  l.push(...bekleyen); ekCiz();
  try {
    const r = await fabrikaJson(["yukle", kod, ...yollar, "--bolum", S.bolum]);
    bekleyen.forEach((b, i) => Object.assign(b, r[i] || {}, { yukleniyor: false }));
    const hata = r.filter((x) => x.hata);
    toast(hata.length ? `${hata.length} dosya eklenemedi` : `${r.length} dosya markanın klasörüne kopyalandı`);
  } catch (e) {
    bekleyen.forEach((b) => Object.assign(b, { yukleniyor: false, hata: String(e) }));
    toast("Dosya eklenemedi: " + e);
  }
  ekCiz();
}
function ekCiz() {
  const kutu = document.querySelector(".sohbet .istek-kutu");
  if (!kutu) return;
  let el = kutu.querySelector(".ekler");
  const l = S.ekler[S.marka] || [];
  if (!l.length) { if (el) el.remove(); return; }
  if (!el) { el = document.createElement("div"); el.className = "ekler"; kutu.prepend(el); }
  el.innerHTML = l.map((x, i) => `<span class="ek ${x.hata ? "hata" : ""}" title="${esc(x.hedef || x.kaynak)}">
    ${x.yukleniyor ? '<span class="donen"></span>' : resimMi(x.hedef || "") ? `<img src="${dosyaSrc(x.hedef)}">` : ikon(videoMu(x.kaynak) ? "video" : "dosya", 14)}
    <span class="ek-ad">${esc(dosyaAdi(x.kaynak))}</span>${x.klasor ? `<small>→ ${esc(x.klasor)}/</small>` : ""}${x.hata ? `<small>${esc(x.hata)}</small>` : ""}
    <button data-eylem="ekKaldir" data-i="${i}" title="Kaldır (kopyalanan dosya klasörde kalır)">${ikon("kapat", 12)}</button></span>`).join("");
}
function ataçDugmesiEkle() {
  const alt = document.querySelector(".sohbet .kutu-alt");
  if (!alt || alt.querySelector(".atac")) return;
  alt.insertAdjacentHTML("afterbegin", `<button class="ikon-dugme atac" data-eylem="dosyaEkle" title="Dosya ekle (ya da pencereye sürükle-bırak)">${ikon("atac", 17)}</button>`);
  ekCiz();
}
new MutationObserver(() => ataçDugmesiEkle()).observe(document.body, { childList: true, subtree: true });

const _sohbetGonder = sohbetGonder;
sohbetGonder = async function (metin, gorunen) {
  const kod = S.marka;
  const l = (S.ekler[kod] || []).filter((x) => x.hedef && !x.hata);
  if (l.length && (metin || "").trim()) {
    const satirlar = l.map((x) => `- ${x.hedef}  (${x.tur} → ${x.klasor}/; kaynak: ${x.kaynak})`).join("\n");
    gorunen = (gorunen || metin.trim()) + `\n\nEkler: ${l.map((x) => dosyaAdi(x.kaynak)).join(", ")}`;
    metin = metin.trim() + `\n\n[Kullanıcının eklediği dosyalar — panel markanın klasörüne kopyaladı]\n${satirlar}\n` +
      "Dosyaları aç ve incele (görselse bak). Daha uygun bir klasöre aitse (ilham/, kurgu/<proje>/, site klasörü…) oraya taşı ya da kopyala ve nereye koyduğunu söyle; yeni bilgi içeriyorsa hafızaya işle.";
    S.ekler[kod] = [];
    ekCiz();
  }
  return _sohbetGonder(metin, gorunen);
};

T.event.listen("tauri://drag-enter", () => { if (S.ekran === "calisma" || S.marka) { S.surukleUstte = true; document.body.classList.add("dosya-ustte"); } });
T.event.listen("tauri://drag-leave", () => { S.surukleUstte = false; document.body.classList.remove("dosya-ustte"); });
T.event.listen("tauri://drag-drop", (e) => {
  S.surukleUstte = false; document.body.classList.remove("dosya-ustte");
  const yollar = (e.payload && e.payload.paths) || [];
  if (!S.marka) return toast("Önce bir marka aç; dosyalar o markanın klasörüne gider.");
  ekleriYerlestir(yollar);
});

// ------------------------------------------------------------------ eylemler
Object.assign(EYLEM, {
  mesajDoldur: (d) => { const t = $("#mesaj"); if (!t) return; t.value = d.metin; t.focus(); t.setSelectionRange(t.value.length, t.value.length); },
  siteMod: (d) => { S.siteMod = d.mod; cizTuval(); },
  siteYenile: () => { const f = $("#siteIframe"); if (f) f.src = f.src; siteYukle(S.marka, true); },
  siteSun: async () => {
    const kod = S.marka; S.siteSurer = kod; cizTuval();
    try { const r = await fabrikaJson(["site-sun", kod]); if (r.bekliyor) toast("Sunucu açılıyor; birkaç saniye sonra yenile."); }
    catch (e) { toast("Önizleme açılamadı: " + e); }
    S.siteSurer = null; await siteYukle(kod, true);
  },
  siteDurdur: async () => { try { await fabrikaJson(["site-durdur", S.marka]); } catch (e) { toast(String(e)); } siteYukle(S.marka, true); },
  takvimAy: (d) => { const b = new Date(); const a = S.takvimAy || new Date(b.getFullYear(), b.getMonth(), 1); S.takvimAy = new Date(a.getFullYear(), a.getMonth() + Number(d.yon), 1); cizTuval(); },
  takvimGun: (d) => { S.takvimGun = S.takvimGun === d.gun ? null : d.gun; cizTuval(); },
  gunePlanla: (d) => { S.gorevZaman = "ozel"; S.gorevTarih = d.gun + "T09:00"; S.gorevTaslak = ($("#gorevMetin") || {}).value || S.gorevTaslak; cizTuval(); setTimeout(() => $("#gorevMetin") && $("#gorevMetin").focus(), 50); },
  gorevZaman: (d) => { S.gorevTaslak = ($("#gorevMetin") || {}).value || ""; S.gorevZaman = d.z; cizTuval(); },
  gorevFormAc: () => { S.gorevFormAcik = !S.gorevFormAcik; cizTuval(); if (S.gorevFormAcik) setTimeout(() => $("#gorevMetin")?.focus(), 0); },
  gorevPlanla: async () => {
    const t = $("#gorevMetin"), istem = (t && t.value || "").trim();
    if (!istem) { toast("Görevi yaz: Claude ne yapsın?"); t && t.focus(); return; }
    const z = gorevZamani();
    if (!z || isNaN(z)) { toast("Zaman seç"); return; }
    const tekrar = ($("#gorevTekrar") || {}).value || "";
    if (!tekrar && z.getTime() < Date.now() - 60e3) { toast("Seçilen zaman geçmişte"); return; }
    S.gorevSurer = true; S.gorevTaslak = istem; cizTuval();
    try {
      const args = ["gorev-planla", S.marka, istem, "--zaman", yerelIso(z)];
      if (tekrar) args.push("--tekrar", tekrar);
      const model = ($("#gorevModel") || {}).value;
      if (model) { args.push("--model", model); S.gorevModel = model; }
      const g = await fabrikaJson(args);
      S.gorevTaslak = ""; S.secili = "gorev:" + g.id;
      toast(`Planlandı: ${z.toLocaleString("tr-TR", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}`);
    } catch (e) { toast("Planlanamadı: " + e); }
    S.gorevSurer = false; await takvimYukle(S.marka, true);
  },
  gorevAc: (d) => { S.secili = S.secili === "gorev:" + d.id ? null : "gorev:" + d.id; cizTuval(); },
  gorevSimdi: async (d) => { try { await fabrikaJson(["gorev-simdi", d.id]); toast("Başlatma isteği gönderildi."); } catch (e) { toast(String(e)); } setTimeout(() => takvimYukle(S.marka, true), 1500); },
  gorevIptal: async (d) => { try { await fabrikaJson(["gorev-iptal", d.id]); } catch (e) { toast(String(e)); } takvimYukle(S.marka, true); },
  gorevSil: async (d) => { try { await fabrikaJson(["gorev-sil", d.id]); } catch (e) { toast(String(e)); } takvimYukle(S.marka, true); },
  gorevSohbet: (d) => {
    const g = S.takvim[S.marka].veri.gorevler.find((x) => x.id === d.id), c = g && g.calismalar.slice(-1)[0];
    if (!c || !c.oturum) return;
    const s = { id: yeniId(), baslik: "Görev: " + g.baslik, oturum: c.oturum, z: Date.now(), mesajlar: [{ rol: "ajan", parcalar: [{ tur: "metin", metin: c.rapor || "" }], bitti: true }] };
    sohbetler(S.marka).unshift(s);
    EYLEM.sohbetAc({ id: s.id });
  },
  dosyaEkle: async () => {
    try {
      const r = await invoke("plugin:dialog|open", { options: { multiple: true, title: "Sohbete dosya ekle" } });
      if (r) ekleriYerlestir(Array.isArray(r) ? r : [r]);
    } catch (e) { toast("Dosya penceresi açılamadı: " + e); }
  },
  ekKaldir: (d) => { (S.ekler[S.marka] || []).splice(Number(d.i), 1); ekCiz(); },
});

// görev çalışırken takvimi canlı tut
setInterval(() => {
  const kod = S.marka, v = kod && S.takvim[kod];
  if (S.bolum === "pano" && v && v.veri && v.veri.gorevler.some((g) => g.durum === "calisiyor")) takvimYukle(kod, true);
}, 8000);
window.addEventListener("resize", siteOlcekle);
