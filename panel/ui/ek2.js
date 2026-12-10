// Video Fabrika paneli — Aşama 3: kullanışlı arayüz.
// Boyutlandırılabilir bölmeler (sohbet / sağ sütun, sürükle · çift tık sıfırla · Ctrl+B gizle), komut paleti (Ctrl+K),
// kısayollar, onay kartı (Claude dosya yazmadan / komut çalıştırmadan önce sorar), Pano analizi, Tasarım ve Animasyon
// bölümleri, ana sayfada bütün markaların takvimi. app.js ve ek.js'ten sonra yüklenir.

Object.assign(IKON, {
  ses: '<path d="M4 9v6h4l5 4V5L8 9H4z" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linejoin="round"/><path d="M16.5 8.5a5 5 0 0 1 0 7" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round"/>',
  kitap: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/>',
  sohbet: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.9A8 8 0 1 1 21 12z"/>',
  komut: '<path d="M9 6a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3v12a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3z"/>',
  ara: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  grafik: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  uyari: '<path d="M12 3 2 20h20zM12 10v4M12 17.5v.5"/>',
  bilgi: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
  disk: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  sutun: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
  firca: '<path d="M18.4 2.6a2 2 0 0 1 2.9 2.9L11 15.8 8.2 13zM8 14c-2.5 0-4 1.6-4 4 0 1.2-.7 2-2 2 1.2 1.3 3 2 5 2 2.8 0 5-2.2 5-5z"/>',
  karakter: '<circle cx="12" cy="7" r="4"/><path d="M4 21c0-4.4 3.6-8 8-8s8 3.6 8 8"/>',
  tablo: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M9 4v16"/>',
});

Object.assign(S, { analiz: {}, tasarimVeri: {}, animVeri: {}, genelTakvim: null, palet: null, onayBekleyen: null,
  tasarimForm: { format: "ig-gonderi", motor: "designcraft" }, animForm: { tur: "flow-gorsel", oran: "9:16", karakter: "" }, grafikTablo: false });
A.duzen = A.duzen || {};

// ================================================================== 1. Boyutlandırılabilir bölmeler
const DUZEN = { sohbet: [420, 300, 760], sag: [340, 260, 680] };
function duzenUygula() {
  const r = document.documentElement.style;
  r.setProperty("--sohbet-gen", (A.duzen.sohbet || DUZEN.sohbet[0]) + "px");
  r.setProperty("--sag-gen", (A.duzen.sag || DUZEN.sag[0]) + "px");
  document.body.classList.toggle("sohbet-gizli", !!A.duzen.sohbetGizli);
}
function tutamacEkle() {
  const s = document.querySelector(".calisma > .sohbet");
  if (s && !s.querySelector(":scope > .bolme-tut")) s.insertAdjacentHTML("beforeend", '<div class="bolme-tut" data-bolme="sohbet" title="Sürükle: genişlik · çift tık: sıfırla · Ctrl+B: gizle"></div>');
  document.querySelectorAll(".tuval-ic .iki-kolon").forEach((k) => {
    if (!k.querySelector(":scope > .bolme-tut")) k.insertAdjacentHTML("beforeend", '<div class="bolme-tut" data-bolme="sag" title="Sürükle: sağ sütun genişliği · çift tık: sıfırla"></div>');
  });
  const nav = document.querySelector(".calisma > .ikonlar");
  if (nav && !nav.querySelector(".sohbet-ac")) {
    const ev = nav.querySelector("[data-eylem='anaSayfa']");
    ev.insertAdjacentHTML("afterend", `<button class="ikon sohbet-ac ${A.duzen.sohbetGizli ? "" : "aktif"}" data-eylem="sohbetAcKapa">${ikon("sohbet")}<span class="ipucu-balon">Sohbet <kbd>Ctrl B</kbd></span></button>
      <button class="ikon" data-eylem="paletAc">${ikon("ara")}<span class="ipucu-balon">Komut paleti <kbd>Ctrl K</kbd></span></button>`);
  }
}
new MutationObserver(tutamacEkle).observe(document.body, { childList: true, subtree: true });

let bolmeSurukle = null;
document.addEventListener("pointerdown", (e) => {
  const t = e.target.closest(".bolme-tut");
  if (!t) return;
  e.preventDefault();
  t.setPointerCapture(e.pointerId);
  t.classList.add("aktif");
  document.body.classList.add("boyutlaniyor");
  bolmeSurukle = { t, tur: t.dataset.bolme, kap: t.parentElement };
});
document.addEventListener("pointermove", (e) => {
  if (!bolmeSurukle) return;
  const [, en, enc] = DUZEN[bolmeSurukle.tur];
  let w;
  if (bolmeSurukle.tur === "sohbet") {
    w = e.clientX - bolmeSurukle.kap.getBoundingClientRect().left;
    w = Math.max(en, Math.min(enc, w, window.innerWidth - 520));
  } else {
    const r = bolmeSurukle.kap.getBoundingClientRect();
    w = r.right - e.clientX - 11;
    w = Math.max(en, Math.min(enc, w, r.width - 380));
  }
  A.duzen[bolmeSurukle.tur] = Math.round(w);
  duzenUygula();
  if (typeof siteOlcekle === "function") siteOlcekle();
});
document.addEventListener("pointerup", () => {
  if (!bolmeSurukle) return;
  bolmeSurukle.t.classList.remove("aktif");
  document.body.classList.remove("boyutlaniyor");
  bolmeSurukle = null;
  ayarKaydet(); sekmeCizgisi(false);
});
document.addEventListener("dblclick", (e) => {
  const t = e.target.closest(".bolme-tut");
  if (!t) return;
  delete A.duzen[t.dataset.bolme]; duzenUygula(); ayarKaydet();
  if (typeof siteOlcekle === "function") siteOlcekle();
});
function sohbetAcKapa() {
  A.duzen.sohbetGizli = !A.duzen.sohbetGizli; ayarKaydet(); duzenUygula();
  document.querySelector(".sohbet-ac")?.classList.toggle("aktif", !A.duzen.sohbetGizli);
  setTimeout(() => { sekmeCizgisi(false); if (typeof siteOlcekle === "function") siteOlcekle(); if (!A.duzen.sohbetGizli) $("#mesaj")?.focus(); }, 30);
}

// ================================================================== 2. Komut paleti + kısayollar
const trKucuk = (s) => String(s || "").toLocaleLowerCase("tr").replace(/[çğıöşüâî]/g, (c) => ({ ç: "c", ğ: "g", ı: "i", ö: "o", ş: "s", ü: "u", â: "a", î: "i" }[c]));
function eslesme(metin, sorgu) {
  if (!sorgu) return 1;
  const m = trKucuk(metin), q = trKucuk(sorgu).trim();
  const i = m.indexOf(q);
  if (i >= 0) return 100 - i + (i === 0 || m[i - 1] === " " ? 30 : 0);
  let j = 0, puan = 0, son = -2;
  for (let k = 0; k < m.length && j < q.length; k++) if (m[k] === q[j]) { puan += k === son + 1 ? 3 : 1; son = k; j++; }
  return j === q.length ? puan : 0;
}
function paletOgeleri() {
  const l = [];
  const ekle = (grup, ad, alt, ik, f, kisayol) => l.push({ grup, ad, alt, ik, f, kisayol });
  const m = markaBul(S.marka);
  S.markalar.forEach((x) => ekle("Markalar", x.ad, x.sehir || x.kod, "pano", () => git(x.kod, S.ekran === "calisma" ? S.bolum : "pano")));
  if (m) BOLUMLER.forEach(([k, ad], i) => ekle("Bölümler", ad, m.kisa_ad || m.ad, k, () => { if (S.ekran !== "calisma") git(S.marka, k); else EYLEM.bolum({ bolum: k }); }, i < 9 ? `Ctrl ${i + 1}` : ""));
  ekle("Eylemler", "Ana sayfa", "Bütün markalar ve takvim", "ev", () => EYLEM.anaSayfa());
  if (m) {
    ekle("Eylemler", "Yeni sohbet", m.kisa_ad || m.ad, "arti", () => EYLEM.yeniSohbet(), "Ctrl N");
    ekle("Eylemler", A.duzen.sohbetGizli ? "Sohbeti göster" : "Sohbeti gizle", "Tuvale daha çok yer", "sohbet", sohbetAcKapa, "Ctrl B");
    ekle("Eylemler", "Geçmiş sohbetler", "", "gecmis", () => EYLEM.gecmisAc());
    ekle("Eylemler", "Claude'a görev planla", "Saat seç, zamanı gelince kendisi çalışsın", "saat", () => { if (S.bolum !== "pano") EYLEM.bolum({ bolum: "pano" }); setTimeout(() => $("#gorevMetin")?.focus(), 250); });
    ekle("Eylemler", "Sohbete dosya ekle", "Markanın klasörüne kopyalanır", "atac", () => EYLEM.dosyaEkle());
    ekle("Eylemler", "Marka klasörünü aç", m.klasor, "klasor", () => EYLEM.klasorAc({ yol: m.klasor }));
    ekle("Eylemler", "Siteyi yerelde aç", "Web sitesi önizlemesi", "site", () => { git(S.marka, "site"); setTimeout(() => EYLEM.siteSun(), 300); });
  }
  ekle("Eylemler", "Ayarlar", "", "ayar", () => EYLEM.ayarlarAc({}), "Ctrl ,");
  YETKILER.forEach(([k, ad, not]) => ekle("Yetki", "Yetki: " + ad, not, "kalkan", () => { EYLEM.yetkiSec({ yetki: k }); toast("Yetki: " + ad); }));
  SAGLAYICILAR[0].modeller.forEach((x) => ekle("Model", "Model: Claude " + x.ad, x.not, "kivilcim", () => EYLEM.modelSec({ model: x.id })));
  if (m) (ONERILER[S.bolum] || ONERILER.pano).forEach(([t, a]) => ekle("Claude'a yaptır", t.replace(/: $/, "…"), a, "gonder", () => /: $/.test(t) ? EYLEM.mesajDoldur({ metin: t }) : sohbetGonder(t)));
  return l;
}
function paletAc() {
  if (S.palet) return paletKapat();
  S.palet = { q: "", i: 0, l: [] };
  document.body.insertAdjacentHTML("beforeend", `<div class="palet-ort" data-eylem="paletKapat"><div class="palet" data-eylem="yut">
    <div class="palet-ara">${ikon("ara", 18)}<input id="paletGirdi" placeholder="Marka, bölüm, eylem ara… ya da Claude'a yaz" autocomplete="off" spellcheck="false"><kbd>Esc</kbd></div>
    <div class="palet-liste" id="paletListe"></div>
    <div class="palet-alt"><span><kbd>↑</kbd><kbd>↓</kbd> seç</span><span><kbd>Enter</kbd> çalıştır</span><span><kbd>Ctrl B</kbd> sohbet</span><span><kbd>Ctrl 1–8</kbd> bölüm</span><span><kbd>Ctrl N</kbd> yeni sohbet</span></div>
  </div></div>`);
  paletCiz();
  setTimeout(() => $("#paletGirdi")?.focus(), 10);
}
function paletKapat() { document.querySelector(".palet-ort")?.remove(); S.palet = null; }
function paletCiz() {
  const p = S.palet, kutu = $("#paletListe");
  if (!p || !kutu) return;
  let l = paletOgeleri().map((o) => ({ ...o, puan: Math.max(eslesme(o.ad, p.q), eslesme(o.alt, p.q) * 0.6, eslesme(o.grup, p.q) * 0.4) })).filter((o) => o.puan > 0);
  if (p.q) l.sort((a, b) => b.puan - a.puan);
  l = l.slice(0, 40);
  if (p.q.trim() && S.marka) l.push({ grup: "Claude", ad: `“${p.q.trim()}”`, alt: `${(markaBul(S.marka) || {}).kisa_ad || ""} sohbetine gönder`, ik: "gonder", f: () => { if (S.ekran !== "calisma") git(S.marka, "pano"); setTimeout(() => sohbetGonder(p.q.trim()), 50); } });
  p.l = l; p.i = Math.min(p.i, Math.max(0, l.length - 1));
  let grup = "";
  kutu.innerHTML = l.map((o, i) => {
    const bas = !p.q && o.grup !== grup ? `<div class="palet-grup">${esc((grup = o.grup))}</div>` : "";
    return `${bas}<button class="palet-oge ${i === p.i ? "secili" : ""}" data-eylem="paletSec" data-i="${i}">${ikon(o.ik, 16)}<span class="po-ad">${esc(o.ad)}</span><span class="po-alt">${esc(o.alt || "")}</span>${o.kisayol ? `<kbd>${esc(o.kisayol)}</kbd>` : ""}</button>`;
  }).join("") || '<div class="palet-bos">Sonuç yok</div>';
  kutu.querySelector(".secili")?.scrollIntoView({ block: "nearest" });
}
function paletCalistir(i) { const o = S.palet && S.palet.l[i]; paletKapat(); if (o) o.f(); }
document.addEventListener("input", (e) => { if (e.target.id === "paletGirdi" && S.palet) { S.palet.q = e.target.value; S.palet.i = 0; paletCiz(); } });
document.addEventListener("mousemove", (e) => {
  const b = e.target.closest && e.target.closest(".palet-oge");
  if (b && S.palet && Number(b.dataset.i) !== S.palet.i) { S.palet.i = Number(b.dataset.i); document.querySelectorAll(".palet-oge").forEach((x) => x.classList.toggle("secili", x === b)); }
});
document.addEventListener("keydown", (e) => {
  const ctrl = e.ctrlKey || e.metaKey;
  if (S.palet) {
    if (e.key === "Escape") { e.preventDefault(); e.stopImmediatePropagation(); return paletKapat(); }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); S.palet.i = (S.palet.i + (e.key === "ArrowDown" ? 1 : -1) + S.palet.l.length) % Math.max(1, S.palet.l.length); return paletCiz(); }
    if (e.key === "Enter") { e.preventDefault(); e.stopImmediatePropagation(); return paletCalistir(S.palet.i); }
  }
  if (!ctrl || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k === "k" || k === "p") { e.preventDefault(); return paletAc(); }
  if (S.ekran !== "calisma") return;
  if (k === "b") { e.preventDefault(); return sohbetAcKapa(); }
  if (k === "n") { e.preventDefault(); EYLEM.yeniSohbet(); return setTimeout(() => $("#mesaj")?.focus(), 30); }
  if (k === "l") { e.preventDefault(); if (A.duzen.sohbetGizli) sohbetAcKapa(); return $("#mesaj")?.focus(); }
  if (k === ",") { e.preventDefault(); return EYLEM.ayarlarAc({}); }
  if (/^[1-9]$/.test(k) && BOLUMLER[Number(k) - 1]) { e.preventDefault(); return EYLEM.bolum({ bolum: BOLUMLER[Number(k) - 1][0] }); }
}, true);

// ================================================================== 3. Onay kartı
function onayOzeti(arac, g) {
  g = g || {};
  const yol = g.file_path || g.path || g.notebook_path || "";
  const komut = g.command || "";
  const proje = (y) => /^d:[\\/]desktop[\\/]videofabrika[\\/]/i.test(y);
  let fiil, hedef = "", onizleme = "", dikkat = "";
  if (arac === "Write") { fiil = "Dosya yazmak istiyor"; hedef = yol; onizleme = String(g.content || "").split("\n").slice(0, 14).join("\n"); }
  else if (arac === "Edit" || arac === "MultiEdit") {
    fiil = "Dosyayı düzenlemek istiyor"; hedef = yol;
    const d = g.edits ? g.edits[0] || {} : g;
    onizleme = String(d.old_string || "").split("\n").slice(0, 6).map((s) => "− " + s).join("\n") + "\n" + String(d.new_string || "").split("\n").slice(0, 8).map((s) => "+ " + s).join("\n");
  } else if (arac === "Bash" || arac === "PowerShell") {
    fiil = "Komut çalıştırmak istiyor"; hedef = g.description || ""; onizleme = komut;
    if (/\b(rm\s+-r|Remove-Item|del\s|rmdir|format|git\s+push|git\s+commit|npm\s+publish|netlify\s+deploy|wrangler|Stop-Process|taskkill)\b/i.test(komut)) dikkat = "Silme, yayın ya da süreç durdurma içeriyor";
  } else if (arac === "Skill") { fiil = "Skill kullanmak istiyor"; hedef = g.skill || ""; }
  else if (arac.startsWith("mcp__")) { const p = arac.split("__"); fiil = `${p[1]} bağlayıcısını kullanmak istiyor`; hedef = (p[2] || "").replace(/[_-]/g, " "); onizleme = JSON.stringify(g, null, 1).slice(0, 600); }
  else { fiil = `${arac} aracını kullanmak istiyor`; onizleme = JSON.stringify(g, null, 1).slice(0, 600); }
  if (yol && !proje(yol)) dikkat = dikkat || "Video Fabrika klasörünün dışında (site projesi ya da kullanıcı dosyası)";
  return { fiil, hedef, onizleme, dikkat };
}
const ARAC_KISA = { Write: "dosya yazma", Edit: "dosya düzenleme", MultiEdit: "dosya düzenleme", Bash: "komut", PowerShell: "komut" };
function onayKartHtml(p, tuvalde = false) {
  const o = onayOzeti(p.arac, p.girdi);
  if (p.durum !== "bekliyor") {
    const K = { izin: ["tik", "İzin verildi"], hep: ["tik", "Bu oturumda hep izinli"], red: ["kapat", "Reddedildi"] }[p.durum] || ["bilgi", p.durum];
    return `<div class="onay-kart karar-${p.durum}">${ikon(K[0], 14)}<span><b>${K[1]}</b> · ${esc(o.fiil.replace(" istiyor", "").replace("mak", "ma").replace("mek", "me"))}${o.hedef ? ` · <span class="mono">${esc(kisa(dosyaAdi(o.hedef) || o.hedef, 60))}</span>` : ""}</span></div>`;
  }
  return `<div class="onay-kart bekliyor ${tuvalde ? "tuvalde" : ""}" data-onay="${esc(p.id)}">
    <div class="onay-bas">${ikon("kalkan", 16)}<b>Claude izin istiyor</b>${o.dikkat ? `<span class="rozet kotu">${ikon("uyari", 12)} ${esc(o.dikkat)}</span>` : ""}</div>
    <div class="onay-ne">${esc(o.fiil)}${o.hedef ? `<div class="mono onay-hedef" title="${esc(o.hedef)}">${esc(o.hedef)}</div>` : ""}</div>
    ${o.onizleme ? `<pre class="onay-onizleme">${esc(o.onizleme)}</pre>` : ""}
    <input class="girdi onay-not" placeholder="Not (isteğe bağlı — reddederken nedenini yaz)">
    <div class="dugme-sira">
      <button class="ana-dugme kucuk" data-eylem="onayVer" data-id="${esc(p.id)}" data-karar="izin">${ikon("tik", 14)} İzin ver</button>
      <button class="kucuk-dugme" data-eylem="onayVer" data-id="${esc(p.id)}" data-karar="hep" title="Bu sohbet açık kaldıkça ${esc(p.arac)} bir daha sorulmaz">Bu oturumda hep (${esc(ARAC_KISA[p.arac] || p.arac)})</button>
      <button class="kucuk-dugme tehlike" data-eylem="onayVer" data-id="${esc(p.id)}" data-karar="red">${ikon("kapat", 14)} Reddet</button>
    </div></div>`;
}
const _baslikAsil = document.title;
function onayOlayIsle(o) {
  if (o.tur !== "onay_iste" && o.tur !== "onay_sonuc") {
    if (["bitti", "kapandi", "hata"].includes(o.tur) && S.onayBekleyen) {
      S.onayBekleyen = null;
      document.title = _baslikAsil;
    }
    return false;
  }
  const msj = S.aktifMsj, kod = S.ajanMarka;
  if (o.tur === "onay_iste") {
    const p = { tur: "onay", id: o.id, arac: o.arac, girdi: o.girdi, aciklama: o.aciklama, durum: "bekliyor" };
    if (msj) msj.parcalar.push(p);
    S.onayBekleyen = { ...p, kod };
    document.title = "● Onay bekliyor — " + _baslikAsil;
    if (kod !== S.marka || S.ekran !== "calisma") toast(`${(markaBul(kod) || {}).kisa_ad || kod}: Claude izin bekliyor`);
  } else {
    if (msj) msj.parcalar.forEach((x) => { if (x.tur === "onay" && x.id === o.id) x.durum = o.karar; });
    if (S.onayBekleyen && S.onayBekleyen.id === o.id) S.onayBekleyen = null;
    document.title = _baslikAsil;
  }
  if (kod) sohbetKaydet(kod);
  cizSohbet(); cizTuval();
  return true;
}
const _mesajHtml = mesajHtml;
mesajHtml = function (msj) {
  if (msj.rol !== "ajan" || !msj.parcalar.some((p) => p.tur === "onay")) return _mesajHtml(msj);
  const yeni = msj._yeni ? " yeni" : "";
  delete msj._yeni;
  const ic = msj.parcalar.map((p) => {
    if (p.tur === "metin") return `<div class="md">${md(p.metin)}</div>`;
    if (p.tur === "onay") return onayKartHtml(p);
    if (p.tur === "arac") {
      const e = aracEtiket(p.ad, p.girdi);
      const isaret = p.durum === "surer" ? '<span class="donen"></span>' : p.durum === "hata" ? "✕" : "✓";
      return `<div class="arac-cip ${p.durum}">${isaret}<span class="yazi"><b>${esc(e.b)}</b>${e.a ? " · " + esc(e.a) : ""}</span></div>`;
    }
    return "";
  }).join("");
  const yaziyor = !msj.bitti && S.mesgul && msj === S.aktifMsj && !S.onayBekleyen ? `<div class="yaziyor"><b></b><b></b><b></b></div>` : "";
  const alt = msj.bitti && msj.sure ? `<div class="sure">${msj.sure} sn${msj.adim ? " · " + msj.adim + " adım" : ""}</div>` : msj.durdu ? `<div class="sure">durduruldu</div>` : "";
  const imza = msj.model && saglayiciBul(msj.model) !== "claude" ? esc(modelAdi(msj.model)) : msj.model ? `Claude <span>· ${esc(modelAdi(msj.model))}${msj.caba ? " · " + esc(cabaAdi(msj.caba)) : ""}</span>` : "Claude";
  return `<div class="msj ajan${yeni}"><div class="imza"><i></i>${imza}</div>${ic}${yaziyor}${alt}</div>`;
};
// tuvalde de (Pano, Web sitesi, Tasarım …): canlı kartın üstünde
const _canliHtml = canliHtml;
canliHtml = function (kod) {
  const b = S.onayBekleyen && S.onayBekleyen.kod === kod ? onayKartHtml(S.onayBekleyen, true) : "";
  const sg = SAGLAYICILAR.find((x) => x.id === (S.ajanSaglayici || "claude"));
  return b + _canliHtml(kod).replace("<b>Claude çalışıyor</b>", `<b>${esc(sg && sg.id !== "claude" ? sg.ad : "Claude")} çalışıyor</b>`);
};
const _durdur2 = durdur;
durdur = async function () {
  if (S.aktifMsj) S.aktifMsj.parcalar.forEach((x) => { if (x.tur === "onay" && x.durum === "bekliyor") x.durum = "red"; });
  S.onayBekleyen = null; document.title = _baslikAsil;
  return _durdur2();
};

// ================================================================== 4. Pano analizi
async function analizYukle(kod, zorla = false) {
  const v = S.analiz[kod];
  if (v && v.yukleniyor) return;
  if (v && !zorla && Date.now() - v.zaman < 30000) return;
  S.analiz[kod] = Object.assign(v || {}, { yukleniyor: true });
  try { S.analiz[kod] = { veri: await fabrikaJson(["analiz-pano", kod]), zaman: Date.now() }; }
  catch (e) { S.analiz[kod] = { veri: null, hata: String(e), zaman: Date.now() }; }
  if (S.marka === kod && S.bolum === "pano") cizTuval();
}
const SERI = [["video", "Video", "#338ced"], ["tasarim", "Tasarım", "#e76624"], ["site", "Site", "#00a888"], ["analiz", "Analiz", "#d28e05"], ["gorev", "Görev", "#e24d8b"]];
const DURUM_IK = { iyi: ["tik", "iyi"], uyari: ["uyari", "uyari"], kotu: ["uyari", "kotu"], bilgi: ["bilgi", ""] };
const sayi = (n) => Number(n || 0).toLocaleString("tr-TR");
function farkHtml(simdi, once) {
  if (!once && !simdi) return '<span class="fark">—</span>';
  if (!once) return '<span class="fark">ilk 30 gün</span>';
  const d = simdi - once;
  return `<span class="fark ${d > 0 ? "art" : d < 0 ? "az" : ""}">${d > 0 ? "▲ +" : d < 0 ? "▼ " : ""}${d === 0 ? "aynı" : sayi(d)} <small>önceki 30 güne göre</small></span>`;
}
function kpiHtml(a, kod) {
  const u = a.uretim, top = SERI.reduce((t, [k]) => t + u[k]["30"], 0), once = SERI.reduce((t, [k]) => t + u[k].onceki30, 0);
  const kal = a.kalite, kalTop = kal["GEÇTİ"] + kal["BAK"] + kal["GEÇMEDİ"];
  const h = a.hafiza, s = a.site, g = a.gorev;
  const kutu = (eylem, ik, baslik, buyuk, alt, durum = "") => `<button class="kpi ${durum}" ${eylem}>
    <span class="kpi-bas">${ikon(ik, 15)} ${baslik}</span><span class="kpi-sayi">${buyuk}</span><span class="kpi-alt">${alt}</span></button>`;
  const dur = (d, metin) => d ? `<span class="durum-etiket ${DURUM_IK[d][1]}">${ikon(DURUM_IK[d][0], 12)} ${metin}</span>` : metin;
  return `<div class="kpi-serit">
    ${kutu("", "grafik", "Üretim · 30 gün", sayi(top), farkHtml(top, once) + `<span class="kpi-dokum">${SERI.filter(([k]) => u[k]["30"]).map(([k, ad]) => `${sayi(u[k]["30"])} ${ad.toLocaleLowerCase("tr")}`).join(" · ") || "kayıt yok"}</span>`)}
    ${kutu('data-eylem="bolum" data-bolum="hafiza"', "kitap", "Hafıza sağlığı", `${h.puan}<small>/100</small>`,
      `<span class="metre"><i style="width:${h.puan}%"></i></span>` + dur(h.bekleyen.length ? "uyari" : h.eksik.length ? "uyari" : "iyi", h.bekleyen.length ? `${h.bekleyen.length} bilgi onay bekliyor` : h.eksik.length ? `eksik: ${h.eksik.join(", ")}` : "eksik yok"))}
    ${kutu("", "kontrol", "Kalite kapısı", kalTop ? `%${Math.round(100 * kal["GEÇTİ"] / kalTop)}` : "—",
      kalTop ? dur(kal["GEÇMEDİ"] ? "kotu" : kal["BAK"] ? "uyari" : "iyi", `${kal["GEÇTİ"]} geçti · ${kal["BAK"]} bak · ${kal["GEÇMEDİ"]} geçmedi`) : "henüz denetlenen çıktı yok")}
    ${s ? kutu('data-eylem="bolum" data-bolum="site"', "site", "Web sitesi", sayi(s.acik_is) + "<small> açık iş</small>",
      dur(s.degisen ? "uyari" : "iyi", s.degisen ? `${sayi(s.degisen)} kaydedilmemiş değişiklik` : "temiz") + (s.son_commit ? `<span class="kpi-dokum">son kayıt ${esc(tarihYaz(s.son_commit))}</span>` : ""))
      : kutu('data-eylem="bolum" data-bolum="site"', "site", "Web sitesi", "—", "site projesi tanımlı değil")}
    ${kutu('data-eylem="kpiGorev"', "saat", "Zamanlanmış görevler", sayi(g.planli) + "<small> planlı</small>",
      (g.siradaki ? `<span class="kpi-dokum">sıradaki: ${esc(kisa(g.siradaki.baslik, 34))} · ${esc(new Date(g.siradaki.zaman).toLocaleString("tr-TR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }))}</span>` : "") +
      dur(g.hatali ? "kotu" : g.basarili ? "iyi" : "", `${g.basarili} teslim · ${g.hatali} hata`))}
    ${kutu(`data-eylem="klasorAc" data-yol="${esc((markaBul(kod) || {}).klasor || "")}"`, "disk", "Malzeme ve disk", boyutYaz(a.disk.bayt),
      `<span class="kpi-dokum">${sayi(a.disk.dosya)} dosya · ${Object.entries(a.malzeme).filter(([, n]) => n).map(([k, n]) => `${n} ${k === "cekimler" ? "çekim" : k === "gorseller" ? "görsel" : k === "muzik" ? "müzik" : k === "fontlar" ? "font" : "ilham"}`).join(" · ") || "malzeme yok"}</span>`)}
  </div>`;
}
function grafikHtml(a) {
  const H = a.haftalar, toplam = (w) => SERI.reduce((t, [k]) => t + w[k], 0);
  const enCok = Math.max(...H.map(toplam));
  const ustSinir = enCok <= 4 ? 4 : enCok <= 10 ? 10 : Math.ceil(enCok / 10) * 10;
  const ay = (iso) => new Date(iso + "T12:00").toLocaleDateString("tr-TR", { day: "numeric", month: "short" });
  const bas = `<h3>${ikon("grafik", 16)} Haftalık üretim <span class="sag cok-soluk">son 12 hafta · hafıza notları hariç
    <button class="kucuk-dugme ${S.grafikTablo ? "aktif" : ""}" data-eylem="grafikTablo" title="Tablo görünümü">${ikon("tablo", 14)}</button></span></h3>`;
  const lejant = `<div class="g-lejant">${SERI.map(([k, ad, r]) => `<span><i style="background:${r}"></i>${ad}</span>`).join("")}</div>`;
  if (!enCok) return `<div class="kart grafik-kart">${bas}<div class="bos-durum">${ikon("grafik", 22)}<b>Son 12 haftada üretim kaydı yok</b><span>Video, tasarım, site değişikliği ve analizler burada haftalara göre görünür.</span></div></div>`;
  if (S.grafikTablo) {
    return `<div class="kart grafik-kart">${bas}<div class="tablo-kap"><table class="veri-tablo"><thead><tr><th>Hafta</th>${SERI.map(([, ad]) => `<th>${ad}</th>`).join("")}<th>Hafıza</th><th>Toplam</th></tr></thead>
      <tbody>${H.map((w) => `<tr><td>${ay(w.bas)}</td>${SERI.map(([k]) => `<td>${w[k] || ""}</td>`).join("")}<td class="cok-soluk">${w.hafiza || ""}</td><td><b>${toplam(w) || ""}</b></td></tr>`).join("")}</tbody></table></div></div>`;
  }
  const sutunlar = H.map((w, i) => {
    const t = toplam(w);
    const parcalar = SERI.filter(([k]) => w[k]).map(([k, , r]) => `<i style="height:${(100 * w[k]) / ustSinir}%;background:${r}"></i>`).reverse().join("");
    return `<div class="g-sutun" data-hafta="${i}"><div class="g-yigin">${t ? `<span class="g-deger">${t}</span>` : ""}${parcalar}</div><span class="g-x">${i % 2 === 0 || i === 11 ? ay(w.bas) : ""}</span></div>`;
  }).join("");
  return `<div class="kart grafik-kart">${bas}${lejant}
    <div class="g-alan"><div class="g-y"><span>${ustSinir}</span><span>${ustSinir / 2}</span><span>0</span></div>
      <div class="g-plot"><div class="g-izgara"><i></i><i></i><i></i></div><div class="g-sutunlar">${sutunlar}</div><div class="g-ipucu" id="gIpucu"></div></div></div></div>`;
}
document.addEventListener("mouseover", (e) => {
  const s = e.target.closest && e.target.closest(".g-sutun");
  const ip = $("#gIpucu");
  if (!ip) return;
  if (!s) { ip.classList.remove("acik"); return; }
  const a = S.analiz[S.marka] && S.analiz[S.marka].veri;
  if (!a) return;
  const w = a.haftalar[Number(s.dataset.hafta)];
  const son = new Date(w.bas + "T12:00"); son.setDate(son.getDate() + 6);
  ip.innerHTML = `<b>${new Date(w.bas + "T12:00").toLocaleDateString("tr-TR", { day: "numeric", month: "short" })} – ${son.toLocaleDateString("tr-TR", { day: "numeric", month: "short" })}</b>
    ${SERI.map(([k, ad, r]) => `<div><i style="background:${r}"></i>${ad}<span>${w[k]}</span></div>`).join("")}<div class="cok-soluk"><i></i>Hafıza notu<span>${w.hafiza}</span></div>`;
  const p = s.parentElement.getBoundingClientRect(), r = s.getBoundingClientRect();
  ip.style.left = Math.min(p.width - 170, Math.max(0, r.left - p.left + r.width / 2 - 80)) + "px";
  ip.classList.add("acik");
});
function bekleyenlerHtml(a, kit) {
  // "Sıradaki adımlar" + "Onay bekleyenler" + hafızadaki onay notu → tek gelen kutusu
  const k = (kit && kit._kaynaklar) || {};
  // kaynak: analizdeki bekleyen listesi (KPI ile aynı sayı); açıklama marka kitinden
  const bek = (a.hafiza && a.hafiza.bekleyen) || [];
  const onay = bek.length ? bek.map((x) => [x, k[x] || Object.entries(k).find(([y]) => y.startsWith(x + ".") || x.startsWith(y + "."))?.[1] || "kaynağı onay bekliyor"])
    : Object.entries(k).filter(([, d]) => /onay[ıi]? bekl|doğrulanmadı|doğrulanacak|doğrulat|tahmin/i.test(d));
  const l = (a.oneriler || []).filter(([, baslik]) => !(onay.length && /onay bekl/i.test(baslik)));
  const onaySatir = onay.map(([alan, d]) => `<div class="sirada"><span class="durum-etiket uyari">${ikon("uyari", 13)}</span>
      <span class="sirada-ad"><b class="mono">${esc(alan)}</b><small>${esc(kisa(d, 110))}</small></span>
      <button class="kucuk-dugme" data-eylem="oneri" data-metin="${esc(`«${alan}» bilgisi onay bekliyor (${d}). Bana ne olduğunu göster, doğrulayalım.`)}">${ikon("tik", 13)} Doğrula</button></div>`).join("");
  const toplam = onay.length + l.length;
  return `<div class="kart sirada-kart"><h3>${ikon("kivilcim", 16)} Sende bekleyenler ${toplam ? `<span class="rozet-sayi">${toplam}</span>` : ""}</h3>
    ${onaySatir}${l.map(([d, baslik, istem]) => `<div class="sirada"><span class="durum-etiket ${DURUM_IK[d][1]}">${ikon(DURUM_IK[d][0], 13)}</span><span class="sirada-ad">${esc(baslik)}</span>
      <button class="kucuk-dugme" data-eylem="oneri" data-metin="${esc(istem)}" title="${esc(istem)}">${ikon("gonder", 13)} Yaptır</button></div>`).join("")}
    ${toplam ? "" : `<div class="bos-durum kucuk">${ikon("tik", 20)}<b>Her şey yolunda</b><span>Açık iş, eksik bilgi ya da hatalı çıktı yok.</span></div>`}</div>`;
}
function hafizaSaglikHtml(a) {
  const h = a.hafiza, ad = { kimlik: "Kimlik", stil: "Stil", ton: "Ton", kurallar: "Kurallar", ogrenilenler: "Öğrenilenler" };
  const enCok = Math.max(1, ...Object.values(h.dosyalar));
  return `<div class="kart"><h3>${ikon("kitap", 16)} Hafıza <span class="sag"><a data-eylem="bolum" data-bolum="hafiza">aç</a></span></h3>
    <div class="cubuk-liste">${Object.entries(h.dosyalar).map(([k, n]) => `<div class="cl-satir"><span>${ad[k]}</span><span class="cl-iz"><i style="width:${(100 * n) / enCok}%"></i></span><b>${n}</b></div>`).join("")}</div>
    <div class="cok-soluk kucuk-not">satır sayısı · ${h.analiz} analiz${h.son_analiz ? ` (son ${esc(tarihYaz(h.son_analiz))})` : ""}${h.son_degisiklik ? ` · son güncelleme ${esc(tarihYaz(h.son_degisiklik * 1000))}` : ""}</div>
</div>`;
}
function kaliteKartHtml(a) {
  if (!a.kalite_son.length) return "";
  const D = { "GEÇTİ": ["iyi", "tik"], "BAK": ["uyari", "uyari"], "GEÇMEDİ": ["kotu", "uyari"] };
  return `<div class="kart"><h3>${ikon("kontrol", 16)} Kalite kapısı <span class="sag cok-soluk">son denetimler</span></h3>
    ${a.kalite_son.map((k) => `<button class="dosya" data-eylem="dosyaAc" data-yol="${esc(k.yol)}">${ikon(videoMu(k.yol) ? "video" : "dosya", 15)}<span>${esc(dosyaAdi(k.yol))}</span>
      <span class="durum-etiket ${D[k.durum][0]}" style="margin-left:auto">${ikon(D[k.durum][1], 12)} ${esc(k.durum)}</span></button>`).join("")}</div>`;
}
function cizPano(k, kod) {
  takvimYukle(kod); analizYukle(kod);
  const m = markaBul(kod) || {}, kit = S.kit[kod];
  const v = S.analiz[kod], a = v && v.veri;
  // Linear ilkesi: tek "sende bekleyenler" kutusu, kopya kart yok; yapı hissedilsin, görünmesin.
  const ust = a ? kpiHtml(a, kod)
    : `<div class="kpi-serit">${'<div class="kpi iskelet"></div>'.repeat(6)}</div>${v && v.hata ? `<div class="uyari-kutu">${esc(v.hata)}</div>` : ""}`;
  const calisiyor = S.mesgul && S.ajanMarka === kod;
  const satir1 = `<div class="pano-izgara">${hatHtml(kod)}${a ? bekleyenlerHtml(a, kit) : '<div class="kart iskelet-kart"></div>'}</div>`;
  const satir2 = `<div class="pano-izgara">${a ? grafikHtml(a) : '<div class="kart iskelet-kart"></div>'}<div>${takvimHtml(kod)}${S.gorevFormAcik ? gorevFormHtml(kod) : ""}</div></div>`;
  const sol = (calisiyor ? isPanosuSol(kod) : "") + gorevlerHtml(kod) + (calisiyor ? "" : isPanosuSol(kod));
  const sag = (a ? kaliteKartHtml(a) + hafizaSaglikHtml(a) : "") + kitHtml(kit, m);
  // alt bölüm: sol boşsa (iş yok, görev yok) kartlar tek ızgarada yan yana; boş sütun bırakma
  const alt = sol.trim() ? `<div class="iki-kolon"><div class="kolon">${sol}</div><div class="kolon">${sag}</div></div>` : `<div class="kart-izgara">${sag}</div>`;
  k.innerHTML = `<div class="pano">${ust}${calisiyor ? alt + satir1 + satir2 : satir1 + satir2 + alt}</div>`;
  const t = $("#gorevMetin");
  if (t && S.gorevTaslak) t.value = S.gorevTaslak;
  onizlemeYerlestir(); fazla(k);
  if (!kit) kitAl(kod).then(() => S.marka === kod && S.bolum === "pano" && cizTuval());
}
const _cizIsPanosu2 = cizIsPanosu;
cizIsPanosu = function (k, kod) {
  if (S.bolum === "pano") return cizPano(k, kod);
  if (S.bolum === "tasarim") return cizTasarim(k, kod);
  if (S.bolum === "animasyon") return cizAnimasyon(k, kod);
  return _cizIsPanosu2(k, kod);
};

// ================================================================== 5. Tasarım bölümü
const FORMATLAR = [["ig-gonderi", "Instagram gönderisi", "1080×1350"], ["ig-hikaye", "Hikâye / reels kapağı", "1080×1920"], ["kare", "Kare gönderi", "1080×1080"],
  ["a5", "A5 broşür", "148×210 mm"], ["a4", "A4 afiş", "210×297 mm"], ["menu", "Menü", "A4 / A3"], ["kartvizit", "Kartvizit", "85×55 mm"], ["buyuk", "Büyük afiş", "50×70 cm"]];
const MOTORLAR = [["designcraft", "Baskıya hazır PDF", "DesignCraft · taşma payı, kesim işareti, gömülü font"], ["canva", "Canva'da düzenlenebilir", "Canva hesabında açılır, sonra sen de düzenlersin"]];
async function bolumVeriYukle(depo, komut, kod, bolum, zorla = false) {
  const v = depo[kod];
  if (v && v.yukleniyor) return;
  if (v && !zorla && Date.now() - v.zaman < 20000) return;
  depo[kod] = Object.assign(v || {}, { yukleniyor: true });
  try { depo[kod] = { veri: await fabrikaJson([komut, kod]), zaman: Date.now() }; }
  catch (e) { depo[kod] = { veri: null, hata: String(e), zaman: Date.now() }; }
  if (S.marka === kod && S.bolum === bolum) cizTuval();
}
function stilKartHtml(kod, baslik) {
  const yol = `hafiza/stil.md#${baslik}`, metin = S.metin[kod + "::" + yol];
  if (metin === undefined) dugumAl(kod, yol).then(() => S.marka === kod && cizTuval());
  return `<div class="kart"><h3>${esc(baslik)} tarzı <span class="sag cok-soluk mono" style="font-size:11px">stil.md#${esc(baslik)}</span></h3>
    ${metin === undefined ? '<span class="donen"></span>' : `<div class="md metin-blok katlanir">${md(metin.replace(/^##[^\n]*\n/, "")) || '<span class="cok-soluk">Henüz yazılmadı — Claude öğrendikçe dolacak.</span>'}</div>`}</div>`;
}
function secimCipleri(liste, secili, eylem) {
  return liste.map(([k, ad, alt]) => `<button class="secim ${secili === k ? "aktif" : ""}" data-eylem="${eylem}" data-k="${k}"><b>${esc(ad)}</b>${alt ? `<small>${esc(alt)}</small>` : ""}</button>`).join("");
}
function tasarimFormHtml() {
  const f = S.tasarimForm;
  return `<div class="kart uret-kart"><h3>${ikon("firca", 16)} Yeni tasarım <span class="sag cok-soluk">font, renk ve tarz hafızadan</span></h3>
    <div class="alt-baslik">Biçim</div><div class="secim-izgara">${secimCipleri(FORMATLAR, f.format, "tasarimFormat")}</div>
    <div class="alt-baslik">Nerede</div><div class="secim-izgara iki">${secimCipleri(MOTORLAR, f.motor, "tasarimMotor")}</div>
    <textarea id="tasarimBrief" class="girdi" rows="3" placeholder="${esc(/klinik|sağlık|diş/i.test((markaBul(S.marka) || {}).sektor || "") ? "Ne anlatsın? Örn. İmplant tedavisi bilgilendirme broşürü: süreç adımları, sık sorulan sorular, adres ve telefon." : "Ne anlatsın? Örn. Hafta sonu kahvaltı menüsü: başlık, 6 ürün, fiyatlar menüden, alta adres ve telefon.")}">${esc(f.brief || "")}</textarea>
    <div class="gorev-alt"><span class="cok-soluk kucuk-not">${ikon("kalkan", 12)} Teslimden önce kalite kapısı: font, 300 dpi, taşma payı${/klinik|diş|sağlık|hastane|doktor|hekim|estetik/i.test((markaBul(S.marka) || {}).sektor || "") ? ", sağlık mevzuatı" : ""}.</span>
      <button class="ana-dugme kucuk" data-eylem="tasarimYaptir">${ikon("gonder", 15)} Claude'a tasarlat</button></div></div>`;
}
const DOSYA_ETIKET = { baski: "Baskı PDF", pdf: "PDF", kaynak: "Kaynak", gorsel: "PNG", betik: "Betik", diger: "Dosya" };
function tasarimIsHtml(is) {
  const KAL = { "GEÇTİ": ["iyi", "tik"], "BAK": ["uyari", "uyari"], "GEÇMEDİ": ["kotu", "uyari"] };
  const pdf = is.dosyalar.find((d) => d.tur === "baski" || d.tur === "pdf");
  return `<div class="is-kart">
    <button class="is-kapak" data-eylem="dosyaAc" data-yol="${esc((pdf || is.dosyalar[0] || {}).yol || is.yol)}">${is.kapak ? `<img loading="lazy" src="${dosyaSrc(is.kapak)}" alt="">` : ikon("tasarim", 28)}</button>
    <div class="is-govde">
      <div class="is-ad"><b title="${esc(is.rel)}">${esc(is.ad)}</b>${is.deneme ? '<span class="rozet">deneme</span>' : ""}${is.canva ? '<span class="rozet">Canva</span>' : ""}
        ${is.kalite ? `<span class="durum-etiket ${KAL[is.kalite][0]}">${ikon(KAL[is.kalite][1], 12)} ${esc(is.kalite)}</span>` : ""}</div>
      <div class="cok-soluk kucuk-not">${esc(tarihYaz(is.zaman * 1000))} · ${is.sayfa} PDF</div>
      <div class="dosya-cipler">${is.dosyalar.filter((d) => d.tur !== "betik").slice(0, 5).map((d) => `<button class="cip kucuk" data-eylem="dosyaAc" data-yol="${esc(d.yol)}" title="${esc(d.ad)} · ${boyutYaz(d.boyut)}">${DOSYA_ETIKET[d.tur]}</button>`).join("")}
        ${is.canva_link ? `<button class="cip kucuk" data-eylem="dosyaAc" data-yol="${esc(is.canva_link)}">Canva'da aç</button>` : ""}</div>
      <div class="dugme-sira">
        <button class="kucuk-dugme" data-eylem="mesajDoldur" data-metin="${esc(`«${is.ad}» tasarımında şunu değiştir: `)}">${ikon("firca", 13)} Revize et</button>
        <button class="kucuk-dugme" data-eylem="mesajDoldur" data-metin="${esc(`«${is.ad}» ile aynı seriden yeni bir sayfa tasarla: `)}">${ikon("arti", 13)} Aynı seriden</button>
        ${pdf ? `<button class="kucuk-dugme" data-eylem="tasarimKalite" data-yol="${esc(pdf.yol)}">${ikon("kontrol", 13)} Kalite</button>` : ""}
        <button class="kucuk-dugme" data-eylem="klasorAc" data-yol="${esc(is.yol)}">${ikon("klasor", 13)}</button>
      </div></div></div>`;
}
function cizTasarim(k, kod) {
  bolumVeriYukle(S.tasarimVeri, "tasarimlar", kod, "tasarim");
  const m = markaBul(kod) || {}, kit = S.kit[kod];
  const v = S.tasarimVeri[kod], d = v && v.veri;
  const calisiyor = S.mesgul && S.ajanMarka === kod;
  let sol = (calisiyor ? canliHtml(kod) : "") + tasarimFormHtml();
  if (!d) sol += `<div class="kart">${v && v.hata ? `<div class="uyari-kutu">${esc(v.hata)}</div>` : '<span class="donen"></span>'}</div>`;
  else {
    const isler = [...d.isler].sort((x, y) => (x.deneme - y.deneme) || (y.zaman - x.zaman));
    sol += `<div class="kart"><h3>${ikon("tasarim", 16)} Tasarımlar <span class="sag cok-soluk">${d.isler.length} iş · ${esc(m.kisa_ad || "")}/kurgu, tasarim</span></h3>
      ${isler.length ? `<div class="is-izgara">${isler.map(tasarimIsHtml).join("")}</div>`
        : `<div class="bos-durum gorselli"><div class="bos-gorsel tasarim"></div><b>Henüz tasarım yok</b><span>Yukarıdan biçimi seç, ne anlatacağını yaz; Claude markanın fontu ve renkleriyle baskıya hazır PDF ya da Canva tasarımı çıkarsın.</span></div>`}</div>`;
  }
  let sag = kitHtml(kit, m) + onayBekleyenHtml(kit) + stilKartHtml(kod, "Tasarım");
  if (d && d.aileler.length) sag += `<div class="kart"><h3>Tasarım aileleri <span class="sag cok-soluk">sablonlar/</span></h3><div class="aile-izgara">${d.aileler.map((x) => `<button class="aile" data-eylem="klasorAc" data-yol="${esc(x.yol)}">${x.kapak ? `<img src="${dosyaSrc(x.kapak)}">` : ikon("klasor", 20)}<span>${esc(x.ad)}</span><small>${x.dosya} dosya</small></button>`).join("")}</div></div>`;
  if (d && d.analizler.length) sag += `<div class="kart"><h3>Tasarım analizleri</h3>${d.analizler.map((x) => `<button class="dosya" data-eylem="dosyaAc" data-yol="${esc(x.yol)}">${ikon("dosya", 15)}<span>${esc(x.ad)}</span></button>`).join("")}</div>`;
  if (d) sag += `<div class="kart"><h3>Fontlar <span class="sag cok-soluk">${d.fontlar.length} dosya</span></h3>${d.fontlar.length ? `<div class="etiket-bulut">${d.fontlar.slice(0, 18).map((f) => `<span class="cip kucuk">${esc(f)}</span>`).join("")}</div>` : '<span class="cok-soluk">fontlar/ boş — font dosyasını sohbete sürükle.</span>'}</div>`;
  k.innerHTML = `<div class="iki-kolon"><div class="kolon">${sol}</div><div class="kolon">${sag}</div></div>`;
  fazla(k);
  if (!kit) kitAl(kod).then(() => S.marka === kod && S.bolum === "tasarim" && cizTuval());
}

// ================================================================== 6. Animasyon bölümü
const ANIM_TURLER = [["flow-gorsel", "Flow görsel", "Nano Banana 3 · 2k"], ["flow-video", "Flow video", "Veo · 8 sn klip"], ["logo", "Logo animasyonu", "EffectCraft"],
  ["kinetik", "Kinetik yazı", "vf / EffectCraft"], ["bilgi", "Bilgi grafiği", "hareketli grafik"]];
const ORANLAR = [["9:16", "9:16", "reels"], ["4:5", "4:5", "gönderi"], ["1:1", "1:1", "kare"], ["16:9", "16:9", "site / YouTube"]];
// Karakter kartındaki teknik başlıklar (görsel dil, kapanış, Flow notları…) karakter değildir; seçim çiplerinden çıkar.
const TEKNIK_BOLUM = /^(görsel dil|stil|kapanış|kapanis|flow\b|yasak|genel|notlar?)/i;
function karakterSec(l) {
  return l.filter((x) => !TEKNIK_BOLUM.test(x.ad)).map((x) => {
    const m = x.ad.match(/^([^(]+?)\s*\(([^)]*)\)\s*$/);
    return { ad: x.ad, kisa: m ? m[1].trim() : x.ad, alt: m ? kisa(m[2], 34) : "" };
  });
}
function animFormHtml(d) {
  const f = S.animForm, kar = karakterSec((d && d.karakterler) || []);
  return `<div class="kart uret-kart"><h3>${ikon("animasyon", 16)} Yeni animasyon <span class="sag cok-soluk">Flow: Chrome'daki Google oturumunla</span></h3>
    <div class="alt-baslik">Tür</div><div class="secim-izgara">${secimCipleri(ANIM_TURLER, f.tur, "animTur")}</div>
    <div class="alt-baslik">Oran</div><div class="secim-izgara dort">${secimCipleri(ORANLAR, f.oran, "animOran")}</div>
    ${kar.length ? `<div class="alt-baslik">Karakter</div><div class="secim-izgara dort">${secimCipleri([["", "Karaktersiz", ""], ...kar.map((x) => [x.ad, x.kisa, x.alt])], f.karakter, "animKarakter")}</div>` : ""}
    <textarea id="animBrief" class="girdi" rows="3" placeholder="Sahneyi anlat. Örn. Buharı tüten mercimek çorbası, sıcak ışık, yavaş yaklaşan kamera; yazı ve logo yok (sonradan ekleriz).">${esc(f.brief || "")}</textarea>
    <div class="gorev-alt"><span class="cok-soluk kucuk-not">${ikon("kalkan", 12)} Her konu için 2 varyasyon; promptlar prompts.md'ye, dosyalar markanın klasörüne.</span>
      <button class="ana-dugme kucuk" data-eylem="animYaptir">${ikon("gonder", 15)} Claude'a ürettir</button></div></div>`;
}
function cizAnimasyon(k, kod) {
  bolumVeriYukle(S.animVeri, "animasyonlar", kod, "animasyon");
  const m = markaBul(kod) || {};
  const v = S.animVeri[kod], d = v && v.veri;
  const calisiyor = S.mesgul && S.ajanMarka === kod;
  let sol = (calisiyor ? canliHtml(kod) : "") + aktifHatHtml(kod) + animFormHtml(d);
  if (!d) sol += `<div class="kart">${v && v.hata ? `<div class="uyari-kutu">${esc(v.hata)}</div>` : '<span class="donen"></span>'}</div>`;
  else sol += `<div class="kart"><h3>${ikon("animasyon", 16)} Üretimler <span class="sag cok-soluk">${d.uretimler.length}</span></h3>
      ${d.uretimler.length ? d.uretimler.map(uretimHtml).join("") : `<div class="bos-durum gorselli"><div class="bos-gorsel animasyon"></div><b>Henüz animasyon yok</b><span>Flow'da Nano Banana 3 ile görsel, Veo ile video; ya da logo animasyonu ve kinetik yazı. Üretilenler burada toplanır.</span></div>`}</div>`;
  let sag = stilKartHtml(kod, "Animasyon");
  if (d) {
    sag += `<div class="kart"><h3>${ikon("karakter", 16)} Karakterler <span class="sag">${d.karakter_yol ? `<a data-eylem="dosyaAc" data-yol="${esc(d.karakter_yol)}">karakterler.md</a>` : ""}</span></h3>
      ${d.karakterler.length ? d.karakterler.filter((x) => !TEKNIK_BOLUM.test(x.ad)).map((x) => `<div class="karakter"><b>${esc(x.ad)}</b><div class="cok-soluk kucuk-not">${esc(kisa(x.metin, 220))}</div></div>`).join("")
        : '<span class="cok-soluk">Kayıtlı karakter yok. Aynı karakterin her klipte aynı görünmesi için önce karakter kartı çıkar.</span>'}
      <div class="dugme-sira" style="margin-top:10px"><button class="kucuk-dugme" data-eylem="mesajDoldur" data-metin="${esc((m.kisa_ad || m.ad || "") + " için bir karakter kartı çıkar: ")}">${ikon("arti", 13)} Karakter kartı</button></div></div>`;
    if (d.hareketli_grafik.length) sag += `<div class="kart"><h3>Hareketli grafik <span class="sag cok-soluk">EffectCraft</span></h3>${d.hareketli_grafik.map((x) => `<button class="dosya" data-eylem="dosyaAc" data-yol="${esc(x.yol)}">${ikon("animasyon", 15)}<span>${esc(x.ad)}</span><span class="cok-soluk" style="margin-left:auto">${esc(tarihYaz(x.zaman * 1000))}</span></button>`).join("")}</div>`;
    if (d.ilham.length) sag += `<div class="kart"><h3>İlham <span class="sag cok-soluk">ilham/animasyon</span></h3><div class="medya-serit">${d.ilham.map((x) => resimMi(x.yol) ? `<button class="medya" data-eylem="dosyaAc" data-yol="${esc(x.yol)}"><img loading="lazy" src="${dosyaSrc(x.yol)}"><span>${esc(x.ad)}</span></button>` : `<button class="medya video" data-eylem="dosyaAc" data-yol="${esc(x.yol)}">${ikon("oynat", 20)}<span>${esc(x.ad)}</span></button>`).join("")}</div></div>`;
  }
  k.innerHTML = `<div class="iki-kolon"><div class="kolon">${sol}</div><div class="kolon">${sag}</div></div>`;
  fazla(k);
}

// ================================================================== 7. Ana sayfa: bütün markaların takvimi
async function genelTakvimYukle(zorla = false) {
  const v = S.genelTakvim;
  if (v && (v.yukleniyor || (!zorla && Date.now() - v.zaman < 30000))) return;
  S.genelTakvim = Object.assign(v || {}, { yukleniyor: true });
  try { S.genelTakvim = { veri: await fabrikaJson(["takvim", "--gun", "45"]), zaman: Date.now() }; }
  catch (e) { S.genelTakvim = { veri: null, hata: String(e), zaman: Date.now() }; }
  // şerit + genel bakış birlikte yenilenir (yalnız #genelBakis değişirse üstteki şerit her yenilemede çoğalıyordu)
  const el = $("#genelBakisKap") || $("#genelBakis");
  if (el && S.ekran === "acilis") el.outerHTML = genelBakisHtml();
}
function genelBakisHtml() {
  const d = S.genelTakvim && S.genelTakvim.veri;
  const nokta = (kod) => `<span class="nokta" style="background:${cssRenk((markaBul(kod) || {}).renk)}"></span>`;
  const mAd = (kod) => esc((markaBul(kod) || {}).kisa_ad || (markaBul(kod) || {}).ad || kod);
  if (!d) return `<div class="genel-bakis" id="genelBakis"><div class="kart"><span class="donen"></span></div></div>`;
  const gelecek = d.gorevler.filter((g) => ["planlandi", "tekrar", "calisiyor"].includes(g.durum)).slice(0, 6);
  const son = d.gecmis.filter((o) => o.tur !== "hafiza").slice(0, 7);
  // önümüzdeki 7 gün şeridi
  const bugun = new Date(); bugun.setHours(0, 0, 0, 0);
  const gunler = Array.from({ length: 7 }, (_, i) => { const g = new Date(bugun); g.setDate(g.getDate() + i); return g; });
  const serit = gunler.map((g) => {
    const a = gunAnahtar(g), l = d.gorevler.filter((x) => ["planlandi", "tekrar", "calisiyor"].includes(x.durum) && (x.sonraki || x.zaman).slice(0, 10) === a);
    return `<div class="gs-gun ${l.length ? "dolu" : ""}"><small>${g.toLocaleDateString("tr-TR", { weekday: "short" })}</small><b>${g.getDate()}</b><span>${l.slice(0, 3).map((x) => nokta(x.marka)).join("")}</span></div>`;
  }).join("");
  return `<div class="genel-bakis" id="genelBakis">
    <div class="kart"><h3>${ikon("takvim", 15)} Önümüzdeki 7 gün <span class="sag cok-soluk">bütün markalar</span></h3>
      <div class="gun-serit">${serit}</div>
      ${gelecek.length ? gelecek.map((g) => `<button class="gb-satir" data-eylem="markaAc" data-kod="${esc(g.marka)}">${nokta(g.marka)}<span class="gb-ad">${esc(g.baslik)}</span><small>${mAd(g.marka)} · ${esc(new Date(g.sonraki || g.zaman).toLocaleString("tr-TR", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }))}</small></button>`).join("")
        : '<div class="cok-soluk kucuk-not">Planlı görev yok. Bir markanın Panosundan Claude\'a ileri tarihli görev verebilirsin.</div>'}</div>
    <div class="kart"><h3>${ikon("gecmis", 15)} Son işler <span class="sag cok-soluk">45 gün</span></h3>
      ${son.length ? son.map((o) => `<button class="gb-satir" ${o.yol ? `data-eylem="dosyaAc" data-yol="${esc(o.yol)}"` : `data-eylem="markaAc" data-kod="${esc(o.marka)}"`}>${nokta(o.marka)}<span class="gb-ad">${esc(kisa(o.baslik, 54))}</span><small>${mAd(o.marka)} · ${esc(OLAY_AD[o.tur] || o.tur)} · ${esc(tarihYaz(o.zaman))}</small></button>`).join("")
        : '<div class="cok-soluk kucuk-not">Kayıt yok.</div>'}</div></div>`;
}
const _acilisHtml = acilisHtml;
acilisHtml = function () {
  genelTakvimYukle();
  return _acilisHtml().replace(/(<div class="cipler" id="cipler">[\s\S]*?<\/div>)(\s*<\/div>\s*<\/main>)/, `$1${genelBakisHtml()}$2`);
};

// ================================================================== eylemler
Object.assign(EYLEM, {
  sohbetAcKapa, paletAc, paletKapat, sesCal, sesSar,
  medyaAra: async () => {
    const kod = S.marka, q = ($("#medyaSorgu")?.value || "").trim();
    if (!q) return;
    S.medya[kod] = Object.assign(S.medya[kod] || {}, { sorgu: q, yukleniyor: true, hata: null });
    cizTuval();
    try { S.medya[kod].sonuc = await fabrikaJson(["medya", "ara", kod, q, "--n", "9", "--json"]); }
    catch (e) { S.medya[kod].hata = String(e); }
    S.medya[kod].yukleniyor = false;
    if (S.marka === kod) cizTuval();
  },
  medyaDizinle: async () => {
    const kod = S.marka;
    S.medya[kod] = Object.assign(S.medya[kod] || {}, { dizinleniyor: true });
    cizTuval(); toast("Medya bankası güncelleniyor — yeni dosyalar işleniyor");
    try { await fabrikaJson(["medya", "dizinle", kod]); toast("Medya bankası hazır"); }
    catch (e) { toast("Dizinleme olmadı: " + String(e).slice(0, 120)); }
    S.medya[kod].dizinleniyor = false; S.medya[kod].durum = null;
    if (S.marka === kod) cizTuval();
  },
  medyaKullan: (d) => EYLEM.mesajDoldur({ metin: `Kurguda şu malzemeyi kullan: ${d.yol}${d.bas ? ` (${d.bas}–${d.son} sn)` : ""} — ` }),
  paletSec: (d) => paletCalistir(Number(d.i)),
  onayVer: async (d, el) => {
    const kart = el.closest(".onay-kart"), not = kart && kart.querySelector(".onay-not") ? kart.querySelector(".onay-not").value : "";
    try { await invoke("ajan_onay", { id: d.id, karar: d.karar, not }); }
    catch (e) { toast("Yanıt gönderilemedi: " + e); return; }
    if (S.aktifMsj) S.aktifMsj.parcalar.forEach((x) => { if (x.tur === "onay" && x.id === d.id) x.durum = d.karar; });
    if (S.onayBekleyen && S.onayBekleyen.id === d.id) S.onayBekleyen = null;
    document.title = _baslikAsil;
    cizSohbet(); cizTuval();
  },
  grafikTablo: () => { S.grafikTablo = !S.grafikTablo; cizTuval(); },
  kpiGorev: () => { const t = $("#gorevMetin"); if (t) { t.scrollIntoView({ behavior: "smooth", block: "center" }); t.focus(); } },
  tasarimFormat: (d) => { S.tasarimForm.brief = ($("#tasarimBrief") || {}).value || ""; S.tasarimForm.format = d.k; cizTuval(); },
  tasarimMotor: (d) => { S.tasarimForm.brief = ($("#tasarimBrief") || {}).value || ""; S.tasarimForm.motor = d.k; cizTuval(); },
  tasarimYaptir: () => {
    const b = ($("#tasarimBrief") || {}).value.trim();
    if (!b) { toast("Tasarımda ne anlatılsın? Kısaca yaz."); return $("#tasarimBrief")?.focus(); }
    const f = FORMATLAR.find((x) => x[0] === S.tasarimForm.format), mo = MOTORLAR.find((x) => x[0] === S.tasarimForm.motor);
    const istem = `Tasarım işi — biçim: ${f[1]} (${f[2]}); nerede: ${mo[1]}.\nİstek: ${b}\n` +
      (S.tasarimForm.motor === "canva" ? "canva skill'ini uygula (marka kiti, düzenlenebilir tasarım, PNG/PDF dışa aktar → <marka>/tasarim/canva-<tarih>/, Canva linkini yanına not et)."
        : "tasarim skill'ini uygula (DesignCraft, baskıya hazır PDF/X + dijital PDF + PNG → <marka>/kurgu/<iş>/).") +
      " Font, renk ve tarz hafızadan; bilmediğini sor. Teslimden önce kalite kapısı (python fabrika/kalite.py) ve göz kontrolü.";
    S.tasarimForm.brief = "";
    sohbetGonder(istem, `${f[1]} · ${mo[1]}: ${b}`);
  },
  tasarimKalite: async (d) => {
    toast("Kalite kapısı çalışıyor…");
    try { const r = await fabrikaJson(["kalite", d.yol]); toast(`Kalite: ${r.durum} (${r.bulgular.length} bulgu)`); }
    catch (e) { toast("Kalite denetlenemedi: " + e); }
    bolumVeriYukle(S.tasarimVeri, "tasarimlar", S.marka, "tasarim", true);
    if (S.analiz[S.marka]) S.analiz[S.marka].zaman = 0;
  },
  animTur: (d) => { S.animForm.brief = ($("#animBrief") || {}).value || ""; S.animForm.tur = d.k; cizTuval(); },
  animOran: (d) => { S.animForm.brief = ($("#animBrief") || {}).value || ""; S.animForm.oran = d.k; cizTuval(); },
  animKarakter: (d) => { S.animForm.brief = ($("#animBrief") || {}).value || ""; S.animForm.karakter = d.k; cizTuval(); },
  animYaptir: () => {
    const b = ($("#animBrief") || {}).value.trim();
    if (!b) { toast("Sahneyi kısaca anlat."); return $("#animBrief")?.focus(); }
    const f = S.animForm, t = ANIM_TURLER.find((x) => x[0] === f.tur);
    const flow = f.tur.startsWith("flow");
    const istem = `Animasyon işi — tür: ${t[1]} (${t[2]}); oran: ${f.oran}${f.karakter ? `; karakter: ${f.karakter} (ilham/animasyon/karakterler.md kartını birebir uygula)` : ""}.\nİstek: ${b}\n` +
      (flow ? "animasyon ve tarayici skill'lerini uygula: Claude in Chrome ile flow.google.com (kullanıcının oturumu), " +
        (f.tur === "flow-gorsel" ? "Resim · Nano Banana 3 · 2k · x2 varyasyon" : "Video · Veo (en yeni) · 2 varyasyon") +
        "; indirilenleri <marka>/gorseller/flow-<tarih>/ altına prompts.md ile koy (video klipler için <marka>/kurgu/<iş>/klipler/)."
        : "animasyon skill'ini uygula (hareketli grafik: EffectCraft ya da vf katmanları; çıktı <marka>/kurgu/<iş>/).") +
      " Renk ve tarz hafızadan; yazı ve logo sonradan eklenir. Teslimden önce kalite kapısı.";
    S.animForm.brief = "";
    sohbetGonder(istem, `${t[1]} · ${f.oran}: ${b}`);
  },
});

// sohbet bittiğinde bölüm verilerini tazele (yeni çıktılar galeriye düşsün)
function ajanSonucYenile(kod) {
  [S.analiz, S.tasarimVeri, S.animVeri, S.takvim].forEach((d) => { if (d[kod]) d[kod].zaman = 0; });
  if (S.genelTakvim) S.genelTakvim.zaman = 0;
  if (S.marka === kod) setTimeout(cizTuval, 400);
}

// Ayarlar › Yapay zekâ: ChatGPT / Gemini bağlantı durumu
const _ayarlarHtml = ayarlarHtml;
ayarlarHtml = function () {
  if (S.ayarBolum === "yz" && S.digerDurum === undefined) {
    S.digerDurum = null;
    fabrikaJson(["ajan-durum"]).then((d) => { S.digerDurum = d; if (S.ayarlar) ciz(); }).catch((e) => { S.digerDurum = { chatgpt: { not: String(e) }, gemini: { not: String(e) } }; if (S.ayarlar) ciz(); });
  }
  return _ayarlarHtml();
};

// ------------------------------------------------------------------ Claude hesapları + fabrika tarayıcısı
// Panelin beyni Claude Code'un kendi girişini kullanır (Claude Desktop'tan ayrı). Her hesap ayrı profil; konuşmalar ortak.
// Sınıra takılınca köprü öbür hesaba kendisi geçer; burada hesap ekle / seç / giriş yap.
let _hesapYukleniyor = false;
async function hesaplariYukle(zorla = false) {
  if (_hesapYukleniyor || (S.hesaplar && !zorla)) return;
  _hesapYukleniyor = true;
  try {
    const d = await fabrikaJson(["hesap", "durum"]);
    if (d.degisti && d.degisti.simdiki) toast(`Claude hesabı değişti: ${d.degisti.simdiki}`);
    S.hesaplar = d;
  } catch (e) { S.hesaplar = { hata: String(e), hesaplar: [] }; }
  _hesapYukleniyor = false;
  const n = $("#izinNot"); if (n) n.innerHTML = izinNotu();
  if (S.ayarlar) ciz();
}
async function tarayiciYukle() {
  try { S.tarayiciDurum = await fabrikaJson(["tarayici", "durum"]); } catch (e) { S.tarayiciDurum = { hata: String(e) }; }
  if (S.ayarlar) ciz();
}
function hesaplarHtml() {
  if (S.hesaplar === undefined) { S.hesaplar = null; hesaplariYukle(true); }
  if (S.tarayiciDurum === undefined) { S.tarayiciDurum = null; tarayiciYukle(); }
  const h = S.hesaplar, t = S.tarayiciDurum;
  const satirlar = !h ? `<div class="ayar-satir"><span class="donen"></span><span>Hesaplar kontrol ediliyor…</span></div>`
    : h.hata ? `<div class="bilgi-kutu">${ikon("uyari", 16)} <span>${esc(h.hata)}</span></div>`
    : h.hesaplar.map((x) => {
      const rozet = x.aktif ? '<span class="rozet iyi">Kullanılıyor</span>' : x.sinirda ? '<span class="rozet uyari">Sınırda</span>' : !x.giris ? '<span class="rozet kotu">Giriş yok</span>' : "";
      const dugme = !x.giris ? `<button class="ikincil-dugme kucuk" data-eylem="hesapGiris" data-id="${x.id}">Giriş yap</button>`
        : !x.aktif ? `<button class="ikincil-dugme kucuk" data-eylem="hesapSec" data-id="${x.id}">Kullan</button>` : "";
      const sil = x.id !== "varsayilan" ? `<button class="kucuk-dugme tehlike" data-eylem="hesapSil" data-id="${x.id}" title="Bu hesabı panelden kaldır">${ikon("cop", 15)}</button>` : "";
      return `<div class="ayar-satir">${saglayiciLogo("claude")}<span><b>${esc(x.ad)}</b><small>${esc(x.eposta || "giriş yapılmamış")}${x.plan ? " · " + esc(String(x.plan).toUpperCase()) : ""}</small></span>${rozet}${dugme}${sil}</div>`;
    }).join("");
  const siteler = t && t.siteler && t.siteler.length ? t.siteler.join(", ") + " girişi var" : "henüz giriş yok";
  return `<h3>Claude hesapları</h3>
    ${satirlar}
    <div class="satir-dugmeler"><button class="ikincil-dugme kucuk" data-eylem="hesapEkle">${ikon("arti", 14)} Hesap ekle</button>
      ${h && !h.hata ? `<button class="kucuk-dugme ${h.otomatik ? "aktif" : ""}" data-eylem="hesapOtomatik">${ikon(h.otomatik ? "tik" : "kapat", 13)} Sınıra takılınca öbür hesaba geç</button>` : ""}</div>
    <p class="aciklama">Panel ve zamanlanmış görevler Claude Code'un kendi girişini kullanır; Claude Desktop'ta hangi hesapla olduğun önemli değil. Her hesaba bir kez giriş yaparsın (açılan pencerede tarayıcıdan). Konuşmalar, skill'ler ve ayarlar hesaplar arasında ortaktır; biri kullanım sınırına takılınca aynı mesaj öbür hesapla sürer.</p>
    <h3>Fabrika tarayıcısı</h3>
    <div class="ayar-satir">${ikon("site", 18)}<span><b>Flow · Instagram · Search Console</b><small>${!t ? "kontrol ediliyor…" : t.hata ? esc(t.hata) : !t.mcp ? "kurulu değil" : esc(siteler)}</small></span>
      <button class="ikincil-dugme kucuk" data-eylem="tarayiciAc">Tarayıcıyı aç</button></div>
    <p class="aciklama">Claude hesabından ve Chrome eklentisinden bağımsız, fabrikaya ait ayrı bir Chrome profili. Bir kez açıp Google ve Instagram'a kendin giriş yap; sonra Claude, ChatGPT, Gemini ve zamanlanmış görevler aynı oturumla çalışır. Kendi Chrome'una dokunmaz.</p>`;
}
function _hesapGirisBekle(id) {
  let n = 0;
  const t = setInterval(async () => {
    n++;
    try {
      const d = await fabrikaJson(["hesap", "durum"]);
      S.hesaplar = d;
      const x = (d.hesaplar || []).find((y) => y.id === id || (!id && y.giris));
      if (x && x.giris) { clearInterval(t); toast(`Claude hesabı bağlandı: ${x.eposta || x.ad}`); }
      if (S.ayarlar) ciz();
    } catch (e) { /* sonraki turda yeniden */ }
    if (n > 36) clearInterval(t);
  }, 5000);
}
Object.assign(EYLEM, {
  hesapSec: async (d) => { try { S.hesaplar = await fabrikaJson(["hesap", "sec", d.id]); toast("Claude hesabı değişti; yeni sohbetler bu hesapla"); } catch (e) { toast(String(e)); } ciz(); },
  hesapEkle: async () => { try { const r = await fabrikaJson(["hesap", "ekle"]); toast("Açılan pencerede Claude hesabına giriş yap"); S.hesaplar = null; hesaplariYukle(true); _hesapGirisBekle(r.id); } catch (e) { toast(String(e)); } },
  hesapGiris: async (d) => { try { await fabrikaJson(["hesap", "giris", d.id]); toast("Açılan pencerede Claude hesabına giriş yap"); _hesapGirisBekle(d.id); } catch (e) { toast(String(e)); } },
  hesapSil: async (d) => { const x = ((S.hesaplar || {}).hesaplar || []).find((y) => y.id === d.id); if (!confirm(`${x ? x.ad : d.id} panelden kaldırılsın mı? (Claude hesabın silinmez; yalnız bu bilgisayardaki girişi.)`)) return; try { S.hesaplar = await fabrikaJson(["hesap", "sil", d.id]); } catch (e) { toast(String(e)); } ciz(); },
  hesapOtomatik: async () => { const acik = !(S.hesaplar && S.hesaplar.otomatik); try { await fabrikaJson(["hesap", "otomatik", acik ? "1" : "0"]); S.hesaplar.otomatik = acik; } catch (e) { toast(String(e)); } ciz(); },
});
// ------------------------------------------------------------------ Kurulum rehberi (Ayarlar › Kurulum rehberi + ilk açılış)
// Her adım canlı durumuyla: neden gerekli, şu an ne durumda, tek tıkla ne yapılır. Geçilebilir; eksikler ana sayfada hatırlatılır.
let _rehberYukleniyor = false;
async function rehberYukle() {
  if (_rehberYukleniyor) return;
  _rehberYukleniyor = true;
  await Promise.all([
    hesaplariYukle(true),
    tarayiciYukle(),
    fabrikaJson(["ajan-durum"]).then((d) => { S.digerDurum = d; }).catch(() => {}),
    typeof anahtarlariYukle === "function" ? anahtarlariYukle().catch(() => {}) : null,
  ]);
  _rehberYukleniyor = false;
  ciz();
}
const _yok = (v) => v === undefined || v === null;
function rehberAdimlari() {
  const h = S.hesaplar, t = S.tarayiciDurum, dd = S.digerDurum, an = S.anahtarlar;
  const hs = (h && h.hesaplar) || [], aktif = hs.find((x) => x.aktif), girisli = hs.filter((x) => x.giris);
  const site = (t && t.siteler) || [];
  const yetkiAd = (YETKILER.find((y) => y[0] === A.yetki) || [])[1] || A.yetki;
  return [
    { id: "claude", seviye: "gerekli", baslik: "Claude hesabı", neden: "Panelin, Pano'nun ve zamanlanmış görevlerin beyni. Claude Desktop'tan ayrı, Claude Code'un kendi girişi.",
      durum: _yok(h) ? "yukleniyor" : aktif && aktif.giris ? "tamam" : "eksik",
      not: aktif && aktif.giris ? `${aktif.eposta || aktif.ad}${aktif.plan ? " · " + String(aktif.plan).toUpperCase() : ""}` : "Giriş yapılmamış",
      eylem: ["Giriş yap", "hesapGiris", { id: aktif ? aktif.id : "varsayilan" }] },
    { id: "hesap2", seviye: "istege", baslik: "İkinci Claude hesabı", neden: "Biri kullanım sınırına takılınca panel aynı konuşmayı öbür hesapla sürdürür.",
      durum: _yok(h) ? "yukleniyor" : girisli.length > 1 ? "tamam" : "eksik",
      not: girisli.length > 1 ? girisli.map((x) => x.eposta || x.ad).join(" · ") : "Tek hesap",
      eylem: ["Hesap ekle", "hesapEkle", {}] },
    { id: "google", seviye: "onerilen", baslik: "Google girişi · fabrika tarayıcısı", neden: "Google Flow (Nano Banana görseller, Veo videolar) ve Search Console için. Claude hesabından bağımsız ayrı Chrome profili.",
      durum: _yok(t) ? "yukleniyor" : site.includes("Google") ? "tamam" : "eksik",
      not: site.includes("Google") ? "Oturum açık" : "Açılan Chrome'da Google'a giriş yap, sonra pencereyi kapat",
      eylem: ["Tarayıcıda giriş yap", "tarayiciAc", { url: "https://accounts.google.com/" }] },
    { id: "instagram", seviye: "onerilen", baslik: "Instagram girişi · fabrika tarayıcısı", neden: "Markaların ve rakiplerin hesaplarını, reels izlenmelerini ve yorumları araştırmak için.",
      durum: _yok(t) ? "yukleniyor" : site.includes("Instagram") ? "tamam" : "eksik",
      not: site.includes("Instagram") ? "Oturum açık" : "Açılan Chrome'da Instagram'a giriş yap, sonra pencereyi kapat",
      eylem: ["Tarayıcıda giriş yap", "tarayiciAc", { url: "https://www.instagram.com/accounts/login/" }] },
    { id: "yetki", seviye: "onerilen", baslik: "Yetki seviyesi", neden: "Claude dosya yazmadan ve komut çalıştırmadan önce sana sorsun mu? \"Sorarak\"ta her adımda onay kartı çıkar.",
      durum: A.yetkiSecildi ? "tamam" : "eksik", not: `Şu an: ${yetkiAd}`, eylem: ["Seç", "ayarBolum", { bolum: "yz" }] },
    { id: "ses", seviye: "istege", baslik: "Seslendirme · ElevenLabs", neden: "Videolara seslendirme eklemek için API anahtarı ve ses seçimi.",
      durum: _yok(an) ? "yukleniyor" : an.elevenlabs && an.elevenlabs.var ? "tamam" : "eksik",
      not: an && an.elevenlabs && an.elevenlabs.var ? "Anahtar kayıtlı" : "Anahtar yok", eylem: ["Anahtar ekle", "ayarBolum", { bolum: "baglanti" }] },
    { id: "stok", seviye: "istege", baslik: "Web'den stok video · Pexels / Pixabay", neden: "Üretim hattı çekim yetmediğinde şehir, yemek, doku görüntüsünü web'den indirir. Wikimedia Commons anahtarsız çalışır; ücretsiz Pexels/Pixabay anahtarıyla çok daha fazla dikey video gelir.",
      durum: _yok(an) ? "yukleniyor" : (an.pexels && an.pexels.var) || (an.pixabay && an.pixabay.var) ? "tamam" : "eksik",
      not: an && ((an.pexels && an.pexels.var) || (an.pixabay && an.pixabay.var)) ? "Anahtar kayıtlı" : "Yalnız Commons", eylem: ["Anahtar ekle", "ayarBolum", { bolum: "baglanti" }] },
    { id: "chatgpt", seviye: "istege", baslik: "ChatGPT", neden: "İkinci görüş ve kodlama için model menüsünde ChatGPT (Codex, ChatGPT hesabınla).",
      durum: _yok(dd) ? "yukleniyor" : dd.chatgpt && dd.chatgpt.oturum ? "tamam" : "eksik",
      not: dd && dd.chatgpt ? (dd.chatgpt.oturum ? "Bağlı" : dd.chatgpt.kurulu ? "Giriş gerekli" : "Kurulu değil") : "",
      eylem: ["Giriş yap", "ajanGiris", { ad: "chatgpt" }] },
    { id: "gemini", seviye: "istege", baslik: "Gemini · Antigravity", neden: "Araştırma ve ikinci görüş için Gemini 4 (Antigravity CLI, Antigravity uygulamasındaki Google girişini kullanır). Eski Gemini CLI kişisel hesaplarda artık çalışmıyor.",
      durum: _yok(dd) ? "yukleniyor" : dd.gemini && dd.gemini.arac === "agy" && dd.gemini.oturum ? "tamam" : "eksik",
      not: dd && dd.gemini ? (dd.gemini.arac === "agy" ? (dd.gemini.oturum ? "Bağlı" : "Giriş gerekli") : "Antigravity CLI kurulu değil") : "",
      eylem: dd && dd.gemini && dd.gemini.arac !== "agy" ? ["Antigravity CLI'yi kur", "ajanGiris", { ad: "gemini" }] : ["Giriş yap", "ajanGiris", { ad: "gemini" }] },
    { id: "kisayol", seviye: "istege", baslik: "Kısayollar", neden: "Ctrl+K komut paleti · Ctrl+B sohbeti gizle · Ctrl+1–8 bölümler · Ctrl+N yeni sohbet · bölme kenarını sürükle, çift tıkla sıfırla.",
      durum: A.rehberKisayol ? "tamam" : "eksik", not: "", eylem: ["Öğrendim", "rehberKisayol", {}] },
  ];
}
function rehberEksik() { return rehberAdimlari().filter((x) => x.seviye !== "istege" && x.durum === "eksik").length; }
const SEVIYE = { gerekli: ["Gerekli", "kotu"], onerilen: ["Önerilen", "uyari"], istege: ["İsteğe bağlı", ""] };
function rehberKartHtml(x, i) {
  const veri = Object.entries(x.eylem[2]).map(([k, v]) => ` data-${k}="${esc(v)}"`).join("");
  const isaret = x.durum === "tamam" ? `<span class="rehber-isaret tamam">${ikon("tik", 15)}</span>`
    : x.durum === "yukleniyor" ? `<span class="rehber-isaret"><span class="donen"></span></span>` : `<span class="rehber-isaret">${i + 1}</span>`;
  const [sad, scls] = SEVIYE[x.seviye];
  return `<div class="rehber-kart ${x.durum}">${isaret}
    <div class="rehber-metin"><b>${esc(x.baslik)} ${x.durum !== "tamam" ? `<span class="rozet ${scls}">${sad}</span>` : ""}</b>
      <small>${esc(x.neden)}</small>${x.not ? `<em>${esc(x.not)}</em>` : ""}</div>
    ${x.durum === "eksik" ? `<button class="ikincil-dugme kucuk" data-eylem="${x.eylem[1]}"${veri}>${esc(x.eylem[0])}</button>` : ""}</div>`;
}
function rehberHtml(kompakt) {
  if (S.hesaplar === undefined && !_rehberYukleniyor) setTimeout(rehberYukle, 0);
  const adimlar = rehberAdimlari().filter((x) => !kompakt || ["claude", "hesap2", "google", "instagram"].includes(x.id));
  return `<div class="rehber-liste">${adimlar.map(rehberKartHtml).join("")}</div>`;
}
function rehberSayfaHtml() {
  const hepsi = rehberAdimlari(), tamam = hepsi.filter((x) => x.durum === "tamam").length;
  return `<h2>Kurulum rehberi</h2>
    ${S.rehberIlk ? `<div class="bilgi-kutu">${ikon("kivilcim", 18)} <span><b>Yeni özellikler için birkaç kurulum adımı var.</b><br>Hepsi isteğe bağlı değil ama hepsi geçilebilir; bu sayfa Ayarlar'da her zaman duruyor. <a data-eylem="ayarlarKapat">Şimdilik geç</a></span></div>` : ""}
    <div class="rehber-ust"><div class="olcer"><i style="width:${Math.round(tamam / hepsi.length * 100)}%"></i></div>
      <span>${tamam} / ${hepsi.length} tamam</span><button class="kucuk-dugme" data-eylem="rehberYenile">${ikon("yenile", 14)} Yenile</button></div>
    ${rehberHtml(false)}
    <p class="aciklama">Girişleri hep sen yaparsın (açılan pencerede ya da tarayıcıda); panel şifre görmez. Bir adımı bitirince durum birkaç saniye içinde kendiliğinden güncellenir; tarayıcı girişleri için pencereyi kapattıktan sonra Yenile'ye bas.
      <br><a data-eylem="kurulumTekrar">İlk açılış sihirbazını yeniden göster</a></p>`;
}
// Giriş bekleme: her iş için TEK yoklayıcı; ekranı yalnız Ayarlar açıkken yeniden çizer (marka ekranında yazı kesilmesin).
const _yoklayicilar = {};
function _yoklaBirSure(fn, kosul, kez = 36, ms = 5000, ad = "genel", bitince) {
  clearInterval(_yoklayicilar[ad]);
  let n = 0;
  _yoklayicilar[ad] = setInterval(async () => {
    n++;
    try { await fn(); } catch (e) { /* sonraki tur */ }
    const oldu = kosul();
    if (oldu || n >= kez) { clearInterval(_yoklayicilar[ad]); delete _yoklayicilar[ad]; }
    if (oldu && bitince) bitince();
    if (S.ayarlar) ciz();
  }, ms);
}
Object.assign(EYLEM, {
  rehberYenile: () => { rehberYukle(); toast("Durum yenileniyor…"); },
  rehberKisayol: () => { A.rehberKisayol = true; ayarKaydet(); ciz(); },
  ajanGiris: async (d) => {
    try { await fabrikaJson(["ajan-giris", d.ad]); toast(d.ad === "gemini" ? "Açılan pencerede Antigravity kurulumu ya da Google girişi; bitince pencereyi kapat" : "Açılan pencerede ChatGPT'ye giriş yap"); }
    catch (e) { toast(String(e)); return; }
    _yoklaBirSure(async () => { S.digerDurum = await fabrikaJson(["ajan-durum"]); }, () => S.digerDurum && S.digerDurum[d.ad] && S.digerDurum[d.ad].oturum,
      36, 5000, "ajan-" + d.ad, () => toast(`${d.ad === "gemini" ? "Antigravity" : "ChatGPT"} bağlandı`));
  },
  tarayiciAc: async (d) => {
    try { await fabrikaJson(["tarayici", "ac", ...(d && d.url ? [d.url] : [])]); toast("Fabrika tarayıcısı açıldı: giriş yap, sonra pencereyi kapat"); }
    catch (e) { toast(String(e)); return; }
    const site = d && /instagram/.test(d.url || "") ? "Instagram" : "Google";
    _yoklaBirSure(tarayiciYukle, () => S.tarayiciDurum && (S.tarayiciDurum.siteler || []).includes(site), 40, 6000, "tarayici",
      () => toast(`${site} girişi algılandı${site === "Google" ? ": Flow ve Search Console hazır" : ""}`));
  },
});

// ana sayfada eksik adım hatırlatması (kapatılabilir; eksik sayısı değişince yeniden görünür)
const _genelBakisHtml = genelBakisHtml;
genelBakisHtml = function () {
  const eksik = S.hesaplar ? rehberEksik() : 0;
  const serit = eksik && A.rehberSeritKapali !== eksik ? `<div class="rehber-serit">${ikon("kontrol", 16)}<span>Kurulumda <b>${eksik} önerilen adım</b> eksik: ${esc(rehberAdimlari().filter((x) => x.seviye !== "istege" && x.durum === "eksik").map((x) => x.baslik.split(" · ")[0]).join(", "))}</span>
    <button class="ikincil-dugme kucuk" data-eylem="ayarlarAc" data-bolum="rehber">Tamamla</button><button class="kucuk-dugme" data-eylem="rehberSeritKapat" data-sayi="${eksik}" title="Gizle">${ikon("kapat", 14)}</button></div>` : "";
  return `<div id="genelBakisKap" class="kap-icerik">${serit}${_genelBakisHtml()}</div>`;
};
EYLEM.rehberSeritKapat = (d) => { A.rehberSeritKapali = Number(d.sayi); ayarKaydet(); ciz(); };

setTimeout(async () => {
  await rehberYukle();
  if (A.kurulum && !A.rehberGoruldu && S.ekran !== "kurulum") { S.rehberIlk = true; S.ayarlar = true; S.ayarBolum = "rehber"; ciz(); }
}, 1200);

duzenUygula();

// ================================================================== ses oynatıcı (müzik seçenekleri)
const SES = { a: null, src: "" };
function _sesKutular(src) { return [...document.querySelectorAll(".ses-oynatici")].filter((x) => x.dataset.src === src); }
function _sesSure(t) { t = Math.max(0, t || 0); return `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`; }
function _sesGuncelle() {
  document.querySelectorAll(".ses-oynatici").forEach((k) => {
    const ben = SES.a && k.dataset.src === SES.src, calar = ben && !SES.a.paused;
    k.classList.toggle("caliyor", calar);
    const d = k.querySelector(".so-dugme"); if (d) d.innerHTML = ikon(calar ? "duraklat" : "oynat", 14);
    const i = k.querySelector(".so-iz i"); if (i) i.style.width = ben && SES.a.duration ? `${100 * SES.a.currentTime / SES.a.duration}%` : "0%";
    const z = k.querySelector(".so-sure"); if (z && ben) z.textContent = `${_sesSure(SES.a.currentTime)} / ${_sesSure(SES.a.duration)}`;
  });
}
function sesCal(d) {
  if (SES.a && SES.src === d.src) { SES.a.paused ? SES.a.play() : SES.a.pause(); return _sesGuncelle(); }
  if (SES.a) SES.a.pause();
  SES.a = new Audio(d.src); SES.src = d.src;
  ["timeupdate", "play", "pause", "ended", "loadedmetadata"].forEach((e) => SES.a.addEventListener(e, _sesGuncelle));
  SES.a.play().catch(() => toast("Ses çalınamadı"));
}
function sesSar(d, el, e) {
  if (!SES.a || SES.src !== d.src || !SES.a.duration) return sesCal(d);
  const r = el.getBoundingClientRect();
  if (e && e.clientX) SES.a.currentTime = SES.a.duration * Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
}

// ================================================================== medya bankası (anlamsal arama, fabrika/medya.py)
S.medya = S.medya || {};
function medyaBankasiHtml(kod) {
  const v = S.medya[kod] || (S.medya[kod] = {});
  if (v.durum === undefined || v.durum === null) {
    v.durum = false;
    fabrikaJson(["medya", "durum", kod]).then((d) => { v.durum = d; if (S.marka === kod && S.bolum === "video") cizTuval(); }).catch(() => { v.durum = { hata: true }; });
  }
  const d = v.durum || {};
  const r = v.sonuc && v.sonuc.sonuclar;
  const bilgi = !d.marka ? "" : !d.modeller ? "modeller eksik" : d.oge ? `${d.sahne} sahne · ${d.gorsel} görsel${d.dizinlenmemis ? ` · <a data-eylem="medyaDizinle">${d.dizinlenmemis} yeni dosyayı ekle</a>` : ""}`
    : `<a data-eylem="medyaDizinle">bankayı oluştur</a>`;
  return `<div class="kart medya-kart"><h3>${ikon("ara", 15)} Malzeme bankası <span class="sag cok-soluk">${v.dizinleniyor ? '<span class="donen"></span> dizinleniyor' : bilgi}</span></h3>
    <div class="arama-kutu"><input id="medyaSorgu" class="girdi" placeholder="Ne arıyorsun? ör. ızgarada köfte, dükkânın önü" value="${esc(v.sorgu || "")}">
      <button class="kucuk-dugme" data-eylem="medyaAra">${v.yukleniyor ? '<span class="donen"></span>' : ikon("ara", 14)}</button></div>
    ${v.hata ? `<div class="uyari-kutu">${esc(kisa(v.hata, 200))}</div>` : ""}
    ${v.sonuc && v.sonuc.ingilizce ? `<div class="cok-soluk kucuk-not">aranan: ${esc(v.sonuc.ingilizce)}</div>` : ""}
    ${r ? (r.length ? `<div class="medya-izgara">${r.map((o) => `<div class="medya-oge" title="${esc(o.yol)}${o.konusma ? "\n«" + esc(o.konusma) + "»" : ""}">
        <button class="mo-kare" data-eylem="dosyaAc" data-yol="${esc(o.yol)}"><img loading="lazy" src="${dosyaSrc(o.kare || o.yol)}" alt="">
          ${o.tur === "video" ? `<span class="mo-sure mono">${o.bas.toFixed(1)}–${o.son.toFixed(1)} sn</span>` : ""}</button>
        <div class="mo-alt"><span>${esc(kisa(dosyaAdi(o.yol), 22))}</span><button class="kucuk-dugme" data-eylem="medyaKullan" data-yol="${esc(o.yol)}" data-bas="${o.bas || ""}" data-son="${o.son || ""}" title="Sohbete ekle">${ikon("arti", 12)}</button></div></div>`).join("")}</div>`
      : '<div class="cok-soluk">Eşleşen malzeme yok.</div>') : ""}</div>`;
}

// bütün bölümlerin (site dahil) içerik çizimi: yazılan metin ve imleç korunur
{
  const _cizTuvalTemel = cizTuval;
  cizTuval = function (gir = false) { return odakKoru($("#tuval"), () => _cizTuvalTemel(gir)); };
}
