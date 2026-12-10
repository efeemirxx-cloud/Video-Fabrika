"use strict";
/* Video Fabrika paneli — arayüz.
   Rust kabuğu komutları: markalar, marka_json, fabrika, ajan_gonder, ajan_durdur, dosya_ac, bilgi, ilerleme, claude_bul. */

const T = window.__TAURI__;
const invoke = (k, a) => T.core.invoke(k, a);
const dosyaSrc = (p) => T.core.convertFileSrc(p);

// ------------------------------------------------------------------ ayarlar (kullanıcıya özel, uygulama verisinde)
const AYAR_VARSAYILAN = { isim: "", kurulum: false, saglayici: "claude", model: "claude-opus-5-5", caba: "xhigh", yetki: "onayli", animasyon: true, sira: [], uretimModu: "yari" };
function ayarYukle() {
  let a = {};
  try { a = JSON.parse(localStorage.getItem("vf.ayar") || "{}"); } catch { }
  const eski = localStorage.getItem("vf.model");  // önceki sürüm
  if (eski !== null && !a.model) a.model = eski === "sonnet" ? "claude-sonnet-5-5" : "claude-opus-5-5";
  // Aşama 3: onay kartı geldi — eski "okuma" varsayılanı (kullanıcı seçmediyse) "sorarak" olur
  if (a.yetki === "okuma" && !a.yetkiSecildi) a.yetki = "onayli";
  // 2026-12: ChatGPT/Gemini'nin yer tutucu kimlikleri gerçek modellere taşındı
  if (a.model === "chatgpt") a.model = "gpt-6.2-astra";
  if (a.model === "gemini") a.model = "gemini-4-hydrogen";
  return Object.assign({}, AYAR_VARSAYILAN, a);
}
const A = ayarYukle();
function ayarKaydet() {
  localStorage.setItem("vf.ayar", JSON.stringify(A));
  document.documentElement.classList.toggle("animsiz", !A.animasyon);
}

const SAGLAYICILAR = [
  { id: "claude", ad: "Claude", hazir: true, modeller: [
    { id: "claude-opus-5-5", ad: "Opus 5.5", not: "En yetenekli · kurgu, senaryo, zor işler" },
    { id: "claude-sonnet-5-5", ad: "Sonnet 5.5", not: "Hızlı · günlük sorular ve kısa işler" },
  ] },
  // Codex CLI modelleri (OpenAI, 2026-12): GPT-6.2 Astra/Sol, GPT-6.1 Terra, GPT-6 Luna — gpt-5.x Codex'ten çekildi
  { id: "chatgpt", ad: "ChatGPT", hazir: true, not: "Codex CLI · ChatGPT hesabınla", modeller: [
    { id: "gpt-6.2-astra", ad: "GPT-6.2 Astra", not: "En güçlü · zor kod, uygulama ve araştırma işleri" },
    { id: "gpt-6.2-sol", ad: "GPT-6.2 Sol", not: "Günlük işler · kodlama, yazı, çok kaynaklı iş" },
    { id: "gpt-6.1-terra", ad: "GPT-6.1 Terra", not: "Hızlı ve verimli · yazı, görsel anlama" },
    { id: "gpt-6-luna", ad: "GPT-6 Luna", not: "Hafif · özet, çıkarım, odaklı küçük işler" },
  ] },
  // Antigravity CLI (agy) modelleri; çaba model kimliğine eklenir (gemini-4-neon-high). Hydrogen her planda,
  // Neon ve Carbon Google AI Pro ister. Eski Gemini CLI kişisel hesaplarda 2026-06-18'den beri çalışmıyor.
  { id: "gemini", ad: "Gemini", hazir: true, not: "Antigravity CLI · Google hesabınla", modeller: [
    { id: "gemini-4-hydrogen", ad: "Gemini 4 Hydrogen", not: "Her planda · hızlı, araştırma ve ikinci görüş" },
    { id: "gemini-4-neon", ad: "Gemini 4 Neon", not: "En güçlü · Google AI Pro gerekir" },
    { id: "gemini-4-carbon", ad: "Gemini 4 Carbon", not: "Dengeli · Google AI Pro gerekir" },
  ] },
];
const CABALAR = [["medium", "Orta"], ["high", "Yüksek"], ["xhigh", "Ekstra yüksek"]];
function modelAdi(id) {
  for (const s of SAGLAYICILAR) for (const m of s.modeller || []) if (id && (id === m.id || id.startsWith(m.id))) return m.ad;
  return id || "";
}
// konuşma kimliği sağlayıcıya göre: Claude'unki s.oturum (eski kayıtlarla uyumlu), diğerleri s.oturumlar[sağlayıcı]
function oturumAl(s, sg) { return sg === "claude" ? s.oturum || null : (s.oturumlar || {})[sg] || null; }
function oturumYaz(s, id) { const sg = S.ajanSaglayici || "claude"; if (sg === "claude") s.oturum = id; else (s.oturumlar = s.oturumlar || {})[sg] = id; }
function saglayiciBul(model) { for (const s of SAGLAYICILAR) for (const m of s.modeller || []) if (m.id === model) return s.id; return "claude"; }
const cabaAdi = (c) => (CABALAR.find((x) => x[0] === c) || [c, c])[1];

// ------------------------------------------------------------------ durum
const S = {
  ekran: "acilis",            // kurulum | acilis | calisma
  markalar: [],
  marka: null, bolum: "pano",
  sohbetler: {}, aktif: {}, taslak: {},   // kod → sohbet listesi / aktif sohbet kimliği / gönderilmemiş yeni sohbet
  pano: {}, ilerleme: {},
  kit: {}, agac: {}, metin: {}, video: {}, sahne: {}, videoSec: {}, kaliteSurer: null, karsi: {}, uretim: {},
  acik: new Set(["/Kimlik", "/Kesin bilgiler", "/Stil", "/Kurallar"]),
  secili: null,
  mesgul: false, ajanMarka: null, ajanSohbet: null, ajanNesil: 0, gonderiliyor: false, durduruldu: false,
  aktifMsj: null, claudeYolu: "", claudeBulundu: undefined, bilgi: null, modelGercek: "",
  bekleyenIstek: null, acilisDurum: "",
  ayarlar: false, ayarBolum: "profil", silinenler: null, anahtarlar: null, anahtarMesaj: "",
  gecmisAcik: false, sihirbaz: null, onay: null, kurulumAdim: 0,
  gir: true,                  // bir sonraki çizimde giriş animasyonu
};

const BOLUMLER = [["pano", "Pano"], ["tasarim", "Tasarım"], ["video", "Video"], ["animasyon", "Animasyon"], ["ilham", "İlham"], ["hafiza", "Hafıza"]];
const BOLUM_AD = Object.fromEntries(BOLUMLER);
const STIL_BOLUM = { tasarim: "Tasarım", video: "Video", animasyon: "Animasyon" };

const ONERILER = {
  pano: [["Bu hafta ne paylaşalım?", "Markaya uygun 3 içerik fikri"], ["Markanın hafızasını özetle", "Ne biliyorsun, ne eksik?"], ["Onay bekleyen bilgileri listele", "Tahmin edilmiş ya da doğrulanmamış her şey"]],
  tasarim: [["Yeni bir Instagram gönderisi tasarla", "Markanın fontu, rengi ve kurallarıyla"], ["Broşürü güncelle", "Mevcut tasarımı marka hafızasına göre düzenle"], ["Story şablonu hazırla", "9:16, marka kiti ile"]],
  video: [["Search Console ve trendlerden 3 video konusu bul", "Konu araştırması + gerekçe"], ["Çekimlerden 20 saniyelik reels kurgula", "video-fabrika motoru ile"], ["Şehir tanıtımı videosu fikri ver", "Şehirle açılıp mekâna gelen video"]],
  animasyon: [["Yeni bir animasyon konsepti ve senaryo yaz", "Konsept → senaryo → revizyon"], ["Karakter referanslarını planla", "Tutarlı karakter için referans görseller"], ["Sahne sahne Flow promptları hazırla", "Süreklilik: her sahne öncekinin son karesinden"]],
};

// Açılış ekranı: markalardan otomatik üretilen örnek istekler (yeni marka eklenince kendiliğinden çoğalır).
const ORNEK_KALIP = [
  (m) => `${m.k} için yeni bir reels kurgula`,
  (m) => `${m.k} için kısa bir animasyon hazırla`,
  (m) => `${m.k} için bu hafta ne paylaşalım?`,
  (m) => m.sehir ? `${m.k} için ${m.sehir} videosu fikri ver` : `${m.k} için şehir videosu fikri ver`,
  (m) => `${m.k} için Instagram gönderisi tasarla`,
  (m) => `${m.k} için story şablonu hazırla`,
  (m) => `${m.k} hafızasında eksik ne var?`,
  (m) => `${m.k} için 3 video konusu bul`,
];
const SELAMLAR = [
  (i) => `Bugün ne yapmak istiyorsun${i}?`,
  (i) => `Hangi markayla başlıyoruz${i}?`,
  (i) => `Bugün ne üretelim${i}?`,
  (i) => `${gunSelami()}${i}. Ne yapalım?`,
  (i) => `Aklında hangi fikir var${i}?`,
  (i) => `Sıradaki iş ne${i}?`,
];
function gunSelami() {
  const s = new Date().getHours();
  return s < 5 ? "İyi geceler" : s < 11 ? "Günaydın" : s < 17 ? "İyi günler" : s < 22 ? "İyi akşamlar" : "İyi geceler";
}

// ------------------------------------------------------------------ yardımcılar
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const kisa = (s, n = 80) => { s = String(s ?? ""); return s.length > n ? s.slice(0, n - 1) + "…" : s; };
const saat = () => new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const markaBul = (kod) => S.markalar.find((m) => m.kod === kod);
const dosyaAdi = (p) => String(p || "").split(/[\\/]/).pop();
const kisaAd = (m) => (m.ad && m.ad.length <= 24 ? m.ad : m.kisa_ad) || String(m.ad || m.kod).split(/\s+/).slice(0, 2).join(" ");
const yeniId = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
const karistir = (l) => { const a = [...l]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const resimMi = (p) => /\.(png|jpe?g|webp|gif)$/i.test(p || "");
const videoMu = (p) => /\.(mp4|mov|m4v|webm)$/i.test(p || "");
function tarihYaz(z) {
  const d = new Date(z), b = new Date();
  const g = Math.round((new Date(b.toDateString()) - new Date(d.toDateString())) / 864e5);
  const s = d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  return g === 0 ? `Bugün ${s}` : g === 1 ? `Dün ${s}` : d.toLocaleDateString("tr-TR", { day: "numeric", month: "short" }) + " " + s;
}
function sureYaz(sn) {
  sn = Math.max(0, Math.round(sn || 0));
  return sn < 60 ? `${sn} sn` : `${Math.floor(sn / 60)} dk ${String(sn % 60).padStart(2, "0")} sn`;
}

function hexRgb(h) {
  const m = /^#?([0-9a-f]{6})$/i.exec(h || "");
  if (!m) return [140, 140, 140];
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function cssRenk(deger, yedek = "#888888") {
  return /^#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(String(deger)) ? deger : yedek;
}
function yaziRengi(h) {
  const [r, g, b] = hexRgb(h).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.4 ? "#141414" : "#ffffff";
}
function vurguAyarla(renk) {
  renk = cssRenk(renk);
  const r = document.documentElement.style;
  const [a, b, c] = hexRgb(renk);
  r.setProperty("--vurgu", renk);
  r.setProperty("--vurgu-yumusak", `rgba(${a},${b},${c},.16)`);
  r.setProperty("--vurgu-yazi", yaziRengi(renk));
}

function satirIci(s) {
  return s
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*\w])\*([^*\s][^*]*?)\*(?!\w)/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" data-eylem="link">$1</a>');
}
// Paragraf satırlarını birleştir: uzun (elle sarılmış) satırdan sonra boşluk, kısa satırdan sonra satır sonu.
function paraBirlestir(p) {
  return p.reduce((a, s, i) => i === 0 ? s : a + (p[i - 1].replace(/<[^>]+>/g, "").length >= 70 ? " " : "<br>") + s, "");
}
/** Küçük markdown çevirici (başlık, liste, tablo, kod, kalın/italik, bağlantı). */
function md(t) {
  if (!t) return "";
  const kodlar = [];
  t = String(t).replace(/```[\w-]*\n?([\s\S]*?)```/g, (_, c) => { kodlar.push(c); return `\u0000K${kodlar.length - 1}\u0000`; });
  const satirlar = esc(t).split("\n");
  const out = [];
  let para = [], liste = null, tablo = [];
  const kapat = () => {
    if (para.length) { out.push("<p>" + paraBirlestir(para) + "</p>"); para = []; }
    if (liste) { out.push(`</${liste}>`); liste = null; }
    if (tablo.length) {
      const satir = tablo.filter((x) => !/^\s*\|?\s*:?-{2,}/.test(x)).map((x) => x.trim().replace(/^\||\|$/g, "").split("|").map((h) => h.trim()));
      out.push("<table>" + satir.map((r, i) => "<tr>" + r.map((h) => i === 0 ? `<th>${satirIci(h)}</th>` : `<td>${satirIci(h)}</td>`).join("") + "</tr>").join("") + "</table>");
      tablo = [];
    }
  };
  for (const s of satirlar) {
    let m;
    if (/^\u0000K\d+\u0000$/.test(s.trim())) { kapat(); out.push(s.trim()); continue; }
    if (/^\s*\|.*\|\s*$/.test(s)) { if (para.length || liste) { const t2 = tablo; tablo = []; kapat(); tablo = t2; } tablo.push(s); continue; }
    if (tablo.length) kapat();
    if ((m = s.match(/^(#{1,4})\s+(.*)/))) { kapat(); out.push(`<h4>${satirIci(m[2])}</h4>`); continue; }
    if ((m = s.match(/^\s*[-*•]\s+(.*)/))) { if (para.length) { out.push("<p>" + paraBirlestir(para) + "</p>"); para = []; } if (liste !== "ul") { if (liste) out.push(`</${liste}>`); out.push("<ul>"); liste = "ul"; } out.push(`<li>${satirIci(m[1])}</li>`); continue; }
    if ((m = s.match(/^\s*\d+[.)]\s+(.*)/))) { if (para.length) { out.push("<p>" + paraBirlestir(para) + "</p>"); para = []; } if (liste !== "ol") { if (liste) out.push(`</${liste}>`); out.push("<ol>"); liste = "ol"; } out.push(`<li>${satirIci(m[1])}</li>`); continue; }
    if (!s.trim()) { kapat(); continue; }
    if (liste && /^\s{2,}\S/.test(s) && /<\/li>$/.test(out[out.length - 1])) {
      out[out.length - 1] = out[out.length - 1].replace(/<\/li>$/, " " + satirIci(s.trim()) + "</li>");
      continue;
    }
    if (liste) { out.push(`</${liste}>`); liste = null; }
    para.push(satirIci(s));
  }
  kapat();
  return out.join("").replace(/\u0000K(\d+)\u0000/g, (_, i) => `<pre><code>${esc(kodlar[+i])}</code></pre>`);
}

// ------------------------------------------------------------------ simgeler
const IKON = {
  ev: '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  pano: '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
  tasarim: '<path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M14 6l4 4"/>',
  video: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9.5v5l4.5-2.5z"/>',
  animasyon: '<path d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7-4.7-1.8 4.7-1.8z"/><path d="M19 15l.7 1.8 1.8.7-1.8.7L19 20l-.7-1.8-1.8-.7 1.8-.7z"/>',
  ilham: '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.6 10.8c.7.6 1.1 1.3 1.1 2.2h5c0-.9.4-1.6 1.1-2.2A6 6 0 0 0 12 3z"/>',
  hafiza: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
  ayar: '<path d="M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  gonder: '<path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/>',
  dur: '<rect x="7" y="7" width="10" height="10" rx="1.5" fill="currentColor"/>',
  arti: '<path d="M12 5v14M5 12h14"/>',
  klasor: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  dosya: '<path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z"/><path d="M14 3v5h5"/>',
  yenile: '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7"/>',
  gecmis: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
  asagi: '<path d="m6 9 6 6 6-6"/>',
  sag: '<path d="m9 6 6 6-6 6"/>',
  tik: '<path d="M5 12.5 10 17l9-10"/>',
  cop: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  nokta3: '<circle cx="5" cy="12" r="1.3" fill="currentColor"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/><circle cx="19" cy="12" r="1.3" fill="currentColor"/>',
  tut: '<circle cx="9" cy="6" r="1.2" fill="currentColor"/><circle cx="15" cy="6" r="1.2" fill="currentColor"/><circle cx="9" cy="12" r="1.2" fill="currentColor"/><circle cx="15" cy="12" r="1.2" fill="currentColor"/><circle cx="9" cy="18" r="1.2" fill="currentColor"/><circle cx="15" cy="18" r="1.2" fill="currentColor"/>',
  kapat: '<path d="M6 6l12 12M18 6 6 18"/>',
  katman: '<rect x="3" y="7" width="12" height="12" rx="2"/><path d="M9 4h10a2 2 0 0 1 2 2v10"/>',
  plan: '<path d="M9 6h11M9 12h11M9 18h11"/><path d="m3.5 6 1 1 2-2M3.5 12l1 1 2-2M3.5 18l1 1 2-2"/>',
  kontrol: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
  teslim: '<path d="M20 7 9.5 17.5 4 12"/>',
  kivilcim: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8"/>',
  oynat: '<path d="M8 5v14l11-7z" fill="currentColor"/>',
  duraklat: '<rect x="7" y="5" width="3.5" height="14" rx="1" fill="currentColor"/><rect x="13.5" y="5" width="3.5" height="14" rx="1" fill="currentColor"/>',
  kalkan: '<path d="M12 3 4 6v6c0 4.5 3.4 8.3 8 9 4.6-.7 8-4.5 8-9V6z"/>',
  kilit: '<circle cx="8" cy="15" r="4"/><path d="M10.8 12.2 20 3M16 7l3 3M14 9l2 2"/>',
};
const ikon = (ad, boy = 20) => `<svg viewBox="0 0 24 24" width="${boy}" height="${boy}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${IKON[ad] || ""}</svg>`;
function saglayiciLogo(id) {
  if (id === "claude") return '<i class="s-logo" style="background:#d97757"></i>';
  if (id === "chatgpt") return '<i class="s-logo" style="background:#10a37f"></i>';
  return '<i class="s-logo" style="background:linear-gradient(135deg,#4285f4,#9b72cb,#d96570)"></i>';
}

// ------------------------------------------------------------------ sohbetler (marka başına çok sohbet, geçmiş)
function sohbetler(kod) {
  if (!S.sohbetler[kod]) {
    let l = null;
    try { l = JSON.parse(localStorage.getItem("vf.sohbetler." + kod) || "null"); } catch { }
    if (!Array.isArray(l)) {  // önceki sürümün tek sohbetini taşı
      l = [];
      let eski = [];
      try { eski = JSON.parse(localStorage.getItem("vf.sohbet." + kod) || "[]"); } catch { }
      if (eski.length) {
        const ot = ["varsayilan", "opus", "sonnet"].map((m) => localStorage.getItem(`vf.oturum.${kod}.${m}`)).find(Boolean) || null;
        l.push({ id: yeniId(), baslik: baslikCikar(eski), z: Date.now(), oturum: ot, mesajlar: eski });
      }
    }
    S.sohbetler[kod] = l;
  }
  return S.sohbetler[kod];
}
function baslikCikar(mesajlar) {
  const k = mesajlar.find((m) => m.rol === "kullanici");
  return k ? kisa((k.gorunen || k.metin).replace(/\s+/g, " "), 64) : "Yeni sohbet";
}
/** Aktif sohbet: listede kayıtlı olan ya da henüz mesaj atılmamış taslak. */
function aktifSohbet(kod) {
  const l = sohbetler(kod);
  const id = S.aktif[kod] !== undefined ? S.aktif[kod] : localStorage.getItem("vf.aktif." + kod);
  let s = l.find((x) => x.id === id);
  if (!s && S.aktif[kod] === undefined && l.length && id !== "taslak") s = [...l].sort((a, b) => b.z - a.z)[0];
  if (!s) {
    if (!S.taslak[kod]) S.taslak[kod] = { id: yeniId(), baslik: "", z: Date.now(), oturum: null, mesajlar: [] };
    s = S.taslak[kod];
  }
  S.aktif[kod] = s.id;
  return s;
}
function sohbetDepoFiltresi(alan, deger) {
  if (["girdi", "aciklama"].includes(alan)) return undefined;
  if (typeof deger !== "string") return deger;
  return deger
    .replace(/\b([\w-]*api[_-]?(?:key|anahtar)|[\w-]*[_-]token|authorization|password|parola|secret|token)(["']?\s*[:=]\s*["']?(?:bearer\s+)?)(?!\[gizli\])[^"'\s,;}\]]+/gi, "$1$2[gizli]")
    .replace(/\b(Bearer\s+)[A-Za-z0-9._~+\/=-]+/gi, "$1[gizli]");
}
function sohbetKaydet(kod) {
  try {
    const l = sohbetler(kod).sort((a, b) => b.z - a.z).slice(0, 60).map((s) => ({ ...s, mesajlar: s.mesajlar.slice(-80) }));
    localStorage.setItem("vf.sohbetler." + kod, JSON.stringify(l, sohbetDepoFiltresi));
    const a = aktifSohbet(kod);
    localStorage.setItem("vf.aktif." + kod, l.some((x) => x.id === a.id) ? a.id : "taslak");
    const p = panoAl(kod);
    localStorage.setItem("vf.pano." + kod, JSON.stringify({ ...p, adimlar: p.adimlar.slice(-60).map(({ a, ...adim }) => adim), dosyalar: p.dosyalar.slice(-30) }, sohbetDepoFiltresi));
  } catch { }
}
function panoAl(kod) {
  if (!S.pano[kod]) {
    let p = null;
    try { p = JSON.parse(localStorage.getItem("vf.pano." + kod) || "null"); } catch { }
    S.pano[kod] = Object.assign({ durum: "bos", plan: "", yapilacaklar: [], adimlar: [], dosyalar: [], asamalar: {}, asama: null }, p || {});
    if (S.pano[kod].durum === "calisiyor") S.pano[kod].durum = "durdu";
  }
  return S.pano[kod];
}

// ------------------------------------------------------------------ veri
async function kitAl(kod) {
  if (!S.kit[kod]) { try { S.kit[kod] = JSON.parse(await invoke("marka_json", { kod })); } catch { S.kit[kod] = {}; } }
  return S.kit[kod];
}
async function agacAl(kod, yenile = false) {
  if (!S.agac[kod] || yenile) { try { S.agac[kod] = JSON.parse(await invoke("fabrika", { args: ["agac", kod, "--json"] })); } catch (e) { S.agac[kod] = { hata: String(e), dallar: [] }; } }
  return S.agac[kod];
}
async function dugumAl(kod, yol, yenile = false) {
  const k = kod + "::" + yol;
  if (S.metin[k] === undefined || yenile) { try { S.metin[k] = await invoke("fabrika", { args: ["dugum", kod, yol] }); } catch { S.metin[k] = ""; } }
  return S.metin[k];
}
function markalariSirala(l) {
  const sira = A.sira || [];
  const yer = (k) => { const i = sira.indexOf(k); return i < 0 ? 1e6 : i; };
  return l.map((m, i) => [m, i]).sort((a, b) => yer(a[0].kod) - yer(b[0].kod) || a[1] - b[1]).map((x) => x[0]);
}
async function markalariYukle() {
  try { S.markalar = markalariSirala(await invoke("markalar")); } catch { S.markalar = []; }
}

// ------------------------------------------------------------------ zamanlayıcılar (ekran değişince temizlenir)
const Z = { liste: [] };
function zamanla(f, ms) { const id = setInterval(f, ms); Z.liste.push(id); return id; }
function zamanlayicilariTemizle() { Z.liste.forEach(clearInterval); Z.liste = []; }

// ------------------------------------------------------------------ ekran çizimi
function ciz() {
  const u = $("#uygulama");
  const taslak = $("#mesaj")?.value;
  // yeniden çizimde yazılan metin ve imleç kaybolmasın (odaktaki alan, kimliğiyle)
  const od = document.activeElement, odId = od && od.id && /^(INPUT|TEXTAREA)$/.test(od.tagName) ? od.id : "";
  const odDeger = odId ? od.value : "", odBas = odId ? od.selectionStart : 0, odSon = odId ? od.selectionEnd : 0;
  zamanlayicilariTemizle();
  menuKapat();
  const gir = S.gir; S.gir = false;
  if (S.ekran === "kurulum") {
    u.innerHTML = kurulumHtml();
    setTimeout(() => $("#kurulumIsim")?.focus(), 30);
  } else if (S.ekran === "acilis") {
    document.documentElement.style.removeProperty("--vurgu");
    u.innerHTML = acilisHtml();
    $("#istek")?.focus();
    acilisCanlandir();
  } else {
    u.innerHTML = calismaHtml();
    if (taslak) $("#mesaj").value = taslak;
    cizSohbet(true);
    cizTuval(gir);
    calismaCanlandir();
  }
  if (odId) {
    const y = document.getElementById(odId);
    if (y) {
      if (!y.value && odDeger) y.value = odDeger;
      if (document.activeElement !== y) { y.focus({ preventScroll: true }); try { y.setSelectionRange(odBas, odSon); } catch { } }
    }
  }
  if (gir) u.firstElementChild?.classList.add("ekran-gir");
  // Açık pencereler: yalnız ilk açılışta (ve adım/bölüm değişince içerikte) canlansın; her yeniden çizimde değil.
  const simdi = {};
  const pencere = (ad, html, ic) => {
    u.insertAdjacentHTML("beforeend", html);
    const p = u.lastElementChild;
    const once = acikPencereler[ad];
    if (once !== undefined) {
      p.classList.add("sabit");
      if (once === ic) p.classList.add("sabit-ic");
    }
    simdi[ad] = ic;
  };
  if (S.ayarlar) pencere("ayarlar", ayarlarHtml(), S.ayarBolum);
  if (S.sihirbaz) pencere("sihirbaz", sihirbazHtml(), S.sihirbaz.adim);
  if (S.onay) pencere("onay", onayHtml2(), S.onay.baslik);
  acikPencereler = simdi;
}
let acikPencereler = {};
/** Ekran/bölüm geçişi: animasyonla yeniden çiz. */
function gecis() { S.gir = true; ciz(); }

function logoKutu(m, boy = 42) {
  const ic = m.logo ? `<img src="${dosyaSrc(m.logo)}" alt="">` : esc((m.kisa_ad || m.ad || m.kod).slice(0, 1));
  const zemin = m.logo ? (m.logo_koyu === false ? "#f2f1ec" : "#0b0b0d") : m.renk;
  return `<span class="logo-kutu" style="width:${boy}px;height:${boy}px;background:${cssRenk(zemin, "transparent")};color:${yaziRengi(m.renk)}">${ic}</span>`;
}
// Ürün adı ve işareti (kimlik/uret.py üretir): siyah-beyaz çark + turkuaz oynat + yeşil ışık. anim: çark tik tik döner.
const URUN_AD = "Chronvane";
const SAAT_VURGU = "#0FA3A0";
function amblem(boy = 22, anim = false) {
  return `<img class="amblem-i" src="kimlik/isaret${anim && A.animasyon ? "-animasyon" : ""}.svg" alt="" width="${boy}" height="${boy}">`;
}
/** Yalnız ana sayfa: gri, gritty metal çarklar. Yerleşim ve hızlar kimlik/zemin/sahne.js'ten (eşleşen dişler, hız dişle
 *  ters orantılı). Sade tutulur: üç çark, sağ kenarda, içeriğe doğru solar. Animasyon kapalıysa durur. */
const CARK_SADE = ["c1", "c2", "c4"];
function carkZemin() {
  const sahne = (window.CARK_SAHNE || []).filter((g) => CARK_SADE.includes(g.ad));
  if (!sahne.length) return "";
  const c = sahne.map((g) => `<img src="kimlik/zemin/${g.ad}.png" alt="" style="left:${g.x / 10}%;top:${g.y / 10}%;width:${g.boy / 10}%;height:${g.boy / 10}%;animation-duration:${g.sure}s;--yon:${g.yon * 360}deg">`).join("");
  return `<div class="cark-zemin${A.animasyon ? "" : " durgun"}"><div class="cark-sahne">${c}</div></div>`;
}

// ------------------------------------------------------------------ kurulum (ilk açılış)
function kurulumHtml() {
  const adim = S.kurulumAdim;
  let ic = "";
  if (adim === 0) {
    ic = `<div class="kurulum-amblem">${amblem(96, true)}</div>
      <div class="amblem-ad kurulum-ad">${URUN_AD.toUpperCase()}</div>
      <h1>Hoş geldin</h1>
      <p>Markaların için tasarım, video ve animasyon üreten masaüstü stüdyon. Her markanın fontunu, rengini, tarzını ve
      kurallarını hatırlar; yapay zekâ bu hafızayla çalışır. Birkaç adımda hazırlayalım.</p>
      <button class="ana-dugme" data-eylem="kurulumIleri">Başlayalım ${ikon("sag", 16)}</button>`;
  } else if (adim === 1) {
    ic = `<h1>Sana nasıl hitap edelim?</h1>
      <p>Ana sayfada ve yapay zekâ seninle konuşurken bu adı kullanacak.</p>
      <input id="kurulumIsim" class="buyuk-girdi" placeholder="Adın" value="${esc(A.isim)}" maxlength="40" autocomplete="off">
      <button class="ana-dugme" data-eylem="kurulumIsim">Devam ${ikon("sag", 16)}</button>`;
  } else if (adim === 2) {
    const bul = S.claudeBulundu;
    ic = `<h1>Yapay zekâ</h1>
      <p>Panel, bilgisayarındaki Claude Code'u kendi Claude hesabınla kullanır. Birden çok hesabın varsa bir sonraki adımda ekleyebilirsin.</p>
      <div class="kontrol-satir ${bul ? "iyi" : bul === null ? "kotu" : ""}">${bul === undefined ? '<span class="donen"></span> Claude aranıyor…'
        : bul ? `${ikon("tik", 18)} Claude bulundu <span class="mono cok-soluk">${esc(kisa(bul, 70))}</span>`
        : `${ikon("kapat", 18)} Claude Desktop bulunamadı. Kurup giriş yaptığında panel onu kendiliğinden kullanır.`}</div>
      <div class="secim-baslik">Varsayılan model</div>
      <div class="model-kartlar">${SAGLAYICILAR[0].modeller.map((m) => `<button class="model-kart ${A.model === m.id ? "secili" : ""}" data-eylem="modelSec" data-model="${m.id}" data-yerinde="1">${saglayiciLogo("claude")}<b>Claude ${esc(m.ad)}</b><small>${esc(m.not)}</small></button>`).join("")}</div>
      <div class="secim-baslik">Çaba</div>
      <div class="segment">${CABALAR.map(([c, ad]) => `<button class="${A.caba === c ? "secili" : ""}" data-eylem="cabaSec" data-caba="${c}" data-yerinde="1">${ad}</button>`).join("")}</div>
      <div class="cok-soluk kucuk-not">ChatGPT ve Gemini de model menüsünde. Tüm seçimler sonra Ayarlar'dan değişir.</div>
      <button class="ana-dugme" data-eylem="kurulumIleri">Devam ${ikon("sag", 16)}</button>`;
  } else if (adim === 3) {
    ic = `<h1>Bağlantılar</h1>
      <p>Hesaplar ve tarayıcı girişleri. Hepsini şimdi yapmak zorunda değilsin; Ayarlar › Kurulum rehberi'nde her zaman duruyor.</p>
      ${rehberHtml(true)}
      <div class="satir-dugmeler"><button class="ana-dugme" data-eylem="kurulumIleri">Devam ${ikon("sag", 16)}</button>
        <button class="kucuk-dugme" data-eylem="kurulumIleri">Şimdilik geç</button></div>`;
  } else {
    ic = `<div class="kurulum-amblem">${ikon("tik", 40)}</div>
      <h1>Hazırsın${A.isim ? ", " + esc(A.isim) : ""}</h1>
      <p>Ne yapmak istediğini yaz; yapay zekâ markanın hafızasıyla seni doğru ekrana götürür.</p>
      <ul class="ipucu-liste">
        <li>${ikon("arti", 16)} <span><b>Marka ekle</b> — formu doldur, eksikleri Claude sorarak tamamlar</span></li>
        <li>${ikon("pano", 16)} <span><b>Pano</b> — yapay zekânın ne yaptığını ve renderı canlı izle</span></li>
        <li>${ikon("gecmis", 16)} <span><b>Geçmiş</b> — her markanın eski sohbetleri saklanır</span></li>
        <li>${ikon("ayar", 16)} <span><b>Ayarlar</b> — model, çaba, yetkiler, marka sırası</span></li>
      </ul>
      <button class="ana-dugme" data-eylem="kurulumBitir">Başla ${ikon("sag", 16)}</button>`;
  }
  const noktalar = [0, 1, 2, 3, 4].map((i) => `<i class="${i === adim ? "aktif" : i < adim ? "gecti" : ""}"></i>`).join("");
  return `<div class="kurulum">
    <div class="aurora"><i style="background:#0FA3A0"></i><i style="background:#22B455"></i><i style="background:#9AA0A0"></i></div>
    <div class="kurulum-kart" key="${adim}">
      ${adim > 0 ? `<button class="geri-dugme" data-eylem="kurulumGeri">${ikon("sag", 16)} Geri</button>` : ""}
      <div class="kurulum-ic">${ic}</div>
      <div class="noktalar">${noktalar}</div>
    </div>
    <div class="kurulum-alt">${URUN_AD} · sürüm ${esc(S.bilgi?.surum || "")}</div>
  </div>`;
}

// ------------------------------------------------------------------ açılış ekranı
function ornekler() {
  const l = [];
  S.markalar.forEach((m, mi) => ORNEK_KALIP.forEach((f, fi) => l.push({ m, metin: f({ k: kisaAd(m), sehir: m.sehir }), anahtar: mi * 100 + fi })));
  return l;
}
function cipSec(n = 4) {
  // her markadan en az bir tane, sonra karışık
  const l = karistir(ornekler());
  const secilen = [], gorulen = new Set();
  for (const x of l) if (!gorulen.has(x.m.kod) && secilen.length < n) { secilen.push(x); gorulen.add(x.m.kod); }
  for (const x of l) if (secilen.length < n && !secilen.includes(x)) secilen.push(x);
  return karistir(secilen);
}
function ciplerHtml() {
  return cipSec(4).map((x) => `<button class="cip" data-eylem="ornekIstek" data-metin="${esc(x.metin)}"><span class="nokta" style="background:${cssRenk(x.m.renk)}"></span>${esc(x.metin)}</button>`).join("");
}
function selamMetni(i) {
  const isim = A.isim ? `, ${A.isim}` : "";
  return SELAMLAR[i % SELAMLAR.length](isim);
}

function markaKartHtml(m) {
  return `<div class="marka-kart" data-eylem="markaAc" data-kod="${esc(m.kod)}" data-surukle="1" title="Sürükleyerek sırala">
      ${logoKutu(m)}
      <span class="kart-yazi"><div class="ad">${esc(m.ad)}</div><div class="alt">${esc([m.sehir, (m.sektor || "").split("(")[0].trim()].filter(Boolean).join(" · ") || "bilgi bekleniyor")}</div></span>
      <button class="kart-menu" data-eylem="markaMenu" data-kod="${esc(m.kod)}" title="Seçenekler">${ikon("nokta3", 18)}</button>
    </div>`;
}

function acilisHtml() {
  const soru = S.bekleyenIstek ? `<div class="soru gir-kucuk"><p>Bu istek hangi marka için?</p><div class="cipler" style="margin:0">${S.markalar.map((m) => `<button class="cip" data-eylem="markaSecIstek" data-kod="${esc(m.kod)}"><span class="nokta" style="background:${cssRenk(m.renk)}"></span>${esc(m.ad)}</button>`).join("")}</div></div>` : "";
  vurguAyarla(SAAT_VURGU);
  S.selamSira = Math.floor(Math.random() * SELAMLAR.length);
  return `
  <div class="acilis">
    <aside class="yan">
      <div class="amblem">${amblem(30)} <span class="amblem-ad">${URUN_AD.toUpperCase()}</span></div>
      <div class="ust-baslik">Markalar <span class="cok-soluk" style="letter-spacing:0">${S.markalar.length || ""}</span></div>
      <div class="marka-liste" data-sirala="1">${S.markalar.map(markaKartHtml).join("") || '<div class="cok-soluk" style="padding:10px">Yükleniyor…</div>'}</div>
      <div class="yan-alt">
        <button class="ekle" data-eylem="sihirbazAc">${ikon("arti", 18)} Marka ekle</button>
        <button class="yan-ayar" data-eylem="ayarlarAc" title="Ayarlar">${ikon("ayar", 19)}</button>
      </div>
    </aside>
    <main class="orta">
      ${carkZemin()}
      <div class="istek-alani">
        <h1><span class="selam" id="selam">${esc(selamMetni(S.selamSira))}</span></h1>
        <div class="istek-kutu buyuk">
          <textarea id="istek" rows="2" placeholder=""></textarea>
          <div class="kutu-alt">
            <span class="ipucu" style="margin-left:auto">Enter ile gönder</span>
            <button class="gonder" data-eylem="istekGonder" title="Gönder">${ikon("gonder", 18)}</button>
          </div>
        </div>
        ${soru}
        <div class="durum-satir">${S.acilisDurum}</div>
        <div class="cipler" id="cipler">${ciplerHtml()}</div>
      </div>
    </main>
  </div>`;
}

/** Açılış ekranı canlılığı: dönen selam, yazılan öneri metni, değişen öneri düğmeleri. */
function acilisCanlandir() {
  // selam
  zamanla(() => {
    const el = $("#selam");
    if (!el || !A.animasyon) return;
    el.classList.remove("gir"); el.classList.add("cik");
    setTimeout(() => {
      S.selamSira = (S.selamSira + 1) % SELAMLAR.length;
      el.textContent = selamMetni(S.selamSira);
      el.classList.remove("cik"); void el.offsetWidth; el.classList.add("gir");
    }, 340);
  }, 7000);
  // yer tutucu: markalardan üretilen örnekler daktilo gibi yazılır
  const t = $("#istek");
  const liste = karistir(ornekler().map((x) => x.metin));
  if (!liste.length) { if (t) t.placeholder = "Ne yapmak istediğini yaz"; return; }
  let i = 0, harf = 0, yon = 1, bekle = 0;
  const yaz = () => {
    const el = $("#istek");
    if (!el) return;
    if (!A.animasyon) { el.placeholder = "ör. " + liste[i]; return; }
    if (bekle > 0) { bekle--; return; }
    const hedef = liste[i];
    harf += yon;
    if (yon > 0 && harf >= hedef.length) { harf = hedef.length; yon = -1; bekle = 48; }
    else if (yon < 0 && harf <= 0) { harf = 0; yon = 1; i = (i + 1) % liste.length; bekle = 6; }
    el.placeholder = (harf ? "ör. " : "") + hedef.slice(0, harf);  // sahte imleç yok: odaktaki gerçek imleçle iki imleç görünüyordu
    if (yon < 0 && bekle === 0) harf -= 1;  // silerken daha hızlı
  };
  yaz();
  zamanla(yaz, 42);
  // öneri düğmeleri
  zamanla(() => {
    const k = $("#cipler");
    if (!k || k.matches(":hover") || !A.animasyon) return;
    k.classList.add("solar");
    setTimeout(() => { k.innerHTML = ciplerHtml(); k.classList.remove("solar"); }, 260);
  }, 11000);
}

// ------------------------------------------------------------------ model seçici
function modelDugmeHtml() {
  const sg = SAGLAYICILAR.find((x) => x.id === saglayiciBul(A.model)) || SAGLAYICILAR[0];
  return `<button class="model-dugme" data-eylem="modelMenu" title="${esc(`${sg.ad} ${modelAdi(A.model)} · çaba: ${cabaAdi(A.caba)}`)}">${saglayiciLogo(sg.id)}<b>${esc(sg.ad)}</b><span>${esc(modelAdi(A.model))}</span>${ikon("asagi", 14)}</button>`;
}
function modelMenuHtml() {
  const satir = SAGLAYICILAR.map((x) => {
    const alt = x.hazir
      ? `<div class="alt-ic">
          <div class="menu-baslik">${esc(x.ad)} modeli</div>
          ${x.modeller.map((m) => `<button class="menu-oge ${A.model === m.id ? "secili" : ""}" data-eylem="modelSec" data-model="${m.id}"><span><b>${esc(m.ad)}</b><small>${esc(m.not)}</small></span>${A.model === m.id ? ikon("tik", 16) : ""}</button>`).join("")}
          <div class="menu-ayrac"></div>
          <div class="menu-baslik">Çaba</div>
          ${CABALAR.map(([c, ad]) => `<button class="menu-oge ${A.caba === c ? "secili" : ""}" data-eylem="cabaSec" data-caba="${c}"><span><b>${ad}</b></span>${A.caba === c ? ikon("tik", 16) : ""}</button>`).join("")}
        </div>`
      : `<div class="alt-ic"><div class="menu-bos">${esc(x.not)}<br><span class="rozet">Yakında</span></div></div>`;
    return `<div class="saglayici ${x.hazir ? "" : "pasif"} ${A.saglayici === x.id ? "secili" : ""}">
      ${saglayiciLogo(x.id)}<b>${esc(x.ad)}</b><small>${x.hazir ? esc(A.saglayici === x.id ? modelAdi(A.model) : x.modeller[0].ad) : "yakında"}</small>${ikon("sag", 14)}
      <div class="alt-menu">${alt}</div></div>`;
  }).join("");
  return `<div class="menu model-menu" data-eylem="yut"><div class="menu-baslik">Yapay zekâ</div>${satir}</div>`;
}
function modelDugmeleriniYenile() {
  document.querySelectorAll(".model-dugme").forEach((d) => { d.outerHTML = modelDugmeHtml(); });
  const n = $("#izinNot"); if (n) n.innerHTML = izinNotu();
}

// açılır menüler
let acikMenu = null;
function menuAc(html, capa, yon = "ust") {
  menuKapat();
  const d = document.createElement("div");
  d.className = "menu-kap";
  d.innerHTML = html;
  document.body.appendChild(d);
  const m = d.firstElementChild, r = capa.getBoundingClientRect();
  m.style.left = Math.max(8, Math.min(r.left, innerWidth - m.offsetWidth - 8)) + "px";
  if (yon === "ust") m.style.bottom = (innerHeight - r.top + 6) + "px";
  else { m.style.top = (r.bottom + 6) + "px"; m.style.transformOrigin = "top left"; }
  if (yon === "alt-sag") { m.style.left = Math.max(8, r.right - m.offsetWidth) + "px"; }
  acikMenu = { el: d, capa };
}
function menuKapat() { if (acikMenu) { acikMenu.el.remove(); acikMenu = null; } }

// ------------------------------------------------------------------ çalışma ekranı
const YETKILER = [
  ["okuma", "Yalnız okuma", "Okur, araştırır, hafızaya not yazar. Dosya yazmaz, komut çalıştırmaz."],
  ["onayli", "Sorarak", "Dosya yazma, komut ve render her seferinde sohbette onay kartıyla sorulur. Önerilen."],
  ["genis", "Serbest", "Sormadan dosya yazar, komut çalıştırır, render alır. Uzun işlerde hızlı."],
];
function izinNotu() {
  const d = { okuma: "Yalnız okuma · dosya yazma ve render kapalı", onayli: "Sorarak · dosya yazma ve komutlar onayına gelir", genis: "Serbest · Claude sormadan yazar ve render alır" }[A.yetki] || "";
  const h = S.hesaplar && S.hesaplar.hesaplar && S.hesaplar.hesaplar.length > 1 ? S.hesaplar.hesaplar.find((x) => x.aktif) : null;
  return `${ikon("kalkan", 13)} ${d} · <a data-eylem="ayarlarAc" data-bolum="yz">değiştir</a>${h ? ` · <a data-eylem="ayarlarAc" data-bolum="profil" title="Claude hesabı">${esc(h.ad)}</a>` : ""}`;
}
function calismaHtml() {
  const m = markaBul(S.marka) || {};
  vurguAyarla(m.renk || SAAT_VURGU);
  const markaIkonlari = S.markalar.map((x) => `
    <button class="ikon marka-ikon ${x.kod === S.marka ? "aktif" : ""}" data-eylem="markaDegistir" data-kod="${x.kod}">
      <span class="avatar" style="background:${cssRenk(x.renk)};color:${yaziRengi(x.renk)}">${esc((x.kisa_ad || x.ad).slice(0, 1))}</span>
      <span class="ipucu-balon">${esc(x.ad)}</span></button>`).join("");
  const s = aktifSohbet(S.marka);
  return `
  <div class="calisma">
    <nav class="ikonlar">
      <button class="ikon" data-eylem="anaSayfa">${ikon("ev")}<span class="ipucu-balon">Ana sayfa</span></button>
      <div class="ayrac"></div><div class="marka-ikonlar">${markaIkonlari}</div>
      <div class="bosluk"></div>
      <button class="ikon" data-eylem="ayarlarAc">${ikon("ayar")}<span class="ipucu-balon">Ayarlar</span></button>
    </nav>
    <aside class="sohbet">
      <div class="sohbet-bas">
        <div class="baslik">${esc(s.baslik || "Yeni sohbet")}<small>${esc(m.kisa_ad || m.ad || "")} · ${esc(BOLUM_AD[S.bolum])}</small></div>
        <button class="kucuk-dugme ${S.gecmisAcik ? "aktif" : ""}" data-eylem="gecmisAc" title="Geçmiş sohbetler">${ikon("gecmis", 16)}</button>
        <button class="kucuk-dugme" data-eylem="yeniSohbet" title="Yeni sohbet">${ikon("arti", 16)} Yeni</button>
      </div>
      <div class="mesajlar" id="mesajlar"></div>
      <div class="giris">
        <div class="istek-kutu">
          <textarea id="mesaj" rows="2" placeholder="${esc(kisaAd(m))} için ne yapalım?"></textarea>
          <div class="kutu-alt">
            ${modelDugmeHtml()}
            <button class="mod-dugme ${A.uretimModu === "tam" ? "tam" : ""}" data-eylem="modDegis" title="${A.uretimModu === "tam" ? "Tam otomatik: yalnız müziği sorar, sonuna kadar gider" : "Yarı otomatik: her aşamada durur, onaylarsın ya da revize istersin"}">${ikon(A.uretimModu === "tam" ? "oynat" : "plan", 13)}<span>${A.uretimModu === "tam" ? "Tam otomatik" : "Yarı otomatik"}</span></button>
            <button class="gonder" id="gonderDugme" data-eylem="mesajGonder" title="Gönder">${ikon("gonder", 18)}</button>
          </div>
        </div>
        <div class="izin-not" id="izinNot">${izinNotu()}</div>
      </div>
    </aside>
    <section class="tuval">
      <div class="tuval-bas">
        <div class="ust">
          ${logoKutu(m, 44)}
          <div style="flex:1;min-width:0"><h2>${esc(m.ad || "")}</h2><div class="alt">${esc([m.sehir, m.sektor].filter(Boolean).join(" · "))}</div></div>
          <button class="kucuk-dugme" data-eylem="klasorAc" data-yol="${esc(m.klasor || "")}">${ikon("klasor", 16)} Klasör</button>
        </div>
        <div class="sekmeler">${BOLUMLER.map(([k, ad]) => `<button class="sekme ${S.bolum === k ? "aktif" : ""}" data-eylem="bolum" data-bolum="${k}">${ad}</button>`).join("")}<span class="sekme-cizgi" id="sekmeCizgi"></span></div>
      </div>
      <div class="tuval-ic" id="tuval"></div>
    </section>
  </div>`;
}
function calismaCanlandir() {
  sekmeCizgisi(false);
  // canlı süre sayacı + render ilerlemesi
  zamanla(() => {
    const el = $("#gecenSure"), p = S.marka && panoAl(S.marka);
    if (el && p && p.baslangic) el.textContent = sureYaz((Date.now() - p.baslangic) / 1000);
  }, 1000);
  zamanla(ilerlemeYokla, 900);
  ilerlemeYokla(true);
}
function sekmeCizgisi(kay = true) {
  const a = document.querySelector(".sekme.aktif"), c = $("#sekmeCizgi");
  if (!a || !c) return;
  if (!kay) c.style.transition = "none";
  c.style.width = a.offsetWidth + "px";
  c.style.transform = `translateX(${a.offsetLeft}px)`;
  if (!kay) { void c.offsetWidth; c.style.transition = ""; }
}

// ------------------------------------------------------------------ sohbet
function aracEtiket(ad, g) {
  g = g || {};
  if (ad.startsWith("mcp__video-fabrika__")) {
    const k = ad.slice(20);
    const M = {
      istek_coz: ["Marka hafızası açıldı", "marka, bölüm, özet ve bilgi ağacı"], marka_ozeti: ["Marka özeti okundu", g.marka],
      bilgi_agaci: ["Bilgi ağacı açıldı", g.marka], dugum_oku: ["Hafıza okundu", g.yol], hafiza_oku: ["Hafıza dosyası okundu", g.dosya],
      hafiza_ara: ["Hafızada arandı", g.sorgu], ogrenilen_ekle: ["Öğrendiğini kaydetti", g.metin], kural_ekle: ["Kural kaydetti", g.metin],
      marka_alani_guncelle: ["Marka bilgisini güncelledi", `${g.alan} = ${typeof g.deger === "string" ? g.deger : JSON.stringify(g.deger)}`], kaynak_isaretle: ["Kaynak işaretledi", g.alan],
      hafiza_bolum_yaz: ["Hafıza bölümü yazdı", `${g.dosya} › ${g.baslik}`], analiz_kaydet: ["Analiz kaydetti", g.baslik],
      ilham_listesi: ["İlham klasörüne baktı", g.tur], ilham_analizi_kaydet: ["İlham analizi yazdı", g.dosya],
      marka_listesi: ["Markaları listeledi", ""], marka_olustur: ["Marka oluşturdu", g.ad],
    };
    const [b, a] = M[k] || [k, ""];
    return { b, a: kisa(a, 90), tur: "Hafıza" };
  }
  const komut = g.command || "";
  const vf = /vf\.py\s+(\w[\w-]*)/.exec(komut);
  const VF = { yap: "Video üretiliyor", render: "Render alınıyor", taslak: "Kurgu taslağı", analiz: "Çekimler analiz ediliyor", onizle: "Önizleme kareleri", ritim: "Müzik ritmi çıkarılıyor", seri: "Seri üretim", katalog: "Çekim kataloğu" };
  if (vf) return { b: VF[vf[1]] || "Video motoru: " + vf[1], a: kisa(g.description || komut, 90), tur: "Motor" };
  const M2 = {
    WebSearch: ["Web araması", g.query, "Web"], WebFetch: ["Sayfa okundu", g.url, "Web"], Read: ["Dosya okundu", dosyaAdi(g.file_path), "Dosya"],
    Glob: ["Dosya arandı", g.pattern, "Dosya"], Grep: ["İçerikte arandı", g.pattern, "Dosya"], Write: ["Dosya yazdı", dosyaAdi(g.file_path), "Dosya"],
    Edit: ["Dosya düzenledi", dosyaAdi(g.file_path), "Dosya"], Bash: ["Komut", g.description || komut, "Komut"],
    PowerShell: ["Komut", g.description || komut, "Komut"], Skill: ["Skill", g.skill, "Skill"], Agent: ["Alt ajan", g.description, "Ajan"],
    TodoWrite: ["Planı güncelledi", (g.todos || []).length + " adım", "Plan"],
  };
  if (M2[ad]) return { b: M2[ad][0], a: kisa(M2[ad][1], 90), tur: M2[ad][2] };
  if (ad.startsWith("mcp__")) { const p = ad.split("__"); return { b: (p[2] || ad).replace(/_/g, " "), a: p[1] || "", tur: "Bağlayıcı" }; }
  return { b: ad, a: "", tur: "Araç" };
}
const GIZLI_ARAC = new Set(["ToolSearch"]);

/** Canlı görünüm aşamaları: aracın türüne göre ajanın işin neresinde olduğu. */
const ASAMALAR = [["hafiza", "Hafıza", "hafiza"], ["plan", "Plan", "plan"], ["malzeme", "Malzeme", "ilham"], ["uretim", "Üretim", "video"], ["kontrol", "Kontrol", "kontrol"], ["teslim", "Teslim", "teslim"]];
function asamaBul(ad, g) {
  g = g || {};
  const komut = g.command || "";
  if (ad === "TodoWrite") return "plan";
  if (/onizle|kalite|qa_/i.test(komut) || (ad === "Read" && /qa_|onizleme|kontak/i.test(g.file_path || ""))) return "kontrol";
  if (/^mcp__video-fabrika__(istek_coz|marka_ozeti|bilgi_agaci|dugum_oku|hafiza_oku|hafiza_ara|marka_listesi)$/.test(ad)) return "hafiza";
  if (/^mcp__video-fabrika__/.test(ad)) return ad.endsWith("ilham_listesi") ? "malzeme" : "uretim";
  if (["Read", "Glob", "Grep", "WebSearch", "WebFetch"].includes(ad)) return "malzeme";
  if (["Write", "Edit", "Bash", "PowerShell", "Skill", "Agent"].includes(ad)) return "uretim";
  return "malzeme";
}
function asamaIlerle(p, yeni) {
  if (!p.asamalar) p.asamalar = {};
  if (p.asama && p.asama !== yeni) p.asamalar[p.asama] = "tamam";
  p.asama = yeni; p.asamalar[yeni] = "surer";
}

function mesajHtml(msj) {
  const yeni = msj._yeni ? " yeni" : "";
  delete msj._yeni;
  if (msj.rol === "kullanici") return `<div class="msj kullanici${yeni}">${esc(msj.gorunen || msj.metin)}</div>`;
  if (msj.rol === "hata") return `<div class="msj hata${yeni}">${esc(msj.metin)}</div>`;
  const ic = msj.parcalar.map((p) => {
    if (p.tur === "metin") return `<div class="md">${md(p.metin)}</div>`;
    if (p.tur === "arac") {
      const e = aracEtiket(p.ad, p.girdi);
      const isaret = p.durum === "surer" ? '<span class="donen"></span>' : p.durum === "hata" ? "✕" : "✓";
      return `<div class="arac-cip ${p.durum}">${isaret}<span class="yazi"><b>${esc(e.b)}</b>${e.a ? " · " + esc(e.a) : ""}</span></div>`;
    }
    return "";
  }).join("");
  const yaziyor = !msj.bitti && S.mesgul && msj === S.aktifMsj ? `<div class="yaziyor"><b></b><b></b><b></b></div>` : "";
  const alt = msj.bitti && msj.sure ? `<div class="sure">${msj.sure} sn${msj.adim ? " · " + msj.adim + " adım" : ""}</div>` : msj.durdu ? `<div class="sure">durduruldu</div>` : "";
  const imza = msj.model && saglayiciBul(msj.model) !== "claude" ? esc(modelAdi(msj.model)) : msj.model ? `Claude <span>· ${esc(modelAdi(msj.model))}${msj.caba ? " · " + esc(cabaAdi(msj.caba)) : ""}</span>` : "Claude";
  return `<div class="msj ajan${yeni}"><div class="imza"><i></i>${imza}</div>${ic}${yaziyor}${alt}</div>`;
}

function gecmisHtml(kod) {
  const l = [...sohbetler(kod)].sort((a, b) => b.z - a.z);
  const aktif = aktifSohbet(kod).id;
  return `<div class="gecmis gir-kucuk">
    <div class="gecmis-bas"><b>Geçmiş sohbetler</b><span class="cok-soluk">${l.length}</span>
      <button class="kucuk-dugme" data-eylem="gecmisKapat" style="margin-left:auto">${ikon("kapat", 15)}</button></div>
    ${l.length ? l.map((s) => `<div class="gecmis-oge ${s.id === aktif ? "aktif" : ""}" data-eylem="sohbetAc" data-id="${s.id}">
        <div class="g-yazi"><b>${esc(s.baslik || "Yeni sohbet")}</b><small>${esc(tarihYaz(s.z))} · ${s.mesajlar.filter((m) => m.rol === "kullanici").length} mesaj</small></div>
        <button class="g-sil ${S.silOnay === s.id ? "onay" : ""}" data-eylem="sohbetSil" data-id="${s.id}" title="Sil">${S.silOnay === s.id ? "Silinsin mi?" : ikon("cop", 15)}</button>
      </div>`).join("") : '<div class="bos-sohbet">Henüz kayıtlı sohbet yok.</div>'}
  </div>`;
}

let cizimBekliyor = false;
function cizSohbet(hemen = false) {
  const yap = () => {
    cizimBekliyor = false;
    const k = $("#mesajlar");
    if (!k || S.ekran !== "calisma") return;
    if (S.gecmisAcik) { k.innerHTML = gecmisHtml(S.marka); return; }
    const altta = k.scrollHeight - k.scrollTop - k.clientHeight < 80;
    const l = aktifSohbet(S.marka).mesajlar;
    const m = markaBul(S.marka) || {};
    k.innerHTML = l.length ? l.map(mesajHtml).join("") : `<div class="bos-sohbet gir-kucuk"><div class="bos-logo">${logoKutu(m, 54)}</div><b>${esc(m.ad || "")}</b>Claude bu markanın hafızasını biliyor: fontu, renkleri, tarzı, kuralları.
      <div class="bos-oneriler">${(ONERILER[S.bolum] || ONERILER.pano).map(([t, a]) => `<button class="oneri" data-eylem="oneri" data-metin="${esc(t)}">${esc(t)}<small>${esc(a)}</small></button>`).join("")}</div></div>`;
    if (altta || hemen) k.scrollTop = k.scrollHeight;
    fazla(k);
    const d = $("#gonderDugme");
    if (d) { const calisiyor = S.mesgul && S.ajanMarka === S.marka && S.ajanSohbet === aktifSohbet(S.marka); d.classList.toggle("dur", calisiyor); d.innerHTML = ikon(calisiyor ? "dur" : "gonder", 18); d.title = calisiyor ? "Durdur" : "Gönder"; }
    const bas = document.querySelector(".sohbet-bas .baslik");
    if (bas) bas.firstChild.textContent = aktifSohbet(S.marka).baslik || "Yeni sohbet";
  };
  if (hemen) return yap();
  if (!cizimBekliyor) { cizimBekliyor = true; requestAnimationFrame(yap); }
}

async function sohbetGonder(metin, gorunen) {
  metin = (metin || "").trim();
  const kod = S.marka;
  if (!metin || !kod) return;
  const s = aktifSohbet(kod);
  if (S.mesgul) { if (S.ajanSohbet === s) return; await durdur(); }
  const m = markaBul(kod);
  const rv = S.revizeBekleyen;
  if (rv && /^Revize \(/.test(metin)) {  // panelden "Revize iste": kararı iş kaydına da yaz
    try {
      await invoke("fabrika", { args: ["uretim", "onay", rv.id, rv.asama, "revize", "--not", metin.replace(/^Revize \([^)]*\):\s*/, "")] });
      S.revizeBekleyen = null;
      uretimYukle(kod, true);
    } catch (e) {
      toast("Revize kaydedilemedi. " + kisa(String(e), 120), "hata");
      const alan = $("#mesaj");
      if (alan && S.marka === kod && !alan.value) alan.value = metin;
      return;
    }
    if (S.marka !== kod) return;
  }
  if (!sohbetler(kod).includes(s)) { sohbetler(kod).unshift(s); delete S.taslak[kod]; }
  s.mesajlar.push({ rol: "kullanici", metin, gorunen, _yeni: true });
  if (!s.baslik) s.baslik = baslikCikar(s.mesajlar);
  s.z = Date.now();
  const ajanMsj = { rol: "ajan", parcalar: [], bitti: false, model: A.model, caba: A.caba, _yeni: true };
  s.mesajlar.push(ajanMsj);
  const p = panoAl(kod);
  Object.assign(p, { durum: "calisiyor", plan: "", yapilacaklar: [], istek: gorunen || metin, baslangic: Date.now(), asamalar: {}, asama: null, model: A.model });
  p.adimlar.push({ istek: true, metin: gorunen || metin, z: saat() });
  S.mesgul = true; S.ajanMarka = kod; S.ajanSohbet = s; S.aktifMsj = ajanMsj; S.durduruldu = false; S.gecmisAcik = false;
  sohbetKaydet(kod);
  cizSohbet(true); cizTuval();
  const baglam = `[Panel bağlamı — marka: ${m ? m.ad : kod} (${kod}) · bölüm: ${BOLUM_AD[S.bolum] || S.bolum} · mod: ${A.uretimModu === "tam" ? "tam otomatik" : "yarı otomatik"}]\n`;
  S.gonderiliyor = true;
  S.ajanSaglayici = saglayiciBul(A.model);
  try {
    const n = await invoke("ajan_gonder", {
      mesaj: baglam + metin,
      kanal: [kod, s.id, A.model, A.caba, A.yetki].join("|"),
      oturum: oturumAl(s, saglayiciBul(A.model)),
      secim: { model: A.model, caba: A.caba, yetki: A.yetki, kullanici: A.isim || null, saglayici: saglayiciBul(A.model) },
    });
    S.ajanNesil = Math.max(S.ajanNesil, n);
  } catch (e) {
    hataYaz(kod, "Ajan başlatılamadı: " + e);
  } finally { S.gonderiliyor = false; }
}

function hataYaz(kod, metin) {
  const s = S.ajanSohbet || aktifSohbet(kod);
  s.mesajlar.push({ rol: "hata", metin, _yeni: true });
  if (S.aktifMsj) S.aktifMsj.bitti = true;
  S.mesgul = false;
  const p = panoAl(kod); p.durum = "hata"; p.hata = metin;
  sohbetKaydet(kod); cizSohbet(); cizTuval();
}

async function durdur() {
  S.durduruldu = true;
  try { await invoke("ajan_durdur"); } catch { }
  if (S.aktifMsj && !S.aktifMsj.bitti) { S.aktifMsj.durdu = true; S.aktifMsj.bitti = true; }
  if (S.ajanMarka) {
    const p = panoAl(S.ajanMarka); p.durum = "durdu";
    p.adimlar.forEach((a) => { if (a.durum === "surer") a.durum = "hata"; });
    sohbetKaydet(S.ajanMarka);
  }
  S.mesgul = false;
  cizSohbet(); cizTuval();
}

function olayIsle(y) {
  if (!y || y.nesil < S.ajanNesil) return;
  S.ajanNesil = y.nesil;
  const o = y.olay || {};
  if (typeof onayOlayIsle === "function" && onayOlayIsle(o)) return;
  const kod = S.ajanMarka;
  if (!kod) return;
  const msj = S.aktifMsj, sohbet = S.ajanSohbet;
  const p = panoAl(kod);
  switch (o.tur) {
    case "hazir": S.claudeYolu = o.claude || S.claudeYolu; break;
    case "hesap_degisti":
      toast(`${o.onceki} kullanım sınırında — ${o.yeni} ile devam ediliyor`);
      if (msj) msj.parcalar.push({ tur: "metin", metin: `_Claude hesabı sınıra takıldı (${o.onceki}); aynı mesaj ${o.yeni} ile yeniden gönderildi._` });
      hesaplariYukle(true);
      break;
    case "basladi":
      if (o.oturum && sohbet) oturumYaz(sohbet, o.oturum);
      S.modelGercek = o.model || "";
      if (msj && o.model) msj.model = o.model;
      if (o.mcp && o.mcp["video-fabrika"] !== "connected") p.adimlar.push({ b: "Marka hafızası bağlanamadı", a: "video-fabrika MCP: " + (o.mcp["video-fabrika"] || "yok"), tur: "Uyarı", durum: "hata", z: saat() });
      break;
    case "metin_parca":
      if (!msj) break;
      msj.delta = true;
      { const son = msj.parcalar[msj.parcalar.length - 1]; if (son && son.tur === "metin") son.metin += o.metin; else msj.parcalar.push({ tur: "metin", metin: o.metin }); }
      if (!msj.parcalar.some((x) => x.tur === "arac")) { p.plan = msj.parcalar[0].metin; if (!p.asama) asamaIlerle(p, "plan"); }
      break;
    case "metin":
      if (msj && !msj.delta) msj.parcalar.push({ tur: "metin", metin: o.metin });
      break;
    case "arac": {
      if (msj) msj.delta = false;
      if (GIZLI_ARAC.has(o.ad)) break;
      if (msj) msj.parcalar.push({ tur: "arac", id: o.id, ad: o.ad, girdi: o.girdi, durum: "surer" });
      const e = aracEtiket(o.ad, o.girdi);
      p.adimlar.push({ id: o.id, b: e.b, a: e.a, tur: e.tur, durum: "surer", z: saat() });
      asamaIlerle(p, asamaBul(o.ad, o.girdi));
      if (o.ad === "TodoWrite" && o.girdi && Array.isArray(o.girdi.todos)) p.yapilacaklar = o.girdi.todos;
      const yol = o.girdi && (o.girdi.file_path || o.girdi.notebook_path);
      if (yol && !p.dosyalar.includes(yol)) p.dosyalar.push(yol);
      if (/^mcp__video-fabrika__(ogrenilen_ekle|kural_ekle|marka_alani_guncelle|kaynak_isaretle|hafiza_bolum_yaz|analiz_kaydet|ilham_analizi_kaydet)$/.test(o.ad)) {
        delete S.agac[kod]; delete S.kit[kod]; Object.keys(S.metin).forEach((k) => k.startsWith(kod + "::") && delete S.metin[k]);
      }
      break;
    }
    case "arac_sonuc": {
      const durum = o.hata ? "hata" : "tamam";
      if (msj) msj.parcalar.forEach((x) => { if (x.tur === "arac" && x.id === o.id) x.durum = durum; });
      p.adimlar.forEach((a) => { if (a.id === o.id) { a.durum = durum; if (o.hata) a.a = kisa(o.ozet, 120); } });
      break;
    }
    case "bitti":
      if (o.oturum && sohbet) oturumYaz(sohbet, o.oturum);
      if (msj) { msj.bitti = true; msj.sure = o.sure_sn; msj.adim = msj.parcalar.filter((x) => x.tur === "arac").length; msj.parcalar.forEach((x) => { if (x.durum === "surer") x.durum = "tamam"; }); }
      p.adimlar.forEach((a) => { if (a.durum === "surer") a.durum = "tamam"; });
      p.durum = o.basarili === false ? "hata" : "bitti"; p.sure = o.sure_sn;
      if (S.video[kod]) videoYukle(kod, true);  // ajan yeni kurgu/çıktı üretmiş olabilir
      uretimYukle(kod, true);  // üretim hattı: kontrol noktası / müzik sorusu gelmiş olabilir
      if (p.asama) { Object.keys(p.asamalar).forEach((k) => (p.asamalar[k] = "tamam")); p.asamalar.teslim = "tamam"; p.asama = "teslim"; }
      if (msj && !msj.parcalar.some((x) => x.tur === "arac")) p.plan = "";
      if (sohbet) sohbet.z = Date.now();
      S.mesgul = false; sohbetKaydet(kod);
      if (typeof ajanSonucYenile === "function") ajanSonucYenile(kod);
      break;
    case "hata":
      hataYaz(kod, o.metin || "Bilinmeyen hata"); return;
    case "kapandi":
      if (S.mesgul && !S.durduruldu && !S.gonderiliyor) { hataYaz(kod, "Ajan süreci beklenmedik şekilde kapandı. Ayrıntı: fabrika/.panel_ajan.log"); return; }
      break;
  }
  if (S.marka === kod) { cizSohbet(); if (["pano", "tasarim", "video", "animasyon"].includes(S.bolum)) tuvalYenile(); }
}
let tuvalBekliyor = false;
function tuvalYenile() { if (!tuvalBekliyor) { tuvalBekliyor = true; setTimeout(() => { tuvalBekliyor = false; cizTuval(); }, 120); } }

// ------------------------------------------------------------------ render ilerlemesi (vf.py → .ilerleme.json)
let ilerlemeYoklaniyor = false;
async function ilerlemeYokla(zorla = false) {
  const kod = S.marka;
  if (!kod || S.ekran !== "calisma" || ilerlemeYoklaniyor) return;
  const canli = S.mesgul && S.ajanMarka === kod;
  if (!zorla && !canli) return;
  ilerlemeYoklaniyor = true;
  try {
    const ham = await invoke("ilerleme", { kod });
    const eski = S.ilerleme[kod];
    if ((ham || null) !== (eski ? eski.ham : null)) {
      S.ilerleme[kod] = ham ? Object.assign(JSON.parse(ham), { ham }) : null;
      if (S.marka === kod && ["pano", "video"].includes(S.bolum)) tuvalYenile();
    }
  } catch { } finally { ilerlemeYoklaniyor = false; }
}
// Yeniden çizimde titreşmesin diye önizleme resmi ve video oynatıcı kalıcı öğeler.
const kalici = { img: null, imgSrc: "", video: null, videoSrc: "" };
function onizlemeYerlestir() {
  const yer = $("#canliOnizleme"), il = S.ilerleme[S.marka];
  if (yer && il && il.onizleme) {
    if (!kalici.img) { kalici.img = new Image(); kalici.img.className = "onizleme-img"; }
    const src = dosyaSrc(il.onizleme) + "?t=" + Math.round((il.zaman || 0) * 10);
    if (kalici.imgSrc !== src) {
      const on = new Image();
      on.onload = () => { kalici.img.src = src; };
      on.src = src; kalici.imgSrc = src;
    }
    yer.appendChild(kalici.img);
  }
  const vyer = $("#sonVideo");
  if (vyer && il && il.cikti) {
    const src = dosyaSrc(il.cikti);
    if (!kalici.video || kalici.videoSrc !== src) {
      kalici.video = document.createElement("video");
      Object.assign(kalici.video, { src, controls: true, loop: true, muted: false, preload: "metadata", className: "son-video" });
      kalici.videoSrc = src;
    }
    vyer.appendChild(kalici.video);
  }
}

// Yeniden çizimde sürekli animasyonlar baştan başlamasın: saate göre aynı fazdan devam etsinler.
const FAZ = [[".donen, .isaret.surer, .halka.calisiyor", 800], [".asama.surer .a-nokta", 1600], [".parilti", 2200], [".cubuk i", 800], [".canli-rozet i", 1200], [".imlec", 1000]];
function fazla(kok) {
  if (!kok) return;
  const t = performance.now();
  for (const [secici, ms] of FAZ) kok.querySelectorAll(secici).forEach((el) => { el.style.animationDelay = `-${Math.round(t % ms)}ms`; });
}

// ------------------------------------------------------------------ tuval
function cizTuval(gir = false) {
  const k = $("#tuval");
  if (!k) return;
  cizTuvalIc(k, gir);
}
// Yeniden çizimde odaktaki alanın metni ve imleci korunur (ajan çalışırken içerik sık yenilenir).
function odakKoru(kap, ciz) {
  const od = document.activeElement;
  if (!kap || !od || !kap.contains(od) || !/^(INPUT|TEXTAREA)$/.test(od.tagName) || od.type === "checkbox") return ciz();
  const sec = od.id ? "#" + CSS.escape(od.id) : od.dataset.alan ? `[data-alan="${CSS.escape(od.dataset.alan)}"]` : od.name ? `[name="${CSS.escape(od.name)}"]` : "";
  if (!sec) return ciz();
  const deger = od.value, bas = od.selectionStart, son = od.selectionEnd;
  const r = ciz();
  const y = kap.querySelector(sec);
  if (y && document.activeElement !== y) { if (y.value !== deger) y.value = deger; y.focus({ preventScroll: true }); try { y.setSelectionRange(bas, son); } catch { } }
  return r;
}
function cizTuvalIc(k, gir) {
  const kod = S.marka;
  if (gir) { k.classList.remove("gir"); void k.offsetWidth; k.classList.add("gir"); setTimeout(() => k.classList.remove("gir"), 700); }
  if (S.bolum === "hafiza") return cizHafiza(k, kod);
  if (S.bolum === "ilham") return cizIlham(k, kod);
  if (S.bolum === "video") return cizVideo(k, kod);
  cizIsPanosu(k, kod);
}

function canliHtml(kod) {
  const p = panoAl(kod);
  const sonAdim = [...p.adimlar].reverse().find((a) => !a.istek);
  const msj = S.aktifMsj;
  const sonMetin = msj ? [...msj.parcalar].reverse().find((x) => x.tur === "metin") : null;
  const dusunce = sonMetin ? sonMetin.metin.slice(-320).trim() : "";
  const hat = ASAMALAR.map(([k, ad, ik]) => `<div class="asama ${p.asamalar?.[k] || ""}"><span class="a-nokta">${ikon(ik, 16)}</span><span>${ad}</span></div>`).join("");
  const suAn = sonAdim ? `<span class="etiket">${esc(sonAdim.tur)}</span><span class="parilti">${esc(sonAdim.b)}</span>${sonAdim.a ? `<small>${esc(sonAdim.a)}</small>` : ""}`
    : `<span class="parilti">${p.plan ? "Planlıyor" : "Marka hafızası yükleniyor"}</span>`;
  return `<div class="kart canli-kart">
    <div class="canli-bas"><span class="canli-rozet"><i></i>Canlı</span><b>Claude çalışıyor</b>
      <span class="cok-soluk">${esc(modelAdi(S.modelGercek || p.model))} · ${esc(cabaAdi(A.caba))}</span><span class="sag mono" id="gecenSure">${sureYaz((Date.now() - (p.baslangic || Date.now())) / 1000)}</span></div>
    <div class="hat">${hat}</div>
    <div class="su-an">${suAn}</div>
    ${dusunce ? `<div class="dusunce"><span>${esc(dusunce)}<i class="imlec"></i></span></div>` : ""}
  </div>`;
}

function renderHtml(kod) {
  const il = S.ilerleme[kod];
  if (!il) return "";
  if (il.asama === "bitti" && il.cikti) {
    return `<div class="kart render-kart"><h3>Son video <span class="sag"><button class="kucuk-dugme" data-eylem="dosyaGoster" data-yol="${esc(il.cikti)}">${ikon("klasor", 15)} Klasörde göster</button></span></h3>
      <div class="video-yer" id="sonVideo"></div><div class="cok-soluk" style="margin-top:8px;font-size:12.5px">${esc(dosyaAdi(il.cikti))}</div></div>`;
  }
  const yuzde = Math.min(100, il.yuzde || 0);
  const birles = il.asama === "birlestirme";
  return `<div class="kart render-kart">
    <h3>Render <span class="sag cok-soluk">${birles ? "ses ve son kontroller" : il.motor ? esc(il.motor) : `${il.isci || 1} işçi`}</span></h3>
    <div class="render-ic">
      <div class="canli-onizleme" id="canliOnizleme"><span class="cok-soluk">önizleme</span></div>
      <div class="render-bilgi">
        <div class="buyuk-yuzde">%${Math.floor(yuzde)}</div>
        <div class="cubuk ${birles ? "akiyor" : ""}"><i style="width:${yuzde}%"></i></div>
        <div class="render-satir"><span>${il.kare || 0} / ${il.toplam || "?"} kare</span><span>${il.kalan_sn != null && !birles ? "kalan ~" + sureYaz(il.kalan_sn) : sureYaz(il.sn)}</span></div>
      </div>
    </div></div>`;
}

function medyaHtml(kod) {
  const p = panoAl(kod), m = markaBul(kod) || {};
  const l = p.dosyalar.filter((d) => resimMi(d) || videoMu(d)).slice(-8).reverse();
  if (!l.length) return "";
  return `<div class="kart"><h3>Baktığı ve ürettiği görseller <span class="sag cok-soluk">${l.length}</span></h3><div class="medya-serit">${l.map((d) => {
    const tam = /^[a-z]:[\\/]/i.test(d) ? d : (m.klasor || "") + "\\" + d.replace(/\//g, "\\");
    return resimMi(d)
      ? `<button class="medya" data-eylem="dosyaAc" data-yol="${esc(tam)}"><img loading="lazy" src="${dosyaSrc(tam)}"><span>${esc(dosyaAdi(d))}</span></button>`
      : `<button class="medya video" data-eylem="dosyaAc" data-yol="${esc(tam)}">${ikon("oynat", 22)}<span>${esc(dosyaAdi(d))}</span></button>`;
  }).join("")}</div></div>`;
}

function isPanosuSol(kod) {
  const p = panoAl(kod);
  const calisiyor = S.mesgul && S.ajanMarka === kod;
  let h = "";
  if (calisiyor) h += canliHtml(kod);
  else {
    const DUR = {
      bos: ["Hazır", "Soldan yaz ya da aşağıdaki önerilerden biriyle başla."],
      bitti: ["Tamamlandı", `${p.sure ? p.sure + " sn · " : ""}${p.istek ? kisa(p.istek, 90) : ""}`],
      durdu: ["Durduruldu", "Kaldığı yerden devam etmek için soldan yaz."],
      hata: ["Bir sorun oldu", p.hata || ""],
    }[p.durum] || ["Hazır", ""];
    if (p.durum !== "bos") h += `<div class="kart durum-kart"><div class="halka ${p.durum}">${p.durum === "bitti" ? ikon("tik", 18) : p.durum === "hata" ? "!" : ikon("kivilcim", 18)}</div>
      <div style="min-width:0"><div class="baslik">${esc(DUR[0])}</div><div class="alt">${esc(DUR[1])}</div></div></div>`;
  }
  h += renderHtml(kod);
  if (p.yapilacaklar && p.yapilacaklar.length) {
    const bitti = p.yapilacaklar.filter((t) => t.status === "completed").length;
    h += `<div class="kart"><h3>Plan <span class="sag cok-soluk">${bitti}/${p.yapilacaklar.length}</span></h3><div class="ince-cubuk"><i style="width:${100 * bitti / p.yapilacaklar.length}%"></i></div><div class="adimlar">${p.yapilacaklar.map((t) => {
      const d = t.status === "completed" ? "tamam" : t.status === "in_progress" ? "surer" : "";
      return `<div class="adim"><span class="isaret ${d}">${d === "tamam" ? "✓" : ""}</span><div><div class="b">${esc(t.status === "in_progress" ? (t.activeForm || t.content) : t.content || "")}</div></div><span></span></div>`;
    }).join("")}</div></div>`;
  } else if (p.plan) {
    h += `<div class="kart"><h3>Claude'un planı</h3><div class="md metin-blok">${md(kisa(p.plan, 900))}</div></div>`;
  }
  h += medyaHtml(kod);
  const adimlar = p.adimlar.slice(-40);
  if (adimlar.length) {
    h += `<div class="kart"><h3>Adımlar <span class="sag cok-soluk">${p.adimlar.filter((a) => !a.istek).length}</span></h3><div class="adimlar">${adimlar.map((a) => a.istek
      ? `<div class="adim"><span class="isaret">›</span><div><div class="b">${esc(kisa(a.metin, 140))}</div><div class="a">istek</div></div><span class="z">${a.z || ""}</span></div>`
      : `<div class="adim"><span class="isaret ${a.durum}">${a.durum === "tamam" ? "✓" : a.durum === "hata" ? "✕" : ""}</span><div style="min-width:0"><div class="b"><span class="etiket">${esc(a.tur)}</span>${esc(a.b)}</div>${a.a ? `<div class="a" title="${esc(a.a)}">${esc(a.a)}</div>` : ""}</div><span class="z">${a.z || ""}</span></div>`).join("")}</div></div>`;
  }
  return h;
}

function kitHtml(kit, m) {
  if (!kit || !Object.keys(kit).length) return '<div class="kart"><h3>Marka kiti</h3><span class="donen"></span></div>';
  const lg = kit.logolar || {};
  const logo = lg.koyu_zemin || lg.acik_zemin || kit.logo;
  const koyu = !!lg.koyu_zemin || (!lg.acik_zemin && m.logo_koyu);
  const renkler = Object.entries(kit.renkler || {}).map(([a, v]) => `<div class="renk" title="${esc(v)}"><i style="background:${cssRenk(v)}"></i>${esc(a)}<span class="mono" style="font-size:10.5px">${esc(v)}</span></div>`).join("");
  const yazi = kit.yazi || {}, aileler = {};
  for (const [rol, v] of Object.entries(yazi)) if (v && Array.isArray(v.aile) && v.aile[0]) (aileler[v.aile[0]] = aileler[v.aile[0]] || []).push(rol === "*" ? "tümü" : rol);
  const fontlar = Object.entries(aileler).map(([f, r]) => `<div class="font-satir"><b>${esc(f)}</b><span>${esc(r.join(", "))}</span></div>`).join("") || '<div class="cok-soluk">Font kaydı yok — Claude sana soracak</div>';
  return `<div class="kart"><h3>Marka kiti</h3>
    ${logo ? `<div class="logo-buyuk ${koyu ? "koyu" : ""}"><img src="${dosyaSrc(m.klasor + "\\" + logo)}" alt=""></div>` : ""}
    <div class="renkler">${renkler || '<span class="cok-soluk">Renk kaydı yok</span>'}</div>
    <div style="margin-top:14px">${fontlar}</div></div>`;
}
function onayBekleyenHtml(kit) {
  const k = (kit && kit._kaynaklar) || {};
  const b = Object.entries(k).filter(([, d]) => /onay[ıi]? bekl|doğrulanmadı|doğrulanacak|doğrulat|tahmin/i.test(d));
  if (!b.length) return "";
  return `<div class="kart"><h3>⚠ Onay bekleyenler</h3><div style="display:flex;flex-direction:column;gap:8px">${b.map(([a, d]) => `<div class="uyari-kutu"><b>${esc(a)}</b><br>${esc(d)}</div>`).join("")}</div></div>`;
}

function cizIsPanosu(k, kod) {
  const m = markaBul(kod) || {};
  const kit = S.kit[kod];
  const stilYol = STIL_BOLUM[S.bolum] ? `hafiza/stil.md#${STIL_BOLUM[S.bolum]}` : "hafiza/kimlik.md#Kim";
  const stilMetni = S.metin[kod + "::" + stilYol];
  const p = panoAl(kod);
  let sag = kitHtml(kit, m) + onayBekleyenHtml(kit);
  sag += `<div class="kart"><h3>${STIL_BOLUM[S.bolum] ? esc(STIL_BOLUM[S.bolum]) + " tarzı" : "Kimlik"}<span class="sag cok-soluk mono" style="font-size:11px">${esc(stilYol.replace("hafiza/", ""))}</span></h3>
    ${stilMetni === undefined ? '<span class="donen"></span>' : `<div class="md metin-blok">${md(stilMetni.replace(/^##[^\n]*\n/, "")) || '<span class="cok-soluk">Henüz yazılmadı — Claude öğrendikçe dolacak.</span>'}</div>`}</div>`;
  const digerDosya = p.dosyalar.filter((d) => !resimMi(d) && !videoMu(d));
  if (digerDosya.length) sag += `<div class="kart"><h3>Kullanılan dosyalar</h3>${digerDosya.slice(-12).reverse().map((d) => `<button class="dosya" data-eylem="dosyaAc" data-yol="${esc(d)}">${ikon("dosya", 15)}<span>${esc(dosyaAdi(d))}</span></button>`).join("")}</div>`;
  if (S.bolum === "pano" || S.bolum === "video") {
    const a = S.agac[kod];
    const isler = a && (a.dallar || []).find((x) => x.ad === "Geçmiş işler");
    if (isler && isler.dallar && isler.dallar.length) sag += `<div class="kart"><h3>Geçmiş işler <span class="sag cok-soluk">${isler.dallar.length}</span></h3>${isler.dallar.slice(-8).reverse().map((d) => `<button class="dosya" data-eylem="klasorAc" data-yol="${esc(m.klasor + "\\" + d.yol.replace(/\//g, "\\"))}">${ikon("klasor", 15)}<span>${esc(d.ad)}</span><span class="cok-soluk" style="margin-left:auto">${esc(d.ozet || "")}</span></button>`).join("")}</div>`;
  }
  k.innerHTML = `<div class="iki-kolon"><div class="kolon">${isPanosuSol(kod)}</div><div class="kolon">${sag}</div></div>`;
  onizlemeYerlestir();
  fazla(k);
  const bolum = S.bolum;
  if (!kit) kitAl(kod).then(() => S.marka === kod && S.bolum === bolum && cizTuval());
  if (stilMetni === undefined) dugumAl(kod, stilYol).then(() => S.marka === kod && S.bolum === bolum && cizTuval());
  if ((bolum === "pano" || bolum === "video") && !S.agac[kod]) agacAl(kod).then(() => S.marka === kod && S.bolum === bolum && cizTuval());
}

// ------------------------------------------------------------------ Video bölümü: konu → malzeme → kurgu → render → kalite → teslim
const VIDEO_ADIM = [["konu", "Konu", "ilham"], ["malzeme", "Malzeme", "klasor"], ["kurgu", "Kurgu", "plan"], ["render", "Render", "video"], ["kalite", "Kalite", "kontrol"], ["teslim", "Teslim", "teslim"]];
const KALITE_RENK = { "GEÇTİ": "iyi", "BAK": "uyari", "GEÇMEDİ": "kotu" };
async function videoYukle(kod, zorla = false) {
  const v = S.video[kod];
  if (v && v.yukleniyor) return;
  if (v && !zorla && Date.now() - v.zaman < 15000) return;
  S.video[kod] = Object.assign(v || {}, { yukleniyor: true });
  try { S.video[kod] = { veri: JSON.parse(await invoke("fabrika", { args: ["videolar", kod] })), zaman: Date.now() }; }
  catch (e) { S.video[kod] = { veri: null, hata: String(e), zaman: Date.now() }; }
  if (S.marka === kod && S.bolum === "video") cizTuval();
}
async function sahneYukle(kurgu, imza) {
  const s = S.sahne[kurgu];
  if (s && (s.yukleniyor || s.imza === imza)) return;
  S.sahne[kurgu] = { yukleniyor: true, imza, kareler: s ? s.kareler : [] };
  try { S.sahne[kurgu] = Object.assign(JSON.parse(await invoke("fabrika", { args: ["sahneler", kurgu] })), { imza }); }
  catch { S.sahne[kurgu] = { imza, kareler: [] }; }
  if (S.bolum === "video") cizTuval();
}
function zamanYaz(t) { return (Math.round(t * 100) / 100).toFixed(2).replace(".", ","); }
function secProje(kod) {
  const v = S.video[kod] && S.video[kod].veri;
  if (!v || !v.projeler.length) return null;
  return v.projeler.find((p) => p.ad === S.videoSec[kod]) || v.projeler[0];
}
function sonCikti(p) { return p && (p.ciktilar.find((c) => !c.onizleme) || p.ciktilar[0]) || null; }

function videoAkisHtml(p, kod) {
  const c = sonCikti(p), kal = c && c.kalite, il = S.ilerleme[kod];
  const renderSurer = il && il.asama !== "bitti" && S.mesgul && S.ajanMarka === kod;
  const d = {
    konu: p.konu ? "tamam" : "",
    malzeme: p.kaynaklar && p.kaynaklar.length ? "tamam" : "",
    kurgu: p.sahneler.length ? "tamam" : "",
    render: renderSurer ? "surer" : c && !c.onizleme ? "tamam" : c ? "surer" : "",
    kalite: kal ? (kal.durum === "GEÇTİ" ? "tamam" : "surer") : "",
    teslim: kal && kal.durum === "GEÇTİ" ? "surer" : "",
  };
  return `<div class="hat video-hat">${VIDEO_ADIM.map(([k, ad, ik]) => `<div class="asama ${d[k]}"><span class="a-nokta">${ikon(ik, 16)}</span><span>${ad}</span></div>`).join("")}</div>`;
}

function seritHtml(p) {
  const s = S.sahne[p.kurgu] || {}, kareler = s.kareler || [];
  const sure = p.sure || (p.sahneler.length ? p.sahneler[p.sahneler.length - 1].son : 1);
  const kartlar = p.sahneler.map((x, i) => {
    const img = kareler[i];
    return `<div class="sahne" title="${esc(x.kaynak)} · ${zamanYaz(x.bas)}–${zamanYaz(x.son)} sn${x.hiz && x.hiz !== 1 ? ` · ${Math.round(x.hiz * 100) / 100}×` : ""}">
      ${x.gecis && x.gecis !== "kesme" && i > 0 ? `<span class="sahne-gecis" title="geçiş: ${esc(x.gecis)}">${esc(x.gecis)}</span>` : ""}
      <div class="sahne-kare">${img ? `<img loading="lazy" src="${dosyaSrc(img)}">` : `<span class="donen"></span>`}</div>
      <div class="sahne-alt"><b>${i + 1}</b><span>${zamanYaz(x.son - x.bas)} sn</span></div></div>`;
  }).join("");
  const bloklar = p.sahneler.map((x, i) => `<i style="left:${100 * x.bas / sure}%;width:${100 * (x.son - x.bas) / sure}%" class="${i % 2 ? "cift" : ""}"></i>`).join("");
  const yazilar = p.yazilar.map((y) => `<i style="left:${100 * y.bas / sure}%;width:${Math.max(0.6, 100 * (y.son - y.bas) / sure)}%" title="${esc(y.metin)}"></i>`).join("");
  return `<div class="sahne-serit">${kartlar}</div>
    <div class="zaman-cizgi"><div class="iz klipler">${bloklar}</div><div class="iz yazilar">${yazilar}</div>
      <div class="zaman-olcek"><span>0</span><span>${zamanYaz(sure / 2)}</span><span>${zamanYaz(sure)} sn</span></div></div>`;
}

function kaliteHtml(c) {
  if (!c) return "";
  const k = c.kalite;
  const dugme = `<button class="kucuk-dugme" data-eylem="kaliteDenetle" data-yol="${esc(c.yol)}" ${S.kaliteSurer ? "disabled" : ""}>${S.kaliteSurer === c.yol ? '<span class="donen"></span>' : ikon("kontrol", 15)} ${k ? "Yeniden denetle" : "Denetle"}</button>`;
  if (!k) return `<div class="kalite-bas"><span class="rozet">Denetlenmedi</span><span class="cok-soluk">Teslimden önce kalite kapısından geçmeli.</span>${dugme}</div>`;
  const onemli = k.bulgular.filter((b) => b.seviye !== "BİLGİ");
  const bilgi = k.bulgular.filter((b) => b.seviye === "BİLGİ");
  return `<div class="kalite-bas"><span class="rozet ${KALITE_RENK[k.durum] || ""}">${esc(k.durum)}</span>
      <span class="cok-soluk">${onemli.filter((b) => b.seviye === "HATA").length} hata · ${onemli.filter((b) => b.seviye === "UYARI").length} uyarı</span>${dugme}</div>
    ${onemli.length ? `<div class="bulgular">${onemli.slice(0, 10).map((b) => `<div class="bulgu ${b.seviye === "HATA" ? "hata" : "uyari"}"><b>${esc(b.kontrol)}</b> ${esc(b.mesaj)}</div>`).join("")}</div>` : ""}
    ${bilgi.length ? `<div class="cok-soluk bilgi-satir">${bilgi.map((b) => esc(b.mesaj)).join(" · ")}</div>` : ""}`;
}

function videoSolHtml(kod, v) {
  const calisiyor = S.mesgul && S.ajanMarka === kod;
  let h = (calisiyor ? canliHtml(kod) : "") + aktifHatHtml(kod);
  const il = S.ilerleme[kod];
  if (il && il.asama !== "bitti") h += renderHtml(kod);
  const p = secProje(kod);
  if (!p) {
    return h + `<div class="kart bos-video"><div class="halka bos">${ikon("video", 18)}</div><div><div class="baslik">Henüz video yok</div>
      <div class="alt">Sağdaki konulardan birini seç ya da soldan yaz: “Çekimlerden 20 saniyelik reels kurgula”.</div></div></div>` + (A.duzen && A.duzen.sohbetGizli ? videoOnerilerHtml() : "");
  }
  const c = sonCikti(p);
  h += `<div class="kart proje-kart">
    <div class="proje-bas"><div style="min-width:0"><div class="proje-ad">${esc(p.konu || p.baslik || p.ad)}</div>
      <div class="proje-meta">${[p.konsept, p.stil, p.sure ? zamanYaz(p.sure) + " sn" : "", p.sahneler.length + " sahne", p.muzik ? "♪ " + kisa(p.muzik, 28) : "", p.seslendirme ? "seslendirme" : ""].filter(Boolean).map((x) => `<span class="etiket">${esc(x)}</span>`).join("")}</div></div>
      <button class="kucuk-dugme" data-eylem="klasorAc" data-yol="${esc(p.klasor)}">${ikon("klasor", 15)}</button></div>
    ${videoAkisHtml(p, kod)}
    ${p.hata ? `<div class="uyari-kutu">${esc(p.hata)}</div>` : seritHtml(p)}
    ${p.yazilar.length ? `<div class="ekran-yazilar">${p.yazilar.map((y) => `<div><span class="mono cok-soluk">${zamanYaz(y.bas)}–${zamanYaz(y.son)}</span><span class="etiket">${esc(y.tip)}</span>${esc(y.metin)}</div>`).join("")}</div>` : ""}
  </div>`;
  h += `<div class="kart"><h3>Çıktı ${c ? `<span class="sag cok-soluk" style="font-size:12px">${esc(c.ad)} · ${c.mb} MB · ${tarihYaz(c.zaman * 1000)}</span>` : ""}</h3>
    ${c ? `<div class="cikti-ic"><div class="video-yer dikey" id="projeVideo"></div>
      <div class="cikti-yan">
        ${kaliteHtml(c)}
        ${p.qa.length ? `<div class="qa-sayfalar">${p.qa.map((q) => `<button class="medya" data-eylem="dosyaAc" data-yol="${esc(q)}"><img loading="lazy" src="${dosyaSrc(q)}"><span>${esc(dosyaAdi(q).replace(".jpg", "").replace("qa_", ""))}</span></button>`).join("")}</div>` : ""}
        <div class="dugme-sira">
          <button class="ikincil-dugme" data-eylem="dosyaGoster" data-yol="${esc(c.yol)}">${ikon("klasor", 15)} Klasörde göster</button>
          ${c.ecproj ? `<button class="ikincil-dugme" data-eylem="dosyaGoster" data-yol="${esc(c.ecproj)}" title="EffectCraft projesi: ajan açıp düzenleyebilir">${ikon("dosya", 15)} EffectCraft projesi</button>` : ""}
          <button class="ikincil-dugme" data-eylem="karsilastir" data-yol="${esc(c.yol)}" ${S.karsi[c.yol] && S.karsi[c.yol].surer ? "disabled" : ""} title="Önceki sürümle aynı anlardaki kareler yan yana + ekran yazısı farkı">${S.karsi[c.yol] && S.karsi[c.yol].surer ? '<span class="donen"></span>' : ikon("katman", 15)} Önceki sürümle karşılaştır</button>
        </div>
      </div></div>${karsilastirmaHtml(c)}` : `<p class="aciklama">Bu kurgunun henüz renderı yok.</p>`}
    <div class="dugme-sira eylemler">
      <button class="ana-dugme kucuk" data-eylem="oneri" data-metin="${esc(`«${p.ad}» kurgusunun son renderını EffectCraft motoruyla al (vf.py render ${p.kurgu} --motor ec), sonra kalite kapısından geçir.`)}">${ikon("oynat", 14)} Son render (EffectCraft)</button>
      <button class="ikincil-dugme" data-eylem="oneri" data-metin="${esc(`«${p.ad}» kurgusunun yarım çözünürlükte önizlemesini al (vf.py render ${p.kurgu} --olcek 0.5) ve kontrol sayfalarına bak.`)}">${ikon("video", 15)} Önizleme (vf)</button>
      <button class="ikincil-dugme" data-eylem="revizyon" data-ad="${esc(p.ad)}">${ikon("tasarim", 15)} Revizyon iste</button>
    </div></div>`;
  return h;
}
// ------------------------------------------------------------------ üretim hattı (fabrika/uretim.py · uretim skill'i)
function calismaModDugme() {
  return `<button class="mod-dugme ${A.uretimModu === "tam" ? "tam" : ""}" data-eylem="modDegis" title="${A.uretimModu === "tam" ? "Tam otomatik: yalnız müziği sorar, sonuna kadar gider" : "Yarı otomatik: her aşamada durur, onaylarsın ya da revize istersin"}">${ikon(A.uretimModu === "tam" ? "oynat" : "plan", 13)}<span>${A.uretimModu === "tam" ? "Tam otomatik" : "Yarı otomatik"}</span></button>`;
}
const URETIM_DURUM = { bekliyor: ["", ""], surer: ["surer", "sürüyor"], kontrol: ["kontrol", "onayını bekliyor"], onaylandi: ["tamam", "onaylandı"], tamam: ["tamam", "tamam"], revize: ["surer", "revize ediliyor"], atlandi: ["atlandi", "atlandı"], hata: ["hata", "hata"] };
async function uretimYukle(kod, zorla = false) {
  const u = S.uretim[kod];
  if (u && (u.yukleniyor || (!zorla && Date.now() - u.zaman < 5000))) return;
  const once = u && u.ham;
  S.uretim[kod] = Object.assign(u || {}, { yukleniyor: true });
  try { const ham = await invoke("fabrika", { args: ["uretim", "durum", kod] }); S.uretim[kod] = Object.assign(JSON.parse(ham), { zaman: Date.now(), ham }); }
  catch (e) { S.uretim[kod] = { zaman: Date.now(), aktif: null, hazirlik: null, hata: String(e), ham: "hata" }; }
  if (once !== undefined && once === S.uretim[kod].ham) return;  // değişmediyse yeniden çizme (çalan müzik önizlemesi kesilmesin)
  if (S.marka === kod && (S.bolum === "pano" || S.bolum === "video" || S.bolum === "animasyon")) cizTuval();
}
function uretimCiktiHtml(c) {
  if (resimMi(c)) return `<button class="medya" data-eylem="dosyaAc" data-yol="${esc(c)}"><img loading="lazy" src="${dosyaSrc(c)}"><span>${esc(dosyaAdi(c))}</span></button>`;
  return `<button class="dosya" data-eylem="${videoMu(c) || /\.(md|json|txt)$/i.test(c) ? "dosyaAc" : "dosyaGoster"}" data-yol="${esc(c)}">${ikon(videoMu(c) ? "video" : "dosya", 15)}<span>${esc(dosyaAdi(c))}</span></button>`;
}
function hazirlikHtml(hz) {
  if (!hz) return "";
  const sorun = hz.maddeler.filter((x) => x.durum !== "tamam");
  if (!sorun.length) return `<div class="hazirlik-ozet iyi">${ikon("tik", 14)} Bütün aşamalar hazır</div>`;
  const engel = sorun.filter((x) => x.durum === "eksik");
  return `<button class="hazirlik-ozet ${engel.length ? "kotu" : "uyari"}" data-eylem="hazirlikAc">${ikon(engel.length ? "kalkan" : "plan", 14)}
      <span>${engel.length ? `${engel.length} eksik` : ""}${engel.length && sorun.length > engel.length ? " · " : ""}${sorun.length > engel.length ? `${sorun.length - engel.length} öneri` : ""}</span>
      <span class="cok-soluk">${S.hazirlikAcik ? "gizle" : "göster"}</span>${ikon(S.hazirlikAcik ? "asagi" : "sag", 13)}</button>
    ${S.hazirlikAcik ? `<div class="hazirlik-liste">${sorun.map((x) => `<div class="hz ${x.durum}"><span class="etiket">${x.kim === "kullanici" ? "sen" : "Claude"}</span><div><b>${esc(x.ad)}</b><small>${esc(x.nasil).replace(/`([^`]+)`/g, '<span class="mono">$1</span>')}</small></div></div>`).join("")}</div>` : ""}`;
}
const GUNLER = [["pzt", "Pazartesi"], ["sal", "Salı"], ["car", "Çarşamba"], ["per", "Perşembe"], ["cum", "Cuma"], ["cmt", "Cumartesi"], ["paz", "Pazar"]];
function otopilotHtml(u) {
  const oto = (u && u.otopilot) || [];
  if (oto.length) {
    return `<div class="otopilot">${ikon("zaman", 14)}<span><b>${esc(oto[0].baslik.replace("Otopilot · ", "Otomatik üretim: "))}</b>
      <small>sonraki: ${esc(String(oto[0].sonraki || "").replace("T", " "))} · tam otomatik, son onaylı müzikle · yayınlamaz</small></span>
      <button class="ikincil-dugme kucuk" data-eylem="otopilotSil">Kapat</button></div>`;
  }
  return `<div class="otopilot">${ikon("zaman", 14)}<span class="oto-etiket">Her hafta otomatik üret:</span>
    <select id="oto-gun">${GUNLER.map(([k, a]) => `<option value="${k}">${a}</option>`).join("")}</select>
    <input id="oto-saat" type="time" value="09:00">
    <button class="ikincil-dugme kucuk" data-eylem="otopilotKur" title="Windows Görev Zamanlayıcısı'na haftalık görev ekler; tam otomatik, son onayladığın müzikle; hiçbir şeyi yayınlamaz">Kur</button></div>`;
}
const ASAMA_KISA = { hazirlik: "Hazırlık", arastirma: "Araştırma", konu: "Konu", senaryo: "Senaryo", muzik: "Müzik", malzeme: "Malzeme", kurgu: "Kurgu", kalite: "Kalite", teslim: "Teslim" };
function sesOynaticiHtml(yol) {
  // tarayıcının beyaz <audio> çubuğu yerine panelin oynatıcısı (tek ortak Audio; ek2.js › sesCal)
  return `<div class="ses-oynatici" data-src="${esc(dosyaSrc(yol))}"><button class="so-dugme" data-eylem="sesCal" data-src="${esc(dosyaSrc(yol))}" title="Dinle">${ikon("oynat", 14)}</button>
    <span class="so-iz" data-eylem="sesSar" data-src="${esc(dosyaSrc(yol))}"><i></i></span><span class="so-sure mono">0:00</span></div>`;
}
function hatHtml(kod) {
  if (!S.uretim[kod]) { uretimYukle(kod); return ""; }
  uretimYukle(kod);
  const u = S.uretim[kod], is = u.aktif;
  if (u.hata) return `<div class="uyari-kutu">Üretim durumu okunamadı. ${esc(kisa(u.hata, 160))}</div>`;
  if (!is) {
    return `<div class="kart uretim-kart"><h3>Üretim hattı <span class="sag">${calismaModRozet()}</span></h3>
      <p class="aciklama" style="margin-top:0">Tek istemle araştırmadan teslime: araştırma → konu → senaryo → müzik → malzeme (çekim, web stok, Flow) → kurgu → kalite → teslim.</p>
      ${hazirlikHtml(u.hazirlik)}
      <button class="ana-dugme kucuk" data-eylem="uretimBaslat" style="margin-top:10px">${ikon("kivilcim", 15)} Uçtan uca üret</button>
      ${otopilotHtml(u)}</div>`;
  }
  const simdi = is.asamalar.find((a) => a.durum === "kontrol" || (a.soru && !["tamam", "onaylandi", "atlandi"].includes(a.durum))) || [...is.asamalar].reverse().find((a) => a.durum !== "bekliyor");
  const hat = is.asamalar.map((a) => `<div class="asama ${(URETIM_DURUM[a.durum] || [""])[0]}" title="${esc(a.baslik)}${a.ozet ? " — " + esc(a.ozet) : ""}"><span class="a-nokta">${a.durum === "onaylandi" || a.durum === "tamam" ? ikon("tik", 14) : a.durum === "atlandi" ? "–" : ""}</span><span>${esc(ASAMA_KISA[a.ad] || a.baslik.split(/[:,]/)[0].split(" ")[0])}</span></div>`).join("");
  let govde = "";
  if (simdi) {
    const bekliyor = simdi.durum === "kontrol" || simdi.soru;
    const sec = (simdi.secenekler || []).map((x, i) => `<div class="secenek">
        <b>${i + 1}</b><div class="s-ic"><span>${esc(x.etiket || dosyaAdi(x.yol || ""))}</span>${x.aciklama ? `<small>${esc(x.aciklama)}</small>` : ""}
          ${x.yol && /\.(mp3|wav|m4a|aac|ogg|flac)$/i.test(x.yol) ? sesOynaticiHtml(x.yol) : ""}</div>
        <button class="kucuk-dugme" data-eylem="uretimOnay" data-id="${esc(is.id)}" data-asama="${esc(simdi.ad)}" data-baslik="${esc(simdi.baslik)}" data-not="${esc(String(i + 1))}" data-mesaj="${esc(`${simdi.ad === "muzik" ? "Müzik" : esc(simdi.baslik)}: ${i + 1}. seçenek — ${x.etiket || ""}${x.yol ? " (" + x.yol + ")" : ""}`)}">${ikon("tik", 14)} Bunu seç</button></div>`).join("");
    govde = `<div class="uretim-simdi ${bekliyor ? "bekliyor" : ""}">
      <div class="u-bas"><b>${esc(simdi.baslik)}</b><span class="rozet ${simdi.durum === "kontrol" ? "uyari" : ""}">${esc((URETIM_DURUM[simdi.durum] || ["", simdi.durum])[1] || simdi.durum)}</span></div>
      ${simdi.ozet ? `<div class="md metin-blok">${md(kisa(simdi.ozet, 700))}</div>` : ""}
      ${simdi.ciktilar && simdi.ciktilar.length ? `<div class="u-cikti">${simdi.ciktilar.slice(0, 8).map(uretimCiktiHtml).join("")}</div>` : ""}
      ${simdi.soru ? `<div class="u-soru">${esc(simdi.soru)}</div>` : ""}
      ${sec ? `<div class="secenekler">${sec}</div>` : ""}
      ${bekliyor ? `<div class="dugme-sira">
        ${simdi.ad === "muzik" ? `<button class="ikincil-dugme" data-eylem="uretimOnay" data-id="${esc(is.id)}" data-asama="muzik" data-baslik="Müzik" data-not="kendin seç" data-mesaj="Müzik: kendin seç (puanı en yüksek olan).">${ikon("kivilcim", 14)} Sen seç</button>`
          : `<button class="ana-dugme kucuk" data-eylem="uretimOnay" data-id="${esc(is.id)}" data-asama="${esc(simdi.ad)}" data-baslik="${esc(simdi.baslik)}">${ikon("tik", 14)} Onayla, devam et</button>`}
        <button class="ikincil-dugme" data-eylem="uretimRevize" data-id="${esc(is.id)}" data-asama="${esc(simdi.ad)}" data-baslik="${esc(simdi.baslik)}">${ikon("tasarim", 14)} Revize iste</button></div>` : ""}
    </div>`;
  }
  return `<div class="kart uretim-kart"><h3>Üretim hattı <span class="sag">${is.mod === "tam" ? '<span class="rozet">Tam otomatik</span>' : '<span class="rozet">Yarı otomatik</span>'}</span></h3>
    <div class="cok-soluk u-istek">${esc(kisa(is.istek, 140))}${is.tur && is.tur !== "otomatik" ? ` · ${esc(is.tur)}` : ""}</div>
    <div class="hat uretim-hat">${hat}</div>${govde}${hazirlikHtml(u.hazirlik)}</div>`;
}
function aktifHatHtml(kod) { if (!S.uretim[kod]) uretimYukle(kod); return S.uretim[kod] && (S.uretim[kod].aktif || S.uretim[kod].hata) ? hatHtml(kod) : ""; }
function calismaModRozet() { return `<span class="rozet">${A.uretimModu === "tam" ? "Tam otomatik" : "Yarı otomatik"}</span>`; }

// revizyon karşılaştırma: önceki sürümle aynı anlardaki kareler (fabrika.py karsilastir) + ekran yazısı farkı
function karsilastirmaHtml(c) {
  const k = S.karsi[c.yol];
  if (!k || (!k.pano && !k.hata)) return "";
  if (k.hata) return `<div class="karsi-kutu"><div class="cok-soluk">${esc(k.hata)}</div></div>`;
  const secenek = (k.adaylar || []).map((a) => `<option value="${esc(a.yol)}" ${a.yol === k.eski ? "selected" : ""}>${esc(a.ad)} · ${tarihYaz(a.zaman * 1000)}</option>`).join("");
  const fark = (k.yazi_farki || []).map((x) => `<div class="${x[0] === "+" ? "eklendi" : "silindi"}"><b>${x[0] === "+" ? "+" : "−"}</b> ${esc(x.slice(1))}</div>`).join("");
  return `<div class="karsi-kutu">
    <div class="karsi-bas"><b>Sürüm karşılaştırma</b>
      <select data-degis="karsiSec" data-yol="${esc(c.yol)}">${secenek}</select>
      <span class="cok-soluk">${zamanYaz(k.sure[0])} → ${zamanYaz(k.sure[1])} sn</span>
      <button class="kucuk-dugme" data-eylem="karsiKapat" data-yol="${esc(c.yol)}" title="Kapat">${ikon("kapat", 14)}</button></div>
    <button class="medya karsi-pano" data-eylem="dosyaAc" data-yol="${esc(k.pano)}"><img src="${dosyaSrc(k.pano)}?t=${k.z || 0}"></button>
    <div class="karsi-fark">${fark || `<span class="cok-soluk">${k.yazi_karsilastirildi ? "Ekran yazıları aynı." : "Sürüm kayıtları eksik. Ekran yazıları karşılaştırılamadı."}</span>`}</div></div>`;
}
async function karsilastirYap(yeni, eski) {
  const k = S.karsi[yeni] = Object.assign(S.karsi[yeni] || {}, { surer: true, hata: null });
  cizTuval();
  try {
    if (!k.adaylar) k.adaylar = JSON.parse(await invoke("fabrika", { args: ["surumler", yeni] }));
    if (!k.adaylar.length) { k.hata = "Bu videonun önceki sürümü bulunamadı (aynı çıktı klasöründe ya da aynı seri numaralı eski üretimlerde)."; }
    else {
      const r = JSON.parse(await invoke("fabrika", { args: ["karsilastir", eski || k.adaylar[0].yol, yeni] }));
      Object.assign(k, r, { z: Date.now() });
    }
  } catch (e) { k.hata = "Karşılaştırma çalışmadı: " + kisa(String(e), 140); }
  k.surer = false;
  cizTuval();
}
function videoOnerilerHtml() {
  return `<div class="kart"><h3>Video için öneriler</h3><div class="oneri-izgara">${ONERILER.video.map(([t, a]) => `<button class="oneri" data-eylem="oneri" data-metin="${esc(t)}">${esc(t)}<small>${esc(a)}</small></button>`).join("")}</div></div>`;
}

function videoSagHtml(kod, v, m) {
  let h = "";
  const konular = v ? v.konular : [];
  const DURUM = { "öneri": "", "onaylandı": "iyi", "üretimde": "uyari", "yayında": "iyi" };
  h += `<div class="kart"><h3>Konular <span class="sag cok-soluk">${konular.length || ""}</span></h3>
    ${konular.length ? `<div class="konu-liste">${konular.slice(0, 8).map((k) => `<div class="konu">
        <div class="konu-bas"><b>${esc(k.baslik)}</b>${k.durum ? `<span class="rozet ${DURUM[k.durum] || ""}">${esc(k.durum)}</span>` : ""}</div>
        ${k.neden ? `<div class="konu-neden">${esc(k.neden)}</div>` : ""}
        ${k.acilis || k.kanca ? `<div class="konu-kanca">Açılış: ${esc(k.acilis || k.kanca)}</div>` : ""}
        <button class="kucuk-dugme" data-eylem="oneri" data-metin="${esc(`«${k.baslik}» konusuyla video kurgula.${k.neden ? " Gerekçe: " + k.neden + "." : ""}${k.acilis || k.kanca ? " Açılış: " + (k.acilis || k.kanca) + "." : ""}${k.konsept ? " Konsept: " + k.konsept + "." : ""} (konular.json › ${k.id || ""})`)}">${ikon("video", 14)} Bu konuyla video</button></div>`).join("")}</div>`
      : `<p class="aciklama" style="margin-top:0">Konu listesi yok. Araştırma; Instagram, Search Console ve trendlerden gerekçeli konular çıkarır.</p>`}
    <button class="ikincil-dugme" data-eylem="oneri" data-metin="${esc(`${m.ad || kod} için araştırma yap (araştırma skill'i: Instagram, Search Console, trend, yerel gündem) ve gerekçeli video konularını konular.json'a yaz.`)}" style="margin-top:10px">${ikon("kontrol", 15)} Araştır, konu çıkar</button></div>`;
  if (v && v.projeler.length) {
    const sec = secProje(kod);
    // aynı konunun yeniden üretimleri tek satır + sürüm sayısı (en yenisi açılır)
    const grup = [];
    for (const p of v.projeler) {
      const ad = p.konu || p.ad, g = grup.find((x) => x.ad === ad);
      if (g) g.surumler.push(p); else grup.push({ ad, surumler: [p] });
    }
    h += `<div class="kart"><h3>Kurgular <span class="sag cok-soluk">${grup.length}</span></h3><div class="proje-liste">${grup.slice(0, 14).map((g) => {
      const p = (sec && g.surumler.find((x) => x.ad === sec.ad)) || g.surumler[0];
      const c = sonCikti(p), kal = c && c.kalite;
      return `<button class="proje-satir ${sec && g.surumler.some((x) => x.ad === sec.ad) ? "secili" : ""}" data-eylem="projeSec" data-ad="${esc(p.ad)}" title="${esc(p.ad)}">
        <span class="proje-satir-ad">${esc(g.ad)}${g.surumler.length > 1 ? `<span class="rozet-sayi" title="${g.surumler.length} sürüm">${g.surumler.length}</span>` : ""}</span>
        <span class="proje-satir-alt">${tarihYaz(Math.max(p.degisti, c ? c.zaman : 0) * 1000)}${p.sure ? " · " + zamanYaz(p.sure) + " sn" : ""}${c ? "" : " · render yok"}</span>
        ${kal ? `<i class="nokta ${KALITE_RENK[kal.durum] || ""}" title="kalite: ${esc(kal.durum)}"></i>` : ""}</button>`;
    }).join("")}</div></div>`;
  }
  if (v) {
    const mz = v.malzeme;
    const satir = (ad, deger, yol) => `<button class="dosya" ${yol ? `data-eylem="klasorAc" data-yol="${esc(yol)}"` : "disabled"}>${ikon("klasor", 15)}<span>${esc(ad)}</span><span class="cok-soluk" style="margin-left:auto">${esc(deger)}</span></button>`;
    h += medyaBankasiHtml(kod);
    h += `<div class="kart"><h3>Malzeme</h3>
      ${satir("Çekimler", mz.cekimler.length + " video", mz.klasor + "\\cekimler")}
      ${satir("Müzik", mz.muzik.length + " parça", mz.klasor + "\\muzik")}
      ${mz.stok ? satir("Stok", mz.stok + " dosya", mz.klasor + "\\stok") : ""}
      ${mz.gorseller ? satir("Görseller", mz.gorseller + " dosya", mz.klasor + "\\gorseller") : ""}
      ${mz.dis_klasorler.map((d) => satir(d.yol, d.dosya + " dosya kullanıldı", d.yol)).join("")}</div>`;
  }
  const stilYol = "hafiza/stil.md#Video", stilMetni = S.metin[kod + "::" + stilYol];
  h += kitHtml(S.kit[kod], m);
  h += `<div class="kart"><h3>Video tarzı<span class="sag cok-soluk mono" style="font-size:11px">stil.md#Video</span></h3>
    ${stilMetni === undefined ? '<span class="donen"></span>' : `<div class="md metin-blok">${md(stilMetni.replace(/^##[^\n]*\n/, "")) || '<span class="cok-soluk">Henüz yazılmadı.</span>'}</div>`}</div>`;
  return h;
}

const kaliciProje = { video: null, src: "" };
function cizVideo(k, kod) {
  const m = markaBul(kod) || {};
  const vv = S.video[kod], v = vv && vv.veri;
  videoYukle(kod);
  if (!vv || (vv.yukleniyor && !v)) { k.innerHTML = `<div class="iki-kolon"><div class="kolon"><div class="kart"><span class="donen"></span></div></div><div class="kolon"></div></div>`; return; }
  k.innerHTML = `<div class="iki-kolon"><div class="kolon">${vv.hata ? `<div class="uyari-kutu">${esc(vv.hata)}</div>` : videoSolHtml(kod, v)}</div><div class="kolon">${videoSagHtml(kod, v, m)}</div></div>`;
  onizlemeYerlestir();
  const p = secProje(kod), c = sonCikti(p), yer = $("#projeVideo");
  if (yer && c) {
    const src = dosyaSrc(c.yol) + "?t=" + Math.round(c.zaman);
    if (!kaliciProje.video || kaliciProje.src !== src) {
      kaliciProje.video = document.createElement("video");
      Object.assign(kaliciProje.video, { src, controls: true, loop: true, preload: "metadata", className: "son-video" });
      kaliciProje.src = src;
    }
    yer.appendChild(kaliciProje.video);
  }
  if (p && !p.hata) sahneYukle(p.kurgu, String(Math.round(Math.max(p.degisti, c ? c.zaman : 0))));
  fazla(k);
  if (!S.kit[kod]) kitAl(kod).then(() => S.marka === kod && S.bolum === "video" && cizTuval());
  if (S.metin[kod + "::hafiza/stil.md#Video"] === undefined) dugumAl(kod, "hafiza/stil.md#Video").then(() => S.marka === kod && S.bolum === "video" && cizTuval());
}

// hafıza: bilgi ağacı + görünüm
// hafıza ağacında JSON anahtarları (sehir_videosu, animasyon_altyazi) okunur ada çevrilir; dosya adları ve başlıklar olduğu gibi
const AD_SOZLUK = { kisa_ad: "Kısa ad", takma_adlar: "Takma adlar", ses_profili: "Ses profili", site_proje: "Web sitesi projesi",
  animasyon_altyazi: "Animasyon altyazısı", sehir_videosu: "Şehir videosu", malzeme_klasorleri: "Malzeme klasörleri",
  vitrin: "Vitrin", kapanis: "Kapanış", renkler: "Renkler", fontlar: "Fontlar", logolar: "Logolar", iletisim: "İletişim",
  sosyal: "Sosyal medya", _kaynaklar: "Kaynaklar", karakterler: "Karakterler", anlatici: "Anlatıcı" };
function okunurAd(ad) {
  if (AD_SOZLUK[ad]) return AD_SOZLUK[ad];
  if (/^[a-z0-9]+(_[a-z0-9çğıöşü]+)+$/.test(ad)) { const t = ad.replace(/_/g, " "); return t[0].toLocaleUpperCase("tr") + t.slice(1); }
  return ad;
}
function dugumHtml(d, yolAnahtar) {
  const anahtar = yolAnahtar + "/" + d.ad;
  const cocuk = d.dallar && d.dallar.length;
  const acik = S.acik.has(anahtar);
  const uyari = d.ad.startsWith("⚠");
  const secili = S.secili && d.yol && S.secili === d.yol;
  const sayi = d.sayi !== undefined && d.tur !== "bolum" ? d.sayi : "";
  return `<div class="dugum ${secili ? "secili" : ""} ${uyari ? "uyari" : ""}" data-eylem="dugum" data-anahtar="${esc(anahtar)}" data-yol="${esc(d.yol || "")}" data-cocuk="${cocuk ? 1 : 0}" title="${esc(d.ozet || "")}">
    <span class="ok ${acik ? "acik" : ""}">${cocuk ? ikon("sag", 12) : "·"}</span><span class="ad" ${okunurAd(d.ad) !== d.ad ? `title="${esc(d.ad)}"` : ""}>${esc(okunurAd(d.ad))}</span><span class="sayi">${sayi}</span></div>
    ${cocuk && acik ? `<div class="alt-dugumler">${d.dallar.map((x) => dugumHtml(x, anahtar)).join("")}</div>` : ""}`;
}
function cizHafiza(k, kod) {
  const a = S.agac[kod];
  if (!a) { k.innerHTML = '<div class="kart"><span class="donen"></span> Bilgi ağacı yükleniyor…</div>'; agacAl(kod).then(() => S.marka === kod && S.bolum === "hafiza" && cizTuval()); return; }
  let gorunum = `<div class="bos-kutu">Soldaki ağaçtan bir dal seç: markanın bütün bilgisi burada.<br><span class="cok-soluk">Claude da aynı ağacı kullanıyor (istek_coz · bilgi_agaci · dugum_oku).</span></div>`;
  if (S.secili) {
    const icerik = S.metin[kod + "::" + S.secili];
    let govde;
    if (icerik === undefined) { govde = '<span class="donen"></span>'; dugumAl(kod, S.secili).then(() => S.marka === kod && S.bolum === "hafiza" && cizTuval()); }
    else if (/^marka\.json/.test(S.secili) || /^\s*[\[{]/.test(icerik)) govde = `<pre class="md mono" style="white-space:pre-wrap;margin:0">${esc(icerik)}</pre>`;
    else if (resimMi(S.secili)) { const m = markaBul(kod); govde = `<img src="${dosyaSrc(m.klasor + "\\" + S.secili.replace(/\//g, "\\"))}" style="max-width:100%;border-radius:12px">`; }
    else govde = `<div class="md metin-blok">${md(icerik) || '<span class="cok-soluk">(boş)</span>'}</div>`;
    gorunum = `<div class="yol">${esc(S.secili)}</div>${govde}`;
  }
  k.innerHTML = `<div class="hafiza"><div class="agac">${(a.dallar || []).map((d) => dugumHtml(d, "")).join("")}
    <div style="padding:10px 8px 4px"><button class="kucuk-dugme" data-eylem="agacYenile">${ikon("yenile", 15)} Yenile</button></div></div>
    <div class="gorunum">${gorunum}</div></div>`;
}

// ilham + görseller
function cizIlham(k, kod) {
  const a = S.agac[kod];
  const m = markaBul(kod) || {};
  if (!a) { k.innerHTML = '<div class="kart"><span class="donen"></span> Yükleniyor…</div>'; agacAl(kod).then(() => S.marka === kod && S.bolum === "ilham" && cizTuval()); return; }
  const il = (a.dallar || []).find((x) => x.ad === "İlham") || { dallar: [] };
  const varlik = (a.dallar || []).find((x) => x.ad === "Varlıklar") || { dallar: [] };
  const gorsel = (varlik.dallar || []).find((x) => x.ad === "Görseller") || { dallar: [] };
  const ADI = { tasarim: "Tasarım örnekleri", video: "Video örnekleri", animasyon: "Animasyon örnekleri" };
  const yolu = (d) => m.klasor + "\\" + d.yol.replace(/\//g, "\\");
  let h = `<div class="kolon">`;
  for (const t of il.dallar || []) {
    const dosyalar = t.dallar || [];
    h += `<div class="kart"><h3>${esc(ADI[t.ad] || t.ad)} <span class="sag"><button class="kucuk-dugme" data-eylem="klasorAc" data-yol="${esc(m.klasor + "\\ilham\\" + t.ad)}">${ikon("klasor", 15)} Klasörü aç</button></span></h3>
      ${dosyalar.length ? `<div class="izgara">${dosyalar.map((d) => resimMi(d.yol)
        ? `<button class="kucuk-resim" data-eylem="dosyaAc" data-yol="${esc(yolu(d))}"><img loading="lazy" src="${dosyaSrc(yolu(d))}"><span>${esc(d.ad)} · ${esc(d.ozet || "")}</span></button>`
        : `<button class="dosya" data-eylem="dosyaAc" data-yol="${esc(yolu(d))}">${ikon("dosya", 15)}<span>${esc(d.ad)}</span><span class="cok-soluk" style="margin-left:auto">${esc(d.ozet || "")}</span></button>`).join("")}</div>`
        : `<div class="bos-kutu">Henüz örnek yok. Beğendiğin ${t.ad === "tasarim" ? "tasarımları" : t.ad === "video" ? "videoları" : "animasyonları"} bu klasöre bırak; Claude inceleyip markanın tarzına işler.</div>`}</div>`;
  }
  const gl = (gorsel.dallar || []).filter((d) => resimMi(d.yol));
  h += `<div class="kart"><h3>Marka görselleri <span class="sag cok-soluk">${gl.length}</span></h3>${gl.length ? `<div class="izgara">${gl.map((d) => `<button class="kucuk-resim" data-eylem="dosyaAc" data-yol="${esc(yolu(d))}"><img loading="lazy" src="${dosyaSrc(yolu(d))}"><span>${esc(d.ad)}</span></button>`).join("")}</div>` : '<div class="cok-soluk">Görsel yok.</div>'}</div>`;
  k.innerHTML = h + "</div>";
}

// ------------------------------------------------------------------ ayarlar
function anahtar(acik, eylem, veri = "") {
  return `<button class="anahtar ${acik ? "acik" : ""}" data-eylem="${eylem}" ${veri}><i></i></button>`;
}
function ayarlarHtml() {
  const b = S.bilgi || {};
  const bol = S.ayarBolum;
  const eksik = rehberEksik();
  const NAV = [["rehber", "Kurulum rehberi" + (eksik ? ` <span class="nav-sayi">${eksik}</span>` : ""), "kontrol"], ["profil", "Profil", "ev"], ["yz", "Yapay zekâ", "kivilcim"], ["markalar", "Markalar", "pano"], ["baglanti", "Bağlantılar", "kilit"], ["gorunum", "Görünüm", "animasyon"], ["sistem", "Sistem", "ayar"]];
  let ic = "";
  if (bol === "rehber") {
    ic = rehberSayfaHtml();
  } else if (bol === "profil") {
    ic = `<h2>Profil</h2>
      <label class="alan"><span>Adın</span><input data-ayar="isim" value="${esc(A.isim)}" maxlength="40" placeholder="Adın"></label>
      <p class="aciklama">Ana sayfadaki selamda ve yapay zekâ seninle konuşurken kullanılır.</p>
      ${hesaplarHtml()}`;
  } else if (bol === "yz") {
    ic = `<h2>Yapay zekâ</h2>
      <h3>Varsayılan model</h3>
      <div class="model-kartlar">${SAGLAYICILAR[0].modeller.map((m) => `<button class="model-kart ${A.model === m.id ? "secili" : ""}" data-eylem="modelSec" data-model="${m.id}" data-yerinde="1">${saglayiciLogo("claude")}<b>Claude ${esc(m.ad)}</b><small>${esc(m.not)}</small></button>`).join("")}</div>
      <h3>Çaba</h3>
      <div class="segment">${CABALAR.map(([c, ad]) => `<button class="${A.caba === c ? "secili" : ""}" data-eylem="cabaSec" data-caba="${c}" data-yerinde="1">${ad}</button>`).join("")}</div>
      <p class="aciklama">Yüksek çaba daha uzun düşünür: kurgu ve senaryo için iyi, kısa sorular için yavaş.</p>
      <h3>Yetkiler</h3>
      <div class="yetki-kartlar">${YETKILER.map(([k, ad, not]) => `<button class="model-kart ${A.yetki === k ? "secili" : ""}" data-eylem="yetkiSec" data-yetki="${k}">${ikon(k === "okuma" ? "kitap" : k === "onayli" ? "kalkan" : "kivilcim", 18)}<b>${ad}</b><small>${not}</small></button>`).join("")}</div>
      <p class="aciklama">Zamanlanmış görevler başsız çalıştığı için her zaman serbest yetkiyle çalışır (yayınlamaz, göndermez).</p>
      <h3>Diğer yapay zekâlar</h3>
      ${SAGLAYICILAR.slice(1).map((s) => { const d = (S.digerDurum || {})[s.id]; return `<div class="ayar-satir">${saglayiciLogo(s.id)}<span><b>${esc(s.ad)}</b><small>${esc(s.not)}${d && d.not ? " · " + esc(d.not) : ""}</small></span>${!d ? '<span class="donen"></span>' : d.oturum ? '<span class="rozet iyi">Bağlı</span>' : d.kurulu ? '<span class="rozet uyari">Giriş gerekli</span>' : '<span class="rozet kotu">Kurulu değil</span>'}</div>`; }).join("")}
      <p class="aciklama">ChatGPT ve Gemini kendi hesabınla çalışır; panel onay kartını yalnız Claude destekler, bu yüzden "Sorarak" yetkisinde ikisi yalnız okur. Gemini için bir kez terminalde <span class="mono">gemini</span> çalıştırıp Google ile giriş yap.</p>
      <h3>Claude motoru</h3>
      <div class="mono cok-soluk">${esc(S.claudeYolu || S.claudeBulundu || "bulunamadı")}</div>`;
  } else if (bol === "markalar") {
    const sil = S.silinenler;
    ic = `<h2>Markalar</h2>
      <p class="aciklama">Sürükleyerek sırala; sol menü ve ikon çubuğu bu sırayı kullanır.</p>
      <div class="ayar-marka-liste" data-sirala="1">${S.markalar.map((m) => `<div class="ayar-marka" data-surukle="1" data-kod="${esc(m.kod)}">
          <span class="tutamac">${ikon("tut", 16)}</span>${logoKutu(m, 34)}<span class="kart-yazi"><b>${esc(m.ad)}</b><small>${esc(m.kod)}</small></span>
          <button class="kucuk-dugme" data-eylem="klasorAc" data-yol="${esc(m.klasor)}">${ikon("klasor", 15)}</button>
          <button class="kucuk-dugme tehlike" data-eylem="markaSilSor" data-kod="${esc(m.kod)}">${ikon("cop", 15)} Sil</button></div>`).join("")}</div>
      <button class="ikincil-dugme" data-eylem="sihirbazAc" style="margin-top:12px">${ikon("arti", 16)} Marka ekle</button>
      <h3>Silinenler</h3>
      ${sil === null ? '<span class="donen"></span>' : sil.length ? sil.map((x) => `<div class="ayar-satir"><span><b>${esc(x.ad)}</b><small>${esc(x.kod)} · ${esc(x.zaman.replace(/^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2}).*/, "$3.$2.$1 $4:$5"))}</small></span><button class="kucuk-dugme" data-eylem="markaGeriAl" data-klasor="${esc(x.klasor)}">${ikon("yenile", 15)} Geri al</button></div>`).join("") : '<p class="aciklama">Silinen marka yok. Silinen markalar kalıcı silinmez, <span class="mono">.silinenler/</span> klasörüne taşınır.</p>'}`;
  } else if (bol === "baglanti") {
    const an = S.anahtarlar;
    const el = an && an.elevenlabs, ses = an && an.elevenlabs_ses;
    const durumYazi = !an ? '<span class="donen"></span>' : el.var
      ? `<span class="rozet iyi">${ikon("tik", 13)} Bağlı</span> <span class="mono cok-soluk">${esc(el.goster)}${el.kaynak === "ortam" ? " · ortam değişkeni" : ""}</span>`
      : '<span class="rozet">Bağlı değil</span>';
    ic = `<h2>Bağlantılar</h2>
      <p class="aciklama">Anahtarlar Windows Kimlik Bilgisi Yöneticisi'nde saklanır (bu bilgisayar, bu kullanıcı): proje klasörüne, sohbete ve hafızaya yazılmaz. Yapay zekâ anahtarı görmez; seslendirme motoru gerektiğinde kendisi okur.</p>
      <h3>ElevenLabs · seslendirme</h3>
      <div class="ayar-satir"><span><b>Durum</b><small>${S.anahtarMesaj ? esc(S.anahtarMesaj) : "Seslendirmeli videolar (vf.py, seslendirme) bu anahtarı kullanır."}</small></span><span>${durumYazi}</span></div>
      <label class="alan"><span>API anahtarı</span><input id="el-anahtar" type="password" autocomplete="off" spellcheck="false" placeholder="${el && el.var ? "Yenisini yapıştır (eskisinin yerine geçer)" : "sk_…"}"></label>
      <div class="dugme-sira">
        <button class="ana-dugme kucuk" data-eylem="anahtarKaydet" data-ad="elevenlabs" data-alan="el-anahtar">${ikon("tik", 15)} Kaydet</button>
        <button class="ikincil-dugme" data-eylem="anahtarSina" data-ad="elevenlabs" ${el && el.var ? "" : "disabled"}>${ikon("yenile", 15)} Bağlantıyı sına</button>
        ${el && el.kaynak === "kayıt" ? `<button class="kucuk-dugme tehlike" data-eylem="anahtarSil" data-ad="elevenlabs">${ikon("cop", 15)} Sil</button>` : ""}
      </div>
      <p class="aciklama">ElevenLabs › Profile › API Keys. Seslendirme için “Text to Speech” izni yeter; kalan karakteri görmek için “User” okuma izni de ver.</p>
      <div class="alt-baslik" style="margin-top:14px">Marka sesleri</div>
      <p class="aciklama" style="margin-top:2px">Sesler adıyla çağrılır; kimliği hesabının kitaplığından bulunur. "Bağlantıyı sına" hangisinin kitaplıkta olmadığını söyler.</p>
      ${markaSesleriHtml()}
      <details class="katla"><summary>Yedek ses (Voice ID, isteğe bağlı)</summary>
        <label class="alan"><span>Markada ses tanımlı değilse</span><input id="el-ses" autocomplete="off" spellcheck="false" value="${esc((ses && ses.goster) || "")}" placeholder="ör. ElevenLabs › Voices › ses › ID"></label>
        <div class="dugme-sira"><button class="ikincil-dugme" data-eylem="anahtarKaydet" data-ad="elevenlabs_ses" data-alan="el-ses">${ikon("tik", 15)} Kaydet</button></div></details>
      <h3>Stok video · web'den çekim</h3>
      <p class="aciklama">Çekim yetmediğinde şehir, yemek ve doku görüntüleri web'den indirilir (lisansı kaydedilir). Wikimedia Commons anahtarsız çalışır; Pexels ve Pixabay ücretsiz anahtarla çok daha fazla dikey video verir.</p>
      ${["pexels", "pixabay"].map((ad) => { const x = an && an[ad]; return `<div class="ayar-satir"><span><b>${ad === "pexels" ? "Pexels" : "Pixabay"}</b><small>${ad === "pexels" ? "pexels.com/api · ücretsiz anahtar" : "pixabay.com/api/docs · ücretsiz anahtar"}</small></span><span>${!an ? '<span class="donen"></span>' : x && x.var ? `<span class="rozet iyi">${ikon("tik", 13)} Bağlı</span> <span class="mono cok-soluk">${esc(x.goster)}</span>` : '<span class="rozet">Bağlı değil</span>'}</span></div>
      <label class="alan"><span>${ad === "pexels" ? "Pexels" : "Pixabay"} API anahtarı</span><input id="an-${ad}" type="password" autocomplete="off" spellcheck="false" placeholder="${x && x.var ? "Yenisini yapıştır" : "anahtarı yapıştır"}"></label>
      <div class="dugme-sira"><button class="ana-dugme kucuk" data-eylem="anahtarKaydet" data-ad="${ad}" data-alan="an-${ad}">${ikon("tik", 15)} Kaydet</button>
        <button class="ikincil-dugme" data-eylem="anahtarSina" data-ad="${ad}" ${x && x.var ? "" : "disabled"}>${ikon("yenile", 15)} Sına</button>
        ${x && x.kaynak === "kayıt" ? `<button class="kucuk-dugme tehlike" data-eylem="anahtarSil" data-ad="${ad}">${ikon("cop", 15)} Sil</button>` : ""}</div>`; }).join("")}`;
  } else if (bol === "gorunum") {
    ic = `<h2>Görünüm</h2>
      <div class="ayar-satir"><span><b>Animasyonlar</b><small>Sayfa geçişleri, dönen selam, yazılan öneriler, kart girişleri.</small></span>${anahtar(A.animasyon, "animasyonDegis")}</div>`;
  } else {
    ic = `<h2>Sistem</h2>
      <table class="tablo">
        <tr><td>Açılış süresi</td><td>${b.acilis_ms ?? "?"} ms</td></tr>
        <tr><td>Proje klasörü</td><td class="mono">${esc(b.kok || "")}</td></tr>
        <tr><td>Claude motoru</td><td class="mono">${esc(S.claudeYolu || S.claudeBulundu || "ilk mesajda bulunur")}</td></tr>
        <tr><td>Son kullanılan model</td><td>${esc(S.modelGercek || "—")}</td></tr>
        <tr><td>Ajan günlüğü</td><td class="mono">${esc((b.kok || "") + "\\fabrika\\.panel_ajan.log")}</td></tr>
        <tr><td>Sürüm</td><td>${esc(b.surum || "")}</td></tr>
      </table>
      <button class="ikincil-dugme" data-eylem="kurulumTekrar" style="margin-top:16px">${ikon("yenile", 16)} Kurulum ekranını yeniden göster</button>`;
  }
  return `<div class="perde" data-eylem="ayarlarKapat"><div class="ayar-pencere" data-eylem="yut">
    <nav class="ayar-nav"><div class="ayar-nav-bas">Ayarlar</div>${NAV.map(([k, ad, ik]) => `<button class="${bol === k ? "aktif" : ""}" data-eylem="ayarBolum" data-bolum="${k}">${ikon(ik, 17)} ${ad}</button>`).join("")}</nav>
    <div class="ayar-ic" key="${bol}">${ic}</div>
    <button class="kapat-x" data-eylem="ayarlarKapat" title="Kapat (Esc)">${ikon("kapat", 18)}</button>
  </div></div>`;
}

// ------------------------------------------------------------------ marka ekleme sihirbazı
const TONLAR = ["Samimi", "Sıcak", "Kurumsal", "Güven veren", "Esprili", "Enerjik", "Lüks", "Sade", "Geleneksel", "Genç"];
const SEKTORLER = ["Lokanta / restoran", "Kafe", "Kasap / şarküteri", "Sağlık / klinik", "Güzellik / bakım", "Mağaza / perakende", "Hizmet"];
function kodUret(ad) {
  return (ad || "").toLocaleLowerCase("tr").replace(/[çğıöşü]/g, (c) => ({ ç: "c", ğ: "g", ı: "i", ö: "o", ş: "s", ü: "u" }[c])).replace(/[^a-z0-9]+/g, "").slice(0, 30);
}
function sihirbazHtml() {
  const z = S.sihirbaz, v = z.veri, adim = z.adim;
  const ADIM = ["Temel", "Görünüm", "Ses ve iletişim", "Özet"];
  const gir = (ad, etiket, ph = "", tip = "text") => `<label class="alan"><span>${etiket}</span><input type="${tip}" data-alan="${ad}" value="${esc(v[ad] || "")}" placeholder="${esc(ph)}"></label>`;
  let ic = "";
  if (adim === 0) {
    ic = `${gir("ad", "Marka adı *", "ör. Kafe Lale")}
      <div class="iki-alan">${gir("kisa_ad", "Kısa ad", "ör. Lale")}${gir("sehir", "Şehir", "ör. İzmir")}</div>
      <label class="alan"><span>Sektör</span></label>
      <div class="secim-cipler">${SEKTORLER.map((s) => `<button class="${v.sektor === s ? "secili" : ""}" data-eylem="sihirbazSec" data-ad="sektor" data-deger="${esc(s)}">${esc(s)}</button>`).join("")}</div>
      ${gir("sektor", "", "ya da kendin yaz")}
      ${gir("slogan", "Slogan", "varsa")}
      <div class="kod-satir cok-soluk">Klasör adı: <span class="mono">${esc(v.kod || kodUret(v.ad) || "…")}</span></div>`;
  } else if (adim === 1) {
    const renk = (ad, etiket) => `<div class="renk-alan"><span>${etiket}</span><label class="renk-sec ${v[ad + "_yok"] ? "pasif" : ""}"><input type="color" data-alan="${ad}" value="${esc(v[ad] || "#888888")}"><span class="mono">${esc(v[ad_yok(ad)] ? "bilinmiyor" : v[ad] || "#888888")}</span></label>
      <label class="onay-kutu"><input type="checkbox" data-alan="${ad}_yok" ${v[ad + "_yok"] ? "checked" : ""}> Bilmiyorum</label></div>`;
    ic = `<div class="iki-alan">${renk("renk_ana", "Ana renk")}${renk("renk_ikincil", "İkincil renk")}</div>
      <div class="iki-alan">${gir("font_baslik", "Başlık fontu", "ör. Bozon Black Italic")}${gir("font_govde", "Metin fontu", "ör. Bozon Regular")}</div>
      <div class="bilgi-kutu">${ikon("ilham", 18)}<span>Bilmediğin alanları boş bırak; Claude tahmin etmez, sana sorar. Logo ve font dosyalarını marka oluşunca <b>Klasör</b> düğmesiyle açılan klasöre bırakman yeterli.</span></div>`;
  } else if (adim === 2) {
    ic = `<label class="alan"><span>Anlatım tonu (birkaç tane seçebilirsin)</span></label>
      <div class="secim-cipler">${TONLAR.map((t) => `<button class="${(v.tonlar || []).includes(t) ? "secili" : ""}" data-eylem="sihirbazTon" data-deger="${esc(t)}">${esc(t)}</button>`).join("")}</div>
      <label class="alan"><span>Hitap</span></label>
      <div class="segment">${[["siz", "Siz"], ["sen", "Sen"], ["", "Bilmiyorum"]].map(([k, ad]) => `<button class="${(v.hitap || "") === k ? "secili" : ""}" data-eylem="sihirbazSec" data-ad="hitap" data-deger="${k}">${ad}</button>`).join("")}</div>
      ${gir("hedef", "Hedef kitle", "ör. İzmir'de çalışanlar, aileler")}
      <div class="iki-alan">${gir("web", "Web sitesi", "https://…")}${gir("instagram", "Instagram", "@kullanici")}</div>
      <div class="iki-alan">${gir("telefon", "Telefon", "")}${gir("adres", "Adres", "")}</div>
      ${gir("takma", "Takma adlar", "virgülle: lale, kafe lale")}`;
  } else {
    const satirlar = [["Marka", v.ad], ["Klasör", v.kod || kodUret(v.ad)], ["Kısa ad", v.kisa_ad], ["Şehir", v.sehir], ["Sektör", v.sektor], ["Slogan", v.slogan],
      ["Ana renk", v.renk_ana_yok ? "" : v.renk_ana], ["İkincil renk", v.renk_ikincil_yok ? "" : v.renk_ikincil], ["Başlık fontu", v.font_baslik], ["Metin fontu", v.font_govde],
      ["Ton", (v.tonlar || []).join(", ")], ["Hitap", v.hitap], ["Hedef kitle", v.hedef], ["Web", v.web], ["Instagram", v.instagram], ["Telefon", v.telefon], ["Adres", v.adres]];
    const eksik = satirlar.filter(([, d]) => !d).map(([a]) => a);
    ic = `<table class="tablo ozet-tablo">${satirlar.filter(([, d]) => d).map(([a, d]) => `<tr><td>${esc(a)}</td><td>${a.includes("renk") ? `<i class="renk-nokta" style="background:${cssRenk(d)}"></i>` : ""}${esc(d)}</td></tr>`).join("")}</table>
      ${eksik.length ? `<div class="bilgi-kutu">${ikon("kivilcim", 18)}<span><b>Eksikler:</b> ${esc(eksik.join(", "))}.<br>Claude bunları sana birkaç kısa soruyla soracak ve cevaplarını hafızaya kaydedecek.</span></div>` : ""}
      <label class="onay-kutu buyuk"><input type="checkbox" data-alan="claude_sorsun" ${v.claude_sorsun !== false ? "checked" : ""}> Oluşturunca Claude eksikleri sorarak tamamlasın${v.web || v.instagram ? " (önce web sitesi / Instagram'dan öğrenir)" : ""}</label>
      ${z.hata ? `<div class="hata-kutu">${esc(z.hata)}</div>` : ""}`;
  }
  const son = adim === 3;
  return `<div class="perde" data-eylem="sihirbazKapat"><div class="sihirbaz" data-eylem="yut">
    <div class="sihirbaz-bas"><b>Yeni marka</b><div class="adim-cubugu">${ADIM.map((a, i) => `<span class="${i === adim ? "aktif" : i < adim ? "gecti" : ""}">${i + 1}. ${a}</span>`).join("")}</div>
      <button class="kucuk-dugme" data-eylem="sihirbazKapat">${ikon("kapat", 16)}</button></div>
    <div class="sihirbaz-ic" key="${adim}">${ic}</div>
    <div class="sihirbaz-alt">${adim > 0 ? `<button class="ikincil-dugme" data-eylem="sihirbazGeri">Geri</button>` : "<span></span>"}
      <button class="ana-dugme kucuk" data-eylem="${son ? "sihirbazBitir" : "sihirbazIleri"}" ${z.calisiyor ? "disabled" : ""}>${son ? (z.calisiyor ? '<span class="donen"></span> Oluşturuluyor' : "Markayı oluştur") : "İleri"} ${son ? "" : ikon("sag", 16)}</button></div>
  </div></div>`;
}
const ad_yok = (ad) => ad + "_yok";
async function sihirbazBitir() {
  const z = S.sihirbaz, v = z.veri;
  const ad = (v.ad || "").trim();
  const kod = (v.kod || kodUret(ad));
  if (!ad || !kod) { z.adim = 0; z.hata = "Marka adı gerekli."; return ciz(); }
  if (markaBul(kod)) { z.hata = `Bu klasör adıyla marka var: ${kod}`; return ciz(); }
  const alanlar = {
    kisa_ad: v.kisa_ad, sehir: v.sehir, sektor: v.sektor, slogan: v.slogan, web: v.web, instagram: v.instagram, telefon: v.telefon, adres: v.adres,
    "renkler.ana": v.renk_ana_yok ? "" : v.renk_ana, "renkler.ikincil": v.renk_ikincil_yok ? "" : v.renk_ikincil,
    "yazi.baslik.aile": v.font_baslik ? [v.font_baslik] : "", "yazi.govde.aile": v.font_govde ? [v.font_govde] : "",
    "anlatim.ton": (v.tonlar || []).join(", ").toLocaleLowerCase("tr"), "anlatim.hitap": v.hitap, "anlatim.hedef_kitle": v.hedef,
    takma_adlar: v.takma ? v.takma.split(",").map((x) => x.trim()).filter(Boolean) : "",
  };
  z.calisiyor = true; z.hata = ""; ciz();
  try {
    await invoke("fabrika", { args: ["kur", kod, ad, JSON.stringify(alanlar)] });
  } catch (e) { z.calisiyor = false; z.hata = "Oluşturulamadı: " + e; return ciz(); }
  A.sira = [...S.markalar.map((m) => m.kod), kod]; ayarKaydet();
  await markalariYukle();
  const sor = v.claude_sorsun !== false;
  S.sihirbaz = null; S.ekran = "calisma"; S.marka = kod; S.bolum = "pano"; S.secili = null;
  gecis();
  if (sor) {
    const kaynak = [v.web && `web sitesi ${v.web}`, v.instagram && `Instagram ${v.instagram}`].filter(Boolean).join(" ve ");
    sohbetGonder(
      `Yeni bir marka oluşturdum: ${ad} (${kod}). Formdan girdiğim bilgiler marka hafızasında. ` +
      (kaynak ? `Önce ${kaynak} üzerinden öğrenebildiklerini öğren ve kaynağıyla kaydet. ` : "") +
      `Sonra eksik ya da belirsiz olanları tamamlamak için bana sırayla, her seferinde en fazla 3 kısa soru sor: fontlar ve kalınlıkları, ` +
      `renkler, logo dosyası, anlatım tonu ve örnek cümleler, hedef kitle, yasaklar/kurallar (mevzuat), görsel tarz ve ilham. ` +
      `Tahmin etme; cevaplarımı hemen hafızaya kaydet.`,
      `Yeni marka: ${ad} — eksik bilgileri birlikte tamamlayalım.`);
  }
}

// ------------------------------------------------------------------ onay penceresi
function onayHtml2() {
  const o = S.onay;
  return `<div class="perde" data-eylem="onayHayir"><div class="onay-pencere" data-eylem="yut">
    <h2>${esc(o.baslik)}</h2><p>${o.metin}</p>
    <div class="onay-alt"><button class="ikincil-dugme" data-eylem="onayHayir">Vazgeç</button>
      <button class="ana-dugme kucuk ${o.tehlike ? "tehlike" : ""}" data-eylem="onayEvet">${esc(o.dugme)}</button></div>
  </div></div>`;
}

async function markaSil(kod) {
  const m = markaBul(kod);
  try { await invoke("fabrika", { args: ["sil", kod] }); }
  catch (e) { S.onay = { baslik: "Silinemedi", metin: esc(String(e)), dugme: "Tamam", evet: () => { } }; return ciz(); }
  A.sira = (A.sira || []).filter((x) => x !== kod); ayarKaydet();
  delete S.kit[kod]; delete S.agac[kod];
  await markalariYukle();
  S.silinenler = null;
  if (S.marka === kod) { S.marka = null; S.ekran = "acilis"; S.gir = true; }
  toast(`${m ? m.ad : kod} silindi · Ayarlar › Markalar'dan geri alabilirsin`);
  ciz();
  if (S.ayarlar && S.ayarBolum === "markalar") silinenleriYukle();
}
function markaSesleriHtml() {
  const satirlar = S.markalar.map((m) => {
    const kit = S.kit[m.kod];
    if (!kit) { kitAl(m.kod).then(() => S.ayarlar && ciz()); return ""; }
    const sp = kit.ses_profili || {}, an = sp.anlatici || {}, kr = sp.karakterler || [];
    const ad = (x) => esc(String(x.ses_adi || x.ad || "").split(/ [-–] /)[0]);
    if (!an.ses_adi && !kr.length) return `<div class="ses-satir"><b>${esc(kisaAd(m))}</b><span class="cok-soluk">ses profili yok — Claude ilk seslendirmede soracak</span></div>`;
    return `<div class="ses-satir"><b>${esc(kisaAd(m))}</b><span>${an.ses_adi ? `<span class="ses-cip">${ikon("ses", 12)} ${ad(an)} <small>anlatıcı</small></span>` : ""}${kr.map((x) => `<span class="ses-cip">${ad(x)}${x.rol ? ` <small>${esc(kisa(x.rol, 24))}</small>` : ""}</span>`).join("")}</span></div>`;
  }).join("");
  return `<div class="ses-liste">${satirlar || '<span class="donen"></span>'}</div>`;
}
async function anahtarlariYukle() {
  try { S.anahtarlar = JSON.parse(await invoke("anahtar", { islem: "durum" })); } catch { S.anahtarlar = { elevenlabs: { var: false }, elevenlabs_ses: { var: false }, pexels: { var: false }, pixabay: { var: false } }; }
  if (S.ayarlar) ciz();
}
async function silinenleriYukle() {
  try { S.silinenler = JSON.parse(await invoke("fabrika", { args: ["silinenler"] })); } catch { S.silinenler = []; }
  if (S.ayarlar) ciz();
}
function toast(metin) {
  const t = document.createElement("div");
  t.className = "toast"; t.textContent = metin;
  document.body.appendChild(t);
  setTimeout(() => t.classList.add("git"), 3200);
  setTimeout(() => t.remove(), 3700);
}

// ------------------------------------------------------------------ sürükle-bırak sıralama
let surukle = null, tikEngel = 0;
document.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  const el = e.target.closest("[data-surukle]");
  if (!el || e.target.closest(".kart-menu, .kucuk-dugme")) return;
  surukle = { el, y0: e.clientY, kayma: 0, basladi: false, liste: el.parentElement };
});
document.addEventListener("pointermove", (e) => {
  if (!surukle) return;
  const s = surukle;
  const dy = e.clientY - s.y0;
  if (!s.basladi) {
    if (Math.abs(dy) < 6) return;
    s.basladi = true; s.el.classList.add("surukleniyor"); s.liste.classList.add("siralaniyor");
  }
  s.el.style.transform = `translateY(${dy - s.kayma}px)`;
  const kardes = [...s.liste.children].filter((x) => x !== s.el && x.dataset.surukle);
  for (const k of kardes) {
    const r = k.getBoundingClientRect(), orta = r.top + r.height / 2;
    const benR = s.el.getBoundingClientRect(), benOrta = benR.top + benR.height / 2;
    const once = s.el.offsetTop;
    if (benOrta < orta && k.offsetTop < s.el.offsetTop && e.clientY < orta) { s.liste.insertBefore(s.el, k); }
    else if (benOrta > orta && k.offsetTop > s.el.offsetTop && e.clientY > orta) { s.liste.insertBefore(s.el, k.nextSibling); }
    else continue;
    s.kayma += s.el.offsetTop - once;
    s.el.style.transform = `translateY(${dy - s.kayma}px)`;
    break;
  }
});
document.addEventListener("pointerup", () => {
  if (!surukle) return;
  const s = surukle; surukle = null;
  if (!s.basladi) return;
  s.el.classList.remove("surukleniyor"); s.liste.classList.remove("siralaniyor"); s.el.style.transform = "";
  tikEngel = Date.now();
  A.sira = [...s.liste.children].map((x) => x.dataset.kod).filter(Boolean); ayarKaydet();
  S.markalar = markalariSirala(S.markalar);
  if (S.ekran === "calisma" || S.ayarlar) ciz();
});

// ------------------------------------------------------------------ gezinme ve eylemler
function git(kod, bolum) {
  S.ekran = "calisma"; S.marka = kod; S.bolum = bolum || "pano"; S.secili = null; S.gecmisAcik = false;
  gecis();
  setTimeout(() => $("#mesaj")?.focus(), 0);
}

async function istekGonder() {
  const t = $("#istek");
  const metin = (t?.value || "").trim();
  if (!metin) return;
  S.acilisDurum = '<span class="donen"></span> Anlıyorum…'; $(".durum-satir").innerHTML = S.acilisDurum;
  let r = null;
  try { r = JSON.parse(await invoke("fabrika", { args: ["istek", metin, "--json"] })); } catch (e) { S.acilisDurum = "Çözülemedi: " + esc(e); ciz(); return; }
  S.acilisDurum = "";
  if (!r.marka || !markaBul(r.marka)) { S.bekleyenIstek = { metin, bolum: r.bolum }; ciz(); $("#istek").value = metin; return; }
  git(r.marka, r.bolum || "pano");
  sohbetGonder(metin);
}

const EYLEM = {
  // kurulum
  kurulumIleri: () => { S.kurulumAdim++; if (S.kurulumAdim === 2 && S.claudeBulundu === undefined) claudeAra(); if (S.kurulumAdim === 3) rehberYukle(); ciz(); },
  kurulumGeri: () => { S.kurulumAdim = Math.max(0, S.kurulumAdim - 1); ciz(); },
  kurulumIsim: () => { const v = ($("#kurulumIsim")?.value || "").trim(); if (!v) { $("#kurulumIsim")?.classList.add("salla"); setTimeout(() => $("#kurulumIsim")?.classList.remove("salla"), 400); return; } A.isim = v; ayarKaydet(); EYLEM.kurulumIleri(); },
  kurulumBitir: () => { A.kurulum = true; A.rehberGoruldu = true; ayarKaydet(); S.ekran = "acilis"; gecis(); },
  kurulumTekrar: () => { S.ayarlar = false; S.ekran = "kurulum"; S.kurulumAdim = 0; gecis(); },
  // açılış
  markaAc: (d) => { if (Date.now() - tikEngel < 300) return; menuKapat(); git(d.kod, "pano"); },
  ornekIstek: (d) => { const t = $("#istek"); t.value = d.metin; istekGonder(); },
  istekGonder: () => istekGonder(),
  markaSecIstek: (d) => { const b = S.bekleyenIstek; S.bekleyenIstek = null; git(d.kod, b?.bolum || "pano"); if (b) sohbetGonder(b.metin); },
  markaMenu: (d, el) => {
    const m = markaBul(d.kod);
    if (acikMenu && acikMenu.capa === el) return menuKapat();
    menuAc(`<div class="menu" data-eylem="yut">
      <button class="menu-oge" data-eylem="markaAc" data-kod="${d.kod}">${ikon("pano", 16)}<span><b>Aç</b></span></button>
      <button class="menu-oge" data-eylem="klasorAc" data-yol="${esc(m.klasor)}">${ikon("klasor", 16)}<span><b>Klasörü aç</b></span></button>
      <div class="menu-ayrac"></div>
      <button class="menu-oge tehlike" data-eylem="markaSilSor" data-kod="${d.kod}">${ikon("cop", 16)}<span><b>Sil…</b></span></button></div>`, el, "alt");
  },
  markaSilSor: (d) => {
    menuKapat();
    const m = markaBul(d.kod);
    S.onay = { baslik: `${m ? m.ad : d.kod} silinsin mi?`, tehlike: true, dugme: "Sil",
      metin: `Marka klasörü kalıcı silinmez; <span class="mono">.silinenler/</span> klasörüne taşınır. Ayarlar › Markalar › Silinenler'den geri alabilirsin.`,
      evet: () => markaSil(d.kod) };
    ciz();
  },
  markaGeriAl: async (d) => {
    try { await invoke("fabrika", { args: ["geri-al", d.klasor] }); } catch (e) { toast("Geri alınamadı: " + e); return; }
    await markalariYukle(); S.silinenler = null; toast("Marka geri alındı"); ciz(); silinenleriYukle();
  },
  onayEvet: () => { const o = S.onay; S.onay = null; ciz(); o && o.evet && o.evet(); },
  onayHayir: () => { S.onay = null; ciz(); },
  // model
  modelMenu: (d, el) => { if (acikMenu && acikMenu.capa === el) return menuKapat(); menuAc(modelMenuHtml(), el, "ust"); },
  modelSec: (d) => { A.model = d.model; A.saglayici = saglayiciBul(d.model); ayarKaydet(); menuKapat(); modelDugmeleriniYenile(); if (d.yerinde) ciz(); else toast(`Model: ${modelAdi(A.model)}`); },
  cabaSec: (d) => { A.caba = d.caba; ayarKaydet(); menuKapat(); modelDugmeleriniYenile(); if (d.yerinde) ciz(); else toast(`Çaba: ${cabaAdi(A.caba)}`); },
  // gezinme
  anaSayfa: () => { S.ekran = "acilis"; gecis(); },
  markaDegistir: (d) => { if (d.kod === S.marka) return; S.marka = d.kod; S.secili = null; S.gecmisAcik = false; gecis(); },
  bolum: (d) => {
    if (S.bolum === d.bolum) return;
    S.bolum = d.bolum; S.secili = null;
    document.querySelectorAll("[data-eylem='bolum']").forEach((b) => b.classList.toggle("aktif", b.dataset.bolum === d.bolum));
    sekmeCizgisi(true);
    const k = document.querySelector(".sohbet-bas small"); const m = markaBul(S.marka) || {};
    if (k) k.textContent = `${m.kisa_ad || m.ad || ""} · ${BOLUM_AD[S.bolum]}`;
    cizTuval(true);
    if (["pano", "video"].includes(S.bolum)) ilerlemeYokla(true);
  },
  // sohbet
  mesajGonder: () => {
    if (S.mesgul && S.ajanMarka === S.marka && S.ajanSohbet === aktifSohbet(S.marka)) return durdur();
    const t = $("#mesaj"); const v = t.value; t.value = ""; t.style.height = ""; sohbetGonder(v);
  },
  oneri: (d) => sohbetGonder(d.metin),
  projeSec: (d) => { S.videoSec[S.marka] = d.ad; cizTuval(); },
  revizyon: (d) => { const t = $("#mesaj"); if (!t) return; t.value = `«${d.ad}» kurgusunda şunu değiştir: `; t.focus(); t.setSelectionRange(t.value.length, t.value.length); },
  karsilastir: (d) => karsilastirYap(d.yol),
  modDegis: () => { A.uretimModu = A.uretimModu === "tam" ? "yari" : "tam"; ayarKaydet(); const b = document.querySelector(".mod-dugme"); if (b) b.outerHTML = calismaModDugme(); toast(A.uretimModu === "tam" ? "Tam otomatik: Claude yalnız müziği sorar, sonuna kadar gider." : "Yarı otomatik: Claude her aşamada durur, onayını bekler."); },
  uretimOnay: async (d) => {
    const kod = S.marka;
    if (S.mesgul) { toast("Onay için açık ajan turunun bitmesini bekle."); return; }
    try {
      await invoke("fabrika", { args: ["uretim", "onay", d.id, d.asama, "onay", "--not", d.not || ""] });
    } catch (e) {
      toast("Onay kaydedilemedi. " + kisa(String(e), 120), "hata");
      return;
    }
    uretimYukle(kod, true);
    if (S.marka === kod && d.asama !== "teslim") sohbetGonder(d.mesaj || `✓ «${d.baslik}» aşamasını onaylıyorum, devam et.`);
  },
  uretimRevize: (d) => { const t = $("#mesaj"); if (!t) return; t.value = `Revize («${d.baslik}» aşaması): `; t.focus(); t.setSelectionRange(t.value.length, t.value.length); S.revizeBekleyen = { id: d.id, asama: d.asama }; },
  otopilotKur: async () => {
    const kod = S.marka, gun = (document.getElementById("oto-gun") || {}).value || "pzt", saat = (document.getElementById("oto-saat") || {}).value || "09:00";
    try { await invoke("fabrika", { args: ["uretim", "otopilot", kod, "--gun", gun, "--saat", saat] }); toast("Haftalık otomatik üretim kuruldu"); }
    catch (e) { toast("Kurulamadı: " + e, "hata"); }
    uretimYukle(kod, true);
  },
  otopilotSil: async () => {
    const kod = S.marka;
    try { await invoke("fabrika", { args: ["uretim", "otopilot", kod, "--sil"] }); toast("Haftalık otomatik üretim kapatıldı"); }
    catch (e) { toast("Kapatılamadı: " + e, "hata"); }
    uretimYukle(kod, true);
  },
  uretimBaslat: () => sohbetGonder(`${(markaBul(S.marka) || {}).ad || S.marka} için araştırmadan teslime uçtan uca içerik üret (uretim skill'i): araştır, en verimli konuyu ve türü (video ya da animasyon) seç, müziği bana sor, üret, kalite kapısından geçir.`),
  hazirlikAc: () => { S.hazirlikAcik = !S.hazirlikAcik; cizTuval(); },
  karsiKapat: (d) => { delete S.karsi[d.yol]; cizTuval(); },
  kaliteDenetle: async (d) => {
    if (S.kaliteSurer) return;
    const kod = S.marka;
    S.kaliteSurer = d.yol; cizTuval();
    try { await invoke("fabrika", { args: ["kalite", d.yol, "--marka", kod] }); }
    catch (e) { toast("Kalite denetimi çalışmadı: " + kisa(String(e), 120)); }
    S.kaliteSurer = null;
    await videoYukle(kod, true);
  },
  yeniSohbet: () => {
    S.taslak[S.marka] = { id: yeniId(), baslik: "", z: Date.now(), oturum: null, mesajlar: [] };
    S.aktif[S.marka] = S.taslak[S.marka].id; S.gecmisAcik = false;
    sohbetKaydet(S.marka);
    cizSohbet(true);
    const k = $("#mesajlar"); k && k.classList.add("gir-kucuk");
    $("#mesaj")?.focus();
  },
  gecmisAc: () => { S.gecmisAcik = !S.gecmisAcik; S.silOnay = null; document.querySelector("[data-eylem='gecmisAc']")?.classList.toggle("aktif", S.gecmisAcik); cizSohbet(true); },
  gecmisKapat: () => { S.gecmisAcik = false; document.querySelector("[data-eylem='gecmisAc']")?.classList.remove("aktif"); cizSohbet(true); },
  sohbetAc: (d) => {
    const s = sohbetler(S.marka).find((x) => x.id === d.id);
    if (!s) return;
    S.aktif[S.marka] = s.id; S.gecmisAcik = false; S.silOnay = null;
    sohbetKaydet(S.marka);
    document.querySelector("[data-eylem='gecmisAc']")?.classList.remove("aktif");
    cizSohbet(true);
  },
  sohbetSil: (d) => {
    if (S.silOnay !== d.id) { S.silOnay = d.id; return cizSohbet(true); }
    const l = sohbetler(S.marka), i = l.findIndex((x) => x.id === d.id);
    if (i >= 0) { if (S.ajanSohbet === l[i] && S.mesgul) durdur(); l.splice(i, 1); }
    if (S.aktif[S.marka] === d.id) { delete S.aktif[S.marka]; localStorage.setItem("vf.aktif." + S.marka, "taslak"); S.aktif[S.marka] = undefined; }
    S.silOnay = null; sohbetKaydet(S.marka); cizSohbet(true);
  },
  klasorAc: (d) => invoke("dosya_ac", { yol: d.yol }),
  dosyaAc: (d) => invoke("dosya_ac", { yol: d.yol }),
  dosyaGoster: (d) => invoke("dosya_ac", { yol: d.yol, goster: true }),
  link: (d, el, e) => { e.preventDefault(); invoke("dosya_ac", { yol: el.getAttribute("href") }); },
  dugum: (d) => {
    if (d.cocuk === "1") { if (S.acik.has(d.anahtar)) S.acik.delete(d.anahtar); else S.acik.add(d.anahtar); }
    if (d.yol) S.secili = d.yol;
    cizTuval();
  },
  agacYenile: () => { delete S.agac[S.marka]; Object.keys(S.metin).forEach((k) => k.startsWith(S.marka + "::") && delete S.metin[k]); cizTuval(); },
  // ayarlar
  ayarlarAc: (d) => { menuKapat(); S.ayarlar = true; if (d && d.bolum) S.ayarBolum = d.bolum; if (S.ayarBolum === "markalar") silinenleriYukle(); if (S.ayarBolum === "baglanti") anahtarlariYukle(); if (!S.claudeBulundu) claudeAra(); ciz(); },
  ayarlarKapat: () => { S.ayarlar = false; if (S.rehberIlk) { S.rehberIlk = false; A.rehberGoruldu = true; ayarKaydet(); } ciz(); },
  ayarBolum: (d) => { if (d.bolum === "rehber") rehberYukle(); S.ayarBolum = d.bolum; S.anahtarMesaj = ""; if (d.bolum === "markalar") { S.silinenler = null; silinenleriYukle(); } if (d.bolum === "baglanti") anahtarlariYukle(); ciz(); },
  anahtarKaydet: async (d) => {
    const g = document.getElementById(d.alan);
    const v = g ? g.value.trim() : "";
    const gizli = d.ad !== "elevenlabs_ses";
    if (!v) { toast(gizli ? "Önce anahtarı yapıştır" : "Ses kimliği boş"); return; }
    try {
      await invoke("anahtar", { islem: "kaydet", ad: d.ad, deger: v });
      if (g) g.value = gizli ? "" : v;
      S.anahtarMesaj = gizli ? "Kaydedildi. Bağlantı sınanıyor…" : "Ses kaydedildi.";
      await anahtarlariYukle();
      if (gizli) EYLEM.anahtarSina({ ad: d.ad });
    } catch (e) { toast("Kaydedilemedi: " + e); }
  },
  anahtarSina: async (d) => {
    S.anahtarMesaj = "Sınanıyor…"; ciz();
    try { const r = JSON.parse(await invoke("anahtar", { islem: "sina", ad: d.ad })); S.anahtarMesaj = (r.ok ? "✓ " : "✗ ") + r.mesaj; }
    catch (e) { S.anahtarMesaj = "✗ " + e; }
    ciz();
  },
  anahtarSil: async (d) => {
    if (!confirm(({ elevenlabs: "ElevenLabs", pexels: "Pexels", pixabay: "Pixabay" }[d.ad] || d.ad) + " anahtarı bu bilgisayardan silinsin mi?")) return;
    try { await invoke("anahtar", { islem: "sil", ad: d.ad }); S.anahtarMesaj = "Silindi."; await anahtarlariYukle(); } catch (e) { toast("Silinemedi: " + e); }
  },
  yetkiDegis: () => { A.yetki = A.yetki === "genis" ? "okuma" : "genis"; ayarKaydet(); ciz(); },
  yetkiSec: (d) => { A.yetki = d.yetki; A.yetkiSecildi = true; ayarKaydet(); ciz(); },
  animasyonDegis: () => { A.animasyon = !A.animasyon; ayarKaydet(); ciz(); },
  // sihirbaz
  sihirbazAc: () => { menuKapat(); S.ayarlar = false; S.sihirbaz = { adim: 0, veri: { renk_ana: "#6540a5", renk_ikincil: "#cfa54e", renk_ana_yok: true, renk_ikincil_yok: true, tonlar: [], claude_sorsun: true } }; ciz(); setTimeout(() => document.querySelector("[data-alan='ad']")?.focus(), 30); },
  sihirbazKapat: () => { if (S.sihirbaz?.calisiyor) return; S.sihirbaz = null; ciz(); },
  sihirbazIleri: () => {
    const z = S.sihirbaz;
    if (z.adim === 0 && !(z.veri.ad || "").trim()) { const i = document.querySelector("[data-alan='ad']"); i?.classList.add("salla"); i?.focus(); setTimeout(() => i?.classList.remove("salla"), 400); return; }
    z.adim = Math.min(3, z.adim + 1); z.hata = ""; ciz();
  },
  sihirbazGeri: () => { S.sihirbaz.adim = Math.max(0, S.sihirbaz.adim - 1); ciz(); },
  sihirbazSec: (d) => { const v = S.sihirbaz.veri; v[d.ad] = v[d.ad] === d.deger && d.ad !== "hitap" ? "" : d.deger; ciz(); },
  sihirbazTon: (d) => { const l = S.sihirbaz.veri.tonlar; const i = l.indexOf(d.deger); if (i >= 0) l.splice(i, 1); else l.push(d.deger); ciz(); },
  sihirbazBitir: () => sihirbazBitir(),
  yut: () => { },
};

async function claudeAra() {
  try { S.claudeBulundu = (await invoke("claude_bul")) || null; } catch { S.claudeBulundu = null; }
  if (S.ekran === "kurulum" || S.ayarlar) ciz();
}

document.addEventListener("click", (e) => {
  if (Date.now() - tikEngel < 350) { e.stopPropagation(); return; }  // sürükle-bırakın sonundaki tık
  if (acikMenu && !acikMenu.el.contains(e.target) && !acikMenu.capa.contains(e.target)) menuKapat();
  const el = e.target.closest("[data-eylem]");
  if (!el) return;
  if (el.tagName === "A") e.preventDefault();
  const f = EYLEM[el.dataset.eylem];
  if (f) f(el.dataset, el, e);
});
document.addEventListener("change", (e) => {
  const el = e.target.closest && e.target.closest("[data-degis]");
  if (el && el.dataset.degis === "karsiSec") karsilastirYap(el.dataset.yol, el.value);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    if (e.target.id === "istek") { e.preventDefault(); istekGonder(); }
    else if (e.target.id === "mesaj") { e.preventDefault(); EYLEM.mesajGonder(); }
    else if (e.target.id === "medyaSorgu") { e.preventDefault(); EYLEM.medyaAra(); }
    else if (e.target.id === "kurulumIsim") { e.preventDefault(); EYLEM.kurulumIsim(); }
    else if (e.target.dataset && e.target.dataset.alan && S.sihirbaz) { e.preventDefault(); S.sihirbaz.adim === 3 ? sihirbazBitir() : EYLEM.sihirbazIleri(); }
  }
  if (e.key === "Escape") {
    if (acikMenu) return menuKapat();
    if (S.onay) { S.onay = null; return ciz(); }
    if (S.sihirbaz && !S.sihirbaz.calisiyor) { S.sihirbaz = null; return ciz(); }
    if (S.ayarlar) { S.ayarlar = false; return ciz(); }
    if (S.gecmisAcik) return EYLEM.gecmisKapat();
  }
});
document.addEventListener("input", (e) => {
  const t = e.target;
  if (t.tagName === "TEXTAREA") { t.style.height = "auto"; t.style.height = Math.min(t.scrollHeight, 220) + "px"; }
  if (t.dataset.ayar) { A[t.dataset.ayar] = t.value.trim(); ayarKaydet(); }
  if (t.dataset.alan && S.sihirbaz) {
    const v = S.sihirbaz.veri;
    v[t.dataset.alan] = t.type === "checkbox" ? t.checked : t.value;
    if (t.type === "color") { const s = t.parentElement.querySelector(".mono"); if (s) s.textContent = t.value; v[t.dataset.alan + "_yok"] = false; t.closest(".renk-alan")?.querySelector("[type=checkbox]") && (t.closest(".renk-alan").querySelector("[type=checkbox]").checked = false); t.parentElement.classList.remove("pasif"); }
    if (t.dataset.alan === "ad" && S.sihirbaz.adim === 0) { const k = document.querySelector(".kod-satir .mono"); if (k) k.textContent = kodUret(t.value) || "…"; }
  }
});
document.addEventListener("change", (e) => {
  const t = e.target;
  if (t.dataset.alan && S.sihirbaz && t.type === "checkbox") { S.sihirbaz.veri[t.dataset.alan] = t.checked; if (t.dataset.alan.endsWith("_yok")) ciz(); }
});
window.addEventListener("resize", () => sekmeCizgisi(false));

// ------------------------------------------------------------------ başlangıç
(async function baslat() {
  ayarKaydet();
  T.event.listen("ajan-olay", (e) => olayIsle(e.payload));
  if (!A.kurulum) { S.ekran = "kurulum"; S.kurulumAdim = 0; }
  await Promise.all([invoke("bilgi").then((b) => { S.bilgi = b; }).catch(() => { }), markalariYukle()]);
  ciz();
  console.log("Video Fabrika açılış:", S.bilgi && S.bilgi.acilis_ms, "ms");
})();
