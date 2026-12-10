// Video Fabrika paneli — masaüstü kabuğu (Tauri / Rust).
// Görevleri: pencereyi anında açmak, marka listesini doğrudan diskten okumak, marka hafızası komutlarını
// (fabrika/fabrika.py) çalıştırmak ve sohbetteki Claude ajanını (fabrika/ajan_kopru.py --stdio) yönetip olaylarını arayüze
// akıtmak.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::Serialize;
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Mutex, OnceLock};
use std::time::Instant;
use tauri::{AppHandle, Emitter, Manager, RunEvent, State};

#[cfg(windows)]
use std::os::windows::process::CommandExt;
#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

static BASLANGIC: OnceLock<Instant> = OnceLock::new();

struct Ajan {
    cocuk: Child,
    stdin: ChildStdin,
    kanal: String,
    nesil: u64,
}

struct Durum {
    kok: PathBuf,
    ajan: Mutex<Option<Ajan>>,
    nesil: AtomicU64,
}

/// Proje kökü: VF_KOK, yoksa exe'nin üst klasörlerinden fabrika/hafiza.py olan ilk klasör.
fn kok_bul() -> PathBuf {
    if let Ok(k) = std::env::var("VF_KOK") {
        return PathBuf::from(k);
    }
    if let Ok(exe) = std::env::current_exe() {
        for a in exe.ancestors() {
            if a.join("fabrika").join("hafiza.py").exists() {
                return a.to_path_buf();
            }
        }
    }
    std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."))
}

fn python() -> String {
    if let Ok(p) = std::env::var("VF_PYTHON") {
        return p;
    }
    #[cfg(windows)]
    if let Some(yerel) = std::env::var_os("LOCALAPPDATA") {
        let yol = PathBuf::from(yerel).join("Microsoft").join("WindowsApps").join("python3.12.exe");
        if yol.is_file() {
            return yol.to_string_lossy().into_owned();
        }
    }
    "python3.12".into()
}

/// Konsol penceresi açmayan alt süreç.
fn komut(program: &str) -> Command {
    let mut c = Command::new(program);
    #[cfg(windows)]
    c.creation_flags(CREATE_NO_WINDOW);
    c
}

fn oldur(c: &mut Child) {
    // Köprü kendi alt süreçlerini (claude.exe, MCP sunucusu) açar: ağacın tamamını kapat.
    #[cfg(windows)]
    {
        let _ = komut("taskkill").args(["/PID", &c.id().to_string(), "/T", "/F"]).output();
    }
    let _ = c.kill();
    let _ = c.wait();
}

#[derive(Serialize)]
struct Marka {
    kod: String,
    ad: String,
    kisa_ad: String,
    sehir: String,
    sektor: String,
    renk: String,
    ikincil: String,
    logo: Option<String>,
    /// Logo açık renkli (koyu zemin için): kitte koyu zeminde gösterilir.
    logo_koyu: bool,
    klasor: String,
}

/// Logo koyu zemin için mi: logolar.koyu_zemin varsa evet; yoksa logo paletinin ağırlıklı parlaklığına bak.
fn logo_koyu_mu(v: &serde_json::Value) -> bool {
    if v.pointer("/logolar/koyu_zemin").and_then(|x| x.as_str()).is_some() {
        return true;
    }
    let Some(palet) = v.pointer("/_oneriler/logo_paleti").and_then(|x| x.as_array()) else { return false };
    let (mut top, mut agirlik) = (0.0f64, 0.0f64);
    for r in palet {
        let (Some(hex), Some(w)) = (r.get(0).and_then(|x| x.as_str()), r.get(1).and_then(|x| x.as_f64())) else { continue };
        let h = hex.trim_start_matches('#');
        if h.len() != 6 || !h.bytes().all(|b| b.is_ascii_hexdigit()) {
            continue;
        }
        let c = |i: usize| u8::from_str_radix(&h[i..i + 2], 16).unwrap_or(0) as f64 / 255.0;
        top += w * (0.2126 * c(0) + 0.7152 * c(2) + 0.0722 * c(4));
        agirlik += w;
    }
    agirlik > 0.0 && top / agirlik > 0.6
}

/// Marka listesi doğrudan diskten (Python beklemeden, açılışta anında).
#[tauri::command]
fn markalar(d: State<Durum>) -> Vec<Marka> {
    let mut out = vec![];
    let Ok(rd) = std::fs::read_dir(&d.kok) else { return out };
    let mut dirs: Vec<_> = rd
        .flatten()
        .filter(|e| !e.file_name().to_string_lossy().starts_with('.') && e.path().join("marka.json").is_file())
        .collect();
    dirs.sort_by_key(|e| e.file_name());
    for e in dirs {
        let p = e.path();
        let v: serde_json::Value = std::fs::read_to_string(p.join("marka.json"))
            .ok()
            .and_then(|s| serde_json::from_str(&s).ok())
            .unwrap_or_default();
        let s = |k: &str| v.get(k).and_then(|x| x.as_str()).unwrap_or("").to_string();
        let renk = |k: &str, vars: &str| {
            v.pointer(k).and_then(serde_json::Value::as_str)
                .filter(|r| r.strip_prefix('#').is_some_and(|h| matches!(h.len(), 3 | 4 | 6 | 8) && h.bytes().all(|b| b.is_ascii_hexdigit())))
                .unwrap_or(vars).to_string()
        };
        let logo_koyu = logo_koyu_mu(&v);
        let logo = v
            .pointer("/logolar/koyu_zemin")
            .or_else(|| v.get("logo"))
            .and_then(|x| x.as_str())
            .map(|l| p.join(l))
            .filter(|x| x.exists())
            .map(|x| x.to_string_lossy().to_string());
        out.push(Marka {
            kod: e.file_name().to_string_lossy().to_string(),
            ad: s("ad"),
            kisa_ad: s("kisa_ad"),
            sehir: s("sehir"),
            sektor: s("sektor"),
            renk: renk("/renkler/ana", "#888888"),
            ikincil: renk("/renkler/ikincil", "#bbbbbb"),
            logo,
            logo_koyu,
            klasor: p.to_string_lossy().to_string(),
        });
    }
    out
}

fn kod_gecerli(kod: &str) -> bool {
    !kod.is_empty() && kod.len() <= 100
        && kod.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_' || b == b'-')
}

fn marka_kok(kok: &Path, kod: &str) -> Result<PathBuf, String> {
    if !kod_gecerli(kod) {
        return Err("Geçersiz marka kodu".into());
    }
    let kok = kok.canonicalize().map_err(|e| e.to_string())?;
    let beklenen = kok.join(kod);
    let gercek = beklenen.canonicalize().map_err(|_| "Marka klasörü bulunamadı".to_string())?;
    let m = gercek.join("marka.json");
    if gercek != beklenen || !m.is_file() || m.canonicalize().ok().as_ref() != Some(&m) {
        return Err("Geçersiz marka klasörü".into());
    }
    Ok(gercek)
}

fn yerel_mutlak(yol: &Path) -> bool {
    #[cfg(windows)]
    {
        use std::path::{Component, Prefix};
        yol.is_absolute() && matches!(yol.components().next(),
            Some(Component::Prefix(p)) if matches!(p.kind(), Prefix::Disk(_) | Prefix::VerbatimDisk(_)))
    }
    #[cfg(not(windows))]
    yol.is_absolute()
}

fn proje_dosyasi(kok: &Path, yol: &str, uzantilar: &[&str]) -> Result<String, String> {
    let yol = Path::new(yol);
    if !yerel_mutlak(yol) {
        return Err("Dosya yolu mutlak olmalı".into());
    }
    let gercek = yol.canonicalize().map_err(|_| "Dosya bulunamadı".to_string())?;
    let kok_gercek = kok.canonicalize().map_err(|e| e.to_string())?;
    let goreli = gercek.strip_prefix(&kok_gercek).map_err(|_| "Dosya proje dışında".to_string())?;
    let kod = goreli.components().next().and_then(|c| c.as_os_str().to_str()).unwrap_or("");
    let marka = marka_kok(kok, kod)?;
    let uzanti = gercek.extension().and_then(|u| u.to_str()).unwrap_or("").to_ascii_lowercase();
    if !gercek.is_file() || !gercek.starts_with(&marka) || !uzantilar.contains(&uzanti.as_str()) {
        return Err("Bu işlem için geçersiz dosya".into());
    }
    // FFmpeg ve Python'a uzun yol önekiyle dönüştürülmüş bir yol yerine doğrulanmış giriş yolunu ver.
    Ok(yol.to_string_lossy().into_owned())
}

#[tauri::command]
fn marka_json(d: State<Durum>, kod: String) -> Result<String, String> {
    std::fs::read_to_string(marka_kok(&d.kok, &kod)?.join("marka.json")).map_err(|e| e.to_string())
}

enum PanelIstek {
    Liste(&'static str),
    Marka(&'static str, String),
    Agac(String),
    Dugum(String, String),
    Istek(String),
    Dosya(&'static str, String),
    Kalite(String, Option<String>),
    Karsilastir(String, String),
    MarkaKur(String, String, String),
    MarkaGeriAl(String),
    Yukle(String, String, Vec<String>),
    Takvim(Option<String>, u16),
    Gorev(&'static str, String),
    GorevPlanla { marka: String, istem: String, zaman: String, baslik: Option<String>, tekrar: Option<String>, model: Option<String> },
    UretimOnay(String, String, String, String),
    Otopilot(String, Option<(String, String)>),
    Medya(&'static str, String, Option<String>),
    Hesap(&'static str, Option<String>),
    AjanGiris(String),
    Tarayici(Option<String>),
}

impl<'de> serde::Deserialize<'de> for PanelIstek {
    fn deserialize<D: serde::Deserializer<'de>>(de: D) -> Result<Self, D::Error> {
        let args = <Vec<String> as serde::Deserialize>::deserialize(de)?;
        Self::try_from(args).map_err(serde::de::Error::custom)
    }
}

impl TryFrom<Vec<String>> for PanelIstek {
    type Error = String;

    fn try_from(args: Vec<String>) -> Result<Self, Self::Error> {
        use PanelIstek::*;
        let a: Vec<_> = args.iter().map(String::as_str).collect();
        let hata = || "Panel işlemi ya da argümanları geçersiz".to_owned();
        let v = |s: &str| s.to_owned();
        let istek = match a.as_slice() {
            ["ajan-durum"] => Liste("ajan-durum"),
            ["silinenler"] => Liste("silinenler"),
            ["tarayici", "durum"] => Liste("tarayici"),
            ["hesap", "durum"] => Hesap("durum", None),
            ["hesap", "ekle"] => Hesap("ekle", None),
            ["hesap", ad @ ("sec" | "giris" | "sil"), id] if kod_gecerli(id) => {
                Hesap(match *ad { "sec" => "sec", "giris" => "giris", _ => "sil" }, Some(v(id)))
            }
            ["hesap", "otomatik", deger @ ("0" | "1")] => Hesap("otomatik", Some(v(deger))),
            ["ajan-giris", ad @ ("chatgpt" | "gemini")] => AjanGiris(v(ad)),
            ["tarayici", "ac"] => Tarayici(None),
            ["tarayici", "ac", url] => Tarayici(Some(v(url))),
            ["istek", metin, "--json"] => Istek(v(metin)),
            ["agac", kod, "--json"] => Agac(v(kod)),
            ["dugum", kod, yol] => Dugum(v(kod), v(yol)),
            ["videolar", kod] => Marka("videolar", v(kod)),
            ["analiz-pano", kod] => Marka("analiz-pano", v(kod)),
            ["animasyonlar", kod] => Marka("animasyonlar", v(kod)),
            ["tasarimlar", kod] => Marka("tasarimlar", v(kod)),
            ["site", kod] => Marka("site", v(kod)),
            ["site-sun", kod] => Marka("site-sun", v(kod)),
            ["site-durdur", kod] => Marka("site-durdur", v(kod)),
            ["sil", kod] => Marka("sil", v(kod)),
            ["kur", kod, ad, alanlar] => MarkaKur(v(kod), v(ad), v(alanlar)),
            ["geri-al", klasor] if kod_gecerli(klasor) => MarkaGeriAl(v(klasor)),
            ["sahneler", yol] => Dosya("sahneler", v(yol)),
            ["surumler", yol] => Dosya("surumler", v(yol)),
            ["kalite", yol] => Kalite(v(yol), None),
            ["kalite", yol, "--marka", kod] => Kalite(v(yol), Some(v(kod))),
            ["karsilastir", eski, yeni] => Karsilastir(v(eski), v(yeni)),
            ["yukle", kod, yollar @ .., "--bolum", bolum] if !yollar.is_empty() && yollar.len() <= 100 => {
                Yukle(v(kod), v(bolum), yollar.iter().map(|y| v(y)).collect())
            }
            ["takvim", "--gun", gun] => Takvim(None, gun.parse().map_err(|_| hata())?),
            ["takvim", "--marka", kod, "--gun", gun] => Takvim(Some(v(kod)), gun.parse().map_err(|_| hata())?),
            ["gorev-iptal", id] => Gorev("gorev-iptal", v(id)),
            ["gorev-sil", id] => Gorev("gorev-sil", v(id)),
            ["gorev-simdi", id] => Gorev("gorev-simdi", v(id)),
            ["gorev-planla", marka, istem, "--zaman", zaman, ek @ ..] => {
                if ek.len() % 2 != 0 { return Err(hata()); }
                let (mut baslik, mut tekrar, mut model) = (None, None, None);
                for c in ek.chunks_exact(2) {
                    match c {
                        ["--baslik", b] if baslik.is_none() => baslik = Some(v(b)),
                        ["--tekrar", t @ ("gunluk" | "haftalik")] if tekrar.is_none() => tekrar = Some(v(t)),
                        ["--model", m] if model.is_none() => model = Some(v(m)),
                        _ => return Err(hata()),
                    }
                }
                GorevPlanla { marka: v(marka), istem: v(istem), zaman: v(zaman), baslik, tekrar, model }
            }
            ["uretim", "durum", kod] => Marka("uretim-durum", v(kod)),
            ["uretim", "onay", id, asama, karar @ ("onay" | "revize"), "--not", not]
                if id.len() <= 240 && id.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_' || b == b'-') && kod_gecerli(asama) => UretimOnay(v(id), v(asama), v(karar), v(not)),
            ["uretim", "otopilot", kod, "--sil"] => Otopilot(v(kod), None),
            ["uretim", "otopilot", kod, "--gun", gun, "--saat", saat] => Otopilot(v(kod), Some((v(gun), v(saat)))),
            ["medya", "durum", kod] => Medya("durum", v(kod), None),
            ["medya", "dizinle", kod] => Medya("dizinle", v(kod), None),
            ["medya", "ara", kod, sorgu, "--n", "9", "--json"] => Medya("ara", v(kod), Some(v(sorgu))),
            _ => return Err(hata()),
        };
        Ok(istek)
    }
}

impl PanelIstek {
    fn komut(self, kok: &Path) -> Result<Vec<String>, String> {
        use PanelIstek::*;
        let marka = |k: &str| marka_kok(kok, k).map(|_| k.to_owned());
        let video = |y: &str| proje_dosyasi(kok, y, &["mp4", "mov", "m4v", "webm"]);
        let out = match self {
            Liste("tarayici") => vec!["tarayici".into(), "durum".into()],
            Liste(ad) => vec![ad.into()],
            Marka("uretim-durum", k) => vec!["uretim".into(), "durum".into(), marka(&k)?],
            Marka(ad, k) => vec![ad.into(), marka(&k)?],
            Agac(k) => vec!["agac".into(), "--json".into(), marka(&k)?],
            Dugum(k, yol) => vec!["dugum".into(), "--".into(), marka(&k)?, yol],
            Istek(metin) => vec!["istek".into(), "--json".into(), "--".into(), metin],
            Dosya("sahneler", yol) => vec!["sahneler".into(), proje_dosyasi(kok, &yol, &["json"])?],
            Dosya(ad, yol) => vec![ad.into(), video(&yol)?],
            Kalite(yol, k) => {
                let mut a = vec!["kalite".into(), proje_dosyasi(kok, &yol, &["mp4", "mov", "m4v", "webm", "pdf", "png", "jpg", "jpeg", "webp", "txt", "md", "srt"])?];
                if let Some(kod) = k {
                    let klasor = marka_kok(kok, &kod)?;
                    if !Path::new(&yol).canonicalize().is_ok_and(|p| p.starts_with(klasor)) {
                        return Err("Dosya seçili markaya ait değil".into());
                    }
                    a.extend(["--marka".into(), kod]);
                }
                a
            }
            Karsilastir(eski, yeni) => vec!["karsilastir".into(), video(&eski)?, video(&yeni)?],
            MarkaKur(kod, ad, alanlar) => {
                if !kod_gecerli(&kod) { return Err("Geçersiz marka kodu".into()); }
                vec!["kur".into(), "--".into(), kod, ad, alanlar]
            }
            MarkaGeriAl(klasor) => vec!["geri-al".into(), "--".into(), klasor],
            Yukle(kod, bolum, yollar) => {
                if yollar.iter().any(|y| !yerel_mutlak(Path::new(y)) || !Path::new(y).is_file()) {
                    return Err("Yükleme için geçerli yerel dosyalar seç".into());
                }
                let mut a = vec!["yukle".into(), format!("--bolum={bolum}"), "--".into(), marka(&kod)?];
                a.extend(yollar);
                a
            }
            Takvim(kod, gun) if (1..=365).contains(&gun) => {
                let mut a = vec!["takvim".into(), format!("--gun={gun}")];
                if let Some(k) = kod { a.push(format!("--marka={}", marka(&k)?)); }
                a
            }
            Takvim(..) => return Err("Takvim aralığı 1–365 gün olmalı".into()),
            Gorev(ad, id) => vec![ad.into(), "--".into(), id],
            GorevPlanla { marka: kod, istem, zaman, baslik, tekrar, model } => {
                let mut a = vec!["gorev-planla".into(), format!("--zaman={zaman}")];
                for (ad, deger) in [("baslik", baslik), ("tekrar", tekrar), ("model", model)] {
                    if let Some(d) = deger { a.push(format!("--{ad}={d}")); }
                }
                a.extend(["--".into(), marka(&kod)?, istem]);
                a
            }
            UretimOnay(id, asama, karar, not) => vec!["uretim".into(), format!("--not={not}"), "onay".into(), id, asama, karar],
            Otopilot(kod, ayar) => {
                let mut a = vec!["uretim".into(), "otopilot".into(), marka(&kod)?];
                if let Some((gun, saat)) = ayar {
                    a.extend([format!("--gun={gun}"), format!("--saat={saat}")]);
                } else { a.push("--sil".into()); }
                a
            }
            Medya(ad, kod, sorgu) => {
                let mut a = vec!["medya".into()];
                if let Some(s) = sorgu {
                    a.extend(["--n=9".into(), "--json".into(), "--".into(), ad.into(), marka(&kod)?, s]);
                } else {
                    a.extend([ad.into(), marka(&kod)?]);
                }
                a
            }
            Hesap(ad, d) => {
                let mut a = vec!["hesap".into(), ad.into()];
                a.extend(d);
                a
            }
            AjanGiris(ad) => vec!["ajan-giris".into(), ad],
            Tarayici(url) => {
                let mut a = vec!["tarayici".into(), "ac".into()];
                if let Some(yol) = url {
                    let url = web_url(&yol).ok_or("Geçersiz web adresi")?;
                    a.push(url);
                }
                a
            }
        };
        Ok(out)
    }
}

/// Yalnız panelin sunduğu işlemleri kabul eder. CLI komutları ve seçenekleri arka uçta oluşturulur.
#[tauri::command]
async fn fabrika(d: State<'_, Durum>, args: PanelIstek) -> Result<String, String> {
    let kok = d.kok.clone();
    tauri::async_runtime::spawn_blocking(move || {
        let args = args.komut(&kok)?;
        let o = komut(&python())
            .arg(kok.join("fabrika").join("fabrika.py"))
            .args(args)
            .current_dir(&kok)
            .env("PYTHONIOENCODING", "utf-8")
            .output()
            .map_err(|e| format!("Python çalışmadı: {e}"))?;
        if o.status.success() {
            Ok(String::from_utf8_lossy(&o.stdout).to_string())
        } else {
            Err(String::from_utf8_lossy(&o.stderr).trim().to_string())
        }
    })
    .await
    .map_err(|e| e.to_string())?
}

/// API anahtarları (fabrika/anahtar.py → Windows Kimlik Bilgisi Yöneticisi). Değer komut satırına değil standart
/// girişe yazılır; arayüze yalnız durum ("…son4") döner.
#[tauri::command]
async fn anahtar(d: State<'_, Durum>, islem: String, ad: Option<String>, deger: Option<String>) -> Result<String, String> {
    if !["durum", "kaydet", "sil", "sina"].contains(&islem.as_str()) {
        return Err("geçersiz işlem".into());
    }
    let kok = d.kok.clone();
    tauri::async_runtime::spawn_blocking(move || {
        let mut c = komut(&python());
        c.arg(kok.join("fabrika").join("anahtar.py")).arg(&islem);
        if let Some(a) = &ad {
            c.arg(a);
        }
        c.current_dir(&kok)
            .env("PYTHONIOENCODING", "utf-8")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        let mut p = c.spawn().map_err(|e| format!("python çalışmadı: {e}"))?;
        if let Some(mut g) = p.stdin.take() {
            if let Some(v) = &deger {
                g.write_all(v.as_bytes()).map_err(|e| e.to_string())?;
            }
        }
        let o = p.wait_with_output().map_err(|e| e.to_string())?;
        if o.status.success() {
            Ok(String::from_utf8_lossy(&o.stdout).trim().to_string())
        } else {
            Err(String::from_utf8_lossy(&o.stderr).trim().to_string())
        }
    })
    .await
    .map_err(|e| e.to_string())?
}

fn ajan_baslat(
    app: &AppHandle,
    kok: &Path,
    oturum: Option<String>,
    secim: &Secim,
    kanal: String,
    nesil: u64,
) -> Result<Ajan, String> {
    let mut c = komut(&python());
    c.arg(kok.join("fabrika").join("ajan_kopru.py"))
        .arg("--stdio")
        .current_dir(kok)
        .env("PYTHONIOENCODING", "utf-8")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped());
    c.stderr(Stdio::null());
    if let Some(o) = oturum.filter(|x| !x.is_empty()) {
        c.arg(format!("--oturum={o}"));
    }
    for (bayrak, deger) in [("--model", &secim.model), ("--caba", &secim.caba), ("--yetki", &secim.yetki), ("--kullanici", &secim.kullanici), ("--saglayici", &secim.saglayici)] {
        if let Some(d) = deger.as_ref().filter(|x| !x.is_empty()) {
            c.arg(format!("{bayrak}={d}"));
        }
    }
    let mut cocuk = c.spawn().map_err(|e| format!("ajan köprüsü açılamadı: {e}"))?;
    let stdin = cocuk.stdin.take().ok_or("stdin yok")?;
    let stdout = cocuk.stdout.take().ok_or("stdout yok")?;
    let app2 = app.clone();
    std::thread::spawn(move || {
        for satir in BufReader::new(stdout).lines().map_while(Result::ok) {
            let olay: serde_json::Value = serde_json::from_str(&satir)
                .unwrap_or_else(|_| serde_json::json!({"tur": "ham", "metin": satir}));
            let _ = app2.emit("ajan-olay", serde_json::json!({"nesil": nesil, "olay": olay}));
        }
        let _ = app2.emit("ajan-olay", serde_json::json!({"nesil": nesil, "olay": {"tur": "kapandi"}}));
    });
    Ok(Ajan { cocuk, stdin, kanal, nesil })
}

/// Sohbetten mesaj: aynı kanal (marka|model) için açık ajan varsa ona yazar, yoksa yenisini (oturumla) başlatır.
/// Dönen nesil numarası, arayüzün eski süreçlerin olaylarını ayıklaması içindir.
/// Sohbetin model seçimi: model (claude-opus-5-5 …), çaba (medium/high/xhigh), yetki (okuma/genis), kullanıcı adı.
#[derive(serde::Deserialize, Default)]
struct Secim {
    model: Option<String>,
    caba: Option<String>,
    yetki: Option<String>,
    kullanici: Option<String>,
    saglayici: Option<String>,
}

#[tauri::command]
fn ajan_gonder(
    app: AppHandle,
    d: State<Durum>,
    mesaj: String,
    kanal: String,
    oturum: Option<String>,
    secim: Option<Secim>,
) -> Result<u64, String> {
    let secim = secim.unwrap_or_default();
    let mut g = d.ajan.lock().map_err(|e| e.to_string())?;
    let canli = match g.as_mut() {
        Some(a) => a.kanal == kanal && matches!(a.cocuk.try_wait(), Ok(None)),
        None => false,
    };
    if !canli {
        if let Some(mut eski) = g.take() {
            oldur(&mut eski.cocuk);
        }
        let n = d.nesil.fetch_add(1, Ordering::SeqCst) + 1;
        *g = Some(ajan_baslat(&app, &d.kok, oturum, &secim, kanal, n)?);
    }
    let a = g.as_mut().ok_or("ajan yok")?;
    let satir = serde_json::json!({ "mesaj": mesaj }).to_string() + "\n";
    a.stdin
        .write_all(satir.as_bytes())
        .and_then(|_| a.stdin.flush())
        .map_err(|e| format!("ajana yazılamadı: {e}"))?;
    Ok(a.nesil)
}

/// Onay kartının yanıtı: açık ajanın köprüsüne {"onay": id, "karar": izin|hep|red, "not": …} satırı yazar.
#[tauri::command]
fn ajan_onay(d: State<Durum>, id: String, karar: String, not: Option<String>) -> Result<(), String> {
    let mut g = d.ajan.lock().map_err(|e| e.to_string())?;
    let a = g.as_mut().ok_or("açık ajan yok")?;
    let satir = serde_json::json!({ "onay": id, "karar": karar, "not": not.unwrap_or_default() }).to_string() + "
";
    a.stdin
        .write_all(satir.as_bytes())
        .and_then(|_| a.stdin.flush())
        .map_err(|e| format!("ajana yazılamadı: {e}"))
}

/// Ajanı durdur (konuşma oturum kimliğiyle sonra sürer).
#[tauri::command]
fn ajan_durdur(d: State<Durum>) {
    if let Ok(mut g) = d.ajan.lock() {
        if let Some(mut a) = g.take() {
            oldur(&mut a.cocuk);
        }
    }
}

fn web_url(yol: &str) -> Option<String> {
    let url = tauri::Url::parse(yol).ok()?;
    if matches!(url.scheme(), "http" | "https") && url.host().is_some()
        && url.username().is_empty() && url.password().is_none()
    {
        Some(url.to_string())
    } else {
        None
    }
}

/// Dosyayı varsayılan uygulamayla aç ya da klasörde göster.
#[tauri::command]
fn dosya_ac(app: AppHandle, d: State<Durum>, yol: String, goster: Option<bool>) -> Result<(), String> {
    let mut c = Command::new("explorer");
    if let Some(url) = web_url(&yol) {
        c.arg(url);
    } else {
        let path = Path::new(&yol);
        if !yerel_mutlak(path) {
            return Err("Dosya yolu mutlak olmalı".into());
        }
        let gercek = path.canonicalize().map_err(|_| "Dosya bulunamadı".to_string())?;
        let mut kokler = vec![d.kok.clone(), std::env::var("USERPROFILE").map(|h| PathBuf::from(h).join("Downloads")).unwrap_or_default()];
        kokler.extend([app.path().download_dir(), app.path().audio_dir()].into_iter().flatten());
        for m in markalar(d) {
            let Ok(s) = std::fs::read_to_string(Path::new(&m.klasor).join("marka.json")) else { continue };
            let Ok(v) = serde_json::from_str::<serde_json::Value>(&s) else { continue };
            if let Some(k) = v.pointer("/site_proje/klasor").and_then(|x| x.as_str()) {
                kokler.push(Path::new(&m.klasor).join(k));
            }
        }
        if !kokler.iter().filter_map(|k| k.canonicalize().ok()).any(|k| gercek.starts_with(k)) {
            return Err("Dosya izin verilen yerel klasörlerin dışında".into());
        }
        let uz = gercek.extension().and_then(|s| s.to_str()).unwrap_or("").to_ascii_lowercase();
        if !gercek.is_dir() && !matches!(uz.as_str(),
            "mp4" | "mov" | "m4v" | "webm" | "avi" | "mkv" | "wav" | "mp3" | "m4a" | "aac" | "ogg" | "flac" |
            "jpg" | "jpeg" | "png" | "webp" | "gif" | "svg" | "heic" | "pdf" | "txt" | "md" | "json" | "srt" |
            "vtt" | "csv" | "zip" | "ecproj" | "designcraft" | "factr" | "psd" | "ai" | "ttf" | "otf" | "woff" | "woff2" |
            "docx" | "xlsx" | "pptx" | "doc" | "xls" | "ppt" | "bmp" | "tif" | "tiff" | "mts" | "opus")
        {
            return Err("Bu dosya biçimi panelden açılamaz".into());
        }
        if goster.unwrap_or(false) {
            c.arg(format!("/select,{}", path.display()));
        } else {
            c.arg(path);
        }
    }
    c.spawn().map(|_| ()).map_err(|e| e.to_string())
}

/// Markanın en son render ilerlemesi (<marka>/kurgu/**/.ilerleme.json, son 10 dk içinde değişmiş olan).
#[tauri::command]
fn ilerleme(d: State<Durum>, kod: String) -> Option<String> {
    let marka = marka_kok(&d.kok, &kod).ok()?;
    fn ara(k: &Path, derinlik: u32, en: &mut Option<(std::time::SystemTime, PathBuf)>) {
        let Ok(rd) = std::fs::read_dir(k) else { return };
        for e in rd.flatten() {
            let p = e.path();
            if p.canonicalize().ok().as_ref() != Some(&p) {
                continue;
            }
            if p.is_dir() {
                if derinlik > 0 {
                    ara(&p, derinlik - 1, en);
                }
            } else if e.file_name() == ".ilerleme.json" {
                if let Ok(z) = e.metadata().and_then(|m| m.modified()) {
                    if en.as_ref().map_or(true, |(ez, _)| z > *ez) {
                        *en = Some((z, p));
                    }
                }
            }
        }
    }
    let mut en = None;
    let kurgu = marka.join("kurgu");
    if kurgu.canonicalize().ok().as_ref() != Some(&kurgu) {
        return None;
    }
    ara(&kurgu, 3, &mut en);
    let (z, p) = en?;
    if z.elapsed().map(|e| e.as_secs() > 600).unwrap_or(true) {
        return None;
    }
    std::fs::read_to_string(p).ok()
}

/// Claude Desktop'un paketlediği Claude Code (en yeni), yoksa PATH'teki `claude` (kurulum ekranı denetimi).
#[tauri::command]
fn claude_bul() -> Option<String> {
    let mut en: Option<(std::time::SystemTime, PathBuf)> = None;
    if let Ok(la) = std::env::var("LOCALAPPDATA") {
        let alt = |p: &Path| std::fs::read_dir(p).map(|r| r.flatten().map(|e| e.path()).collect::<Vec<_>>()).unwrap_or_default();
        for k in alt(&PathBuf::from(la).join("Claude-Data")) {
            if !k.file_name().map_or(false, |n| n.to_string_lossy().starts_with("claude_")) {
                continue;
            }
            for surum in alt(&k.join("claude-code")) {
                for h in alt(&surum) {
                    let exe = h.join("claude.exe");
                    if let Ok(z) = exe.metadata().and_then(|m| m.modified()) {
                        if en.as_ref().map_or(true, |(ez, _)| z > *ez) {
                            en = Some((z, exe));
                        }
                    }
                }
            }
        }
    }
    if let Some((_, p)) = en {
        return Some(p.to_string_lossy().to_string());
    }
    let o = komut("where").arg("claude").output().ok()?;
    String::from_utf8_lossy(&o.stdout).lines().next().map(|s| s.trim().to_string()).filter(|s| !s.is_empty())
}

#[derive(Serialize)]
struct Bilgi {
    kok: String,
    acilis_ms: u128,
    surum: String,
}

/// Açılış süresi (süreç başlangıcından arayüzün hazır olmasına) ve yollar.
#[tauri::command]
fn bilgi(d: State<Durum>) -> Bilgi {
    Bilgi {
        kok: d.kok.to_string_lossy().to_string(),
        acilis_ms: BASLANGIC.get().map(|t| t.elapsed().as_millis()).unwrap_or(0),
        surum: env!("CARGO_PKG_VERSION").into(),
    }
}

fn main() {
    BASLANGIC.get_or_init(Instant::now);
    let kok = kok_bul();
    let app = tauri::Builder::default()
        // Tek pencere: uygulama açıkken kısayola yeniden tıklanırsa yeni kopya açılmaz, açık pencere öne gelir.
        // (Bu eklenti ilk sırada kaydedilmeli.)
        .plugin(tauri_plugin_single_instance::init(|app, _args, _klasor| {
            if let Some(w) = app.get_webview_window("main") {
                let kucuk = w.is_minimized().unwrap_or(false);
                if kucuk {
                    let _ = w.unminimize();
                }
                let _ = w.show();
                let _ = w.set_focus();
                if kucuk {
                    // Simge durumundan dönüş birkaç kare sürer; odak isteği o sırada yok sayılır, kısa bir süre sonra yinele.
                    std::thread::spawn(move || {
                        std::thread::sleep(std::time::Duration::from_millis(200));
                        let _ = w.set_focus();
                    });
                }
            }
        }))
        .plugin(tauri_plugin_dialog::init())
        .manage(Durum { kok: kok.clone(), ajan: Mutex::new(None), nesil: AtomicU64::new(0) })
        .setup(move |app| {
            // Logolar, görseller, ilham dosyaları arayüzde gösterilebilsin (yalnız proje klasörü).
            let _ = app.asset_protocol_scope().allow_directory(&kok, true);
            // Üretim hattının müzik sorusu: seçenekler çoğunlukla İndirilenler / Müzik klasöründe; panelde dinlenebilsin.
            for d in [app.path().download_dir(), app.path().audio_dir()].into_iter().flatten() {
                let _ = app.asset_protocol_scope().allow_directory(&d, true);
            }
            // Pencere ekranın çalışma alanına sığmıyorsa (küçük/ölçekli ekran) tam ekran aç; alt kısım görev çubuğunda kalmasın.
            if let Some(w) = app.get_webview_window("main") {
                if let (Ok(Some(m)), Ok(boyut)) = (w.current_monitor(), w.outer_size()) {
                    let alan = m.work_area().size;
                    if boyut.width > alan.width || boyut.height > alan.height {
                        let _ = w.maximize();
                    }
                }
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            markalar, marka_json, fabrika, ajan_gonder, ajan_onay, ajan_durdur, dosya_ac, bilgi, ilerleme, claude_bul, anahtar
        ])
        .build(tauri::generate_context!())
        .expect("Video Fabrika başlatılamadı");
    app.run(|h, e| {
        if let RunEvent::Exit = e {
            if let Some(d) = h.try_state::<Durum>() {
                if let Ok(mut g) = d.ajan.lock() {
                    if let Some(mut a) = g.take() {
                        oldur(&mut a.cocuk);
                    }
                }
            }
        }
    });
}
