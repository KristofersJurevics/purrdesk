//! Daemon keşfi, kopuk süreç başlatma ve kabuk günlüğü (plan §4.2, K6).
use std::ffi::c_void;
use std::io::{Read, Seek, SeekFrom, Write};
use std::net::{SocketAddr, TcpStream};
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicU16, AtomicU32, Ordering};
use std::sync::{Mutex, OnceLock};
use std::time::{Duration, Instant};

use serde::{Deserialize, Serialize};

use crate::dil;

const DETACHED_PROCESS: u32 = 0x0000_0008;
const CREATE_NEW_PROCESS_GROUP: u32 = 0x0000_0200;
const CREATE_BREAKAWAY_FROM_JOB: u32 = 0x0100_0000;

/// Başlatma günlüğünde her denemenin başı; kuyruk yalnız son denemeden okunur.
const START_HEADER: &str = "=== masa başlatma";
/// Başlangıç günlüğü bundan büyükse yeni denemede sıfırlanır.
const START_LOG_MAX: u64 = 256 * 1024;
const TAIL_LINES: usize = 20;
const TAIL_LINE_CHARS: usize = 400;
const TAIL_READ_BYTES: u64 = 64 * 1024;
const READY_LIMIT: Duration = Duration::from_secs(30);

/// Bağlı daemon'un gerçek portu (daemon.json'dan, `/health` pid eşleşmesiyle doğrulanmış); 0 = henüz yok.
/// Port kullanıcı başına otomatik seçildiği için sabit sayı yerine her yer (kasa borusu, url/tarayıcı koruması) bunu okur.
static CURRENT_PORT: AtomicU16 = AtomicU16::new(0);

pub(crate) fn current_port() -> Option<u16> {
    Some(CURRENT_PORT.load(Ordering::Relaxed)).filter(|p| *p != 0)
}

/// Bağlı daemon'un pid'i (kilit + /health ile doğrulanmış kayıttan); 0 = henüz yok. Kasa borusunun sunucusu bu
/// süreç olmalı (aynı adlı boruyu önceden açan başka süreç sahte onay/doldurma yanıtı veremesin).
static CURRENT_PID: AtomicU32 = AtomicU32::new(0);

pub(crate) fn current_pid() -> Option<u32> {
    Some(CURRENT_PID.load(Ordering::Relaxed)).filter(|p| *p != 0)
}

pub(crate) struct Env {
    pub(crate) root: PathBuf,
    pub(crate) data: PathBuf,
    /// Ayardaki tercih edilen port; `None` = kullanıcı başına otomatik (daemon seçer, daemon.json'a yazar).
    pub(crate) port: Option<u16>,
    pub(crate) python: PathBuf,
}

#[derive(Serialize, Deserialize)]
pub(crate) struct DaemonInfo {
    pub(crate) port: u16,
    pub(crate) token: String,
    #[serde(skip)]
    pub(crate) pid: u32,
}

/// Arayüze giden başlatma hatası: Türkçe neden, başlangıç günlüğünün yolu ve son stderr satırları.
#[derive(Serialize, Debug, Clone, PartialEq)]
pub(crate) struct StartError {
    pub(crate) reason: String,
    pub(crate) log_path: Option<String>,
    pub(crate) tail: Vec<String>,
}

impl StartError {
    pub(crate) fn plain(reason: impl Into<String>) -> Self {
        Self { reason: reason.into(), log_path: None, tail: Vec::new() }
    }

    fn with_log(reason: impl Into<String>, e: &Env) -> Self {
        let path = start_log_path(e);
        Self { reason: reason.into(), tail: read_tail(&path), log_path: Some(path.display().to_string()) }
    }
}

/// Depo kökü: MASA_ROOT, yoksa exe'den ya da çalışma klasöründen yukarı `masa.toml` aranır.
fn find_root() -> Option<PathBuf> {
    if let Ok(r) = std::env::var("MASA_ROOT") {
        return Some(r.into());
    }
    [std::env::current_exe().ok(), std::env::current_dir().ok()]
        .into_iter()
        .flatten()
        .find_map(|p| p.ancestors().find(|d| d.join("masa.toml").is_file()).map(Path::to_path_buf))
}

/// masa.local.toml, masa.toml'u ezer (daemon ile aynı kural).
fn setting(root: &Path, sec: &str, key: &str) -> Option<toml::Value> {
    ["masa.local.toml", "masa.toml"].iter().find_map(|f| {
        let text = std::fs::read_to_string(root.join(f)).ok()?;
        text.parse::<toml::Table>().ok()?.get(sec)?.get(key).cloned()
    })
}

/// `daemon.port` değeri: yoksa ya da 0 ise `None` (kullanıcı başına otomatik); tamsayı değilse ya da 0..=65535
/// dışındaysa sessizce kırpılmaz, hata olur (daemon ile aynı kural: config.py `_port_pref`).
pub(crate) fn parse_port(raw: Option<&toml::Value>) -> Result<Option<u16>, String> {
    match raw {
        None | Some(toml::Value::Integer(0)) => Ok(None),
        Some(toml::Value::Integer(v)) => u16::try_from(*v)
            .map(Some)
            .map_err(|_| format!(
                "{}: {v} ({})",
                dil::pick(dil::is_english(), "masa.toml daemon.port geçersiz", "invalid masa.toml daemon.port"),
                dil::pick(dil::is_english(), "1-65535 ya da otomatik için 0 olmalı", "must be 1-65535, or 0 for automatic"),
            )),
        Some(other) => Err(format!(
            "{} (1-65535), {}: {}",
            dil::pick(dil::is_english(), "masa.toml daemon.port tamsayı olmalı", "masa.toml daemon.port must be an integer"),
            dil::pick(dil::is_english(), "gelen tür", "got type"),
            other.type_str(),
        )),
    }
}

static ENV: OnceLock<Result<Env, String>> = OnceLock::new();
static SHELL_LOG_LOCK: Mutex<()> = Mutex::new(());

pub(crate) fn env() -> Result<&'static Env, String> {
    ENV.get_or_init(|| {
        let root = find_root().ok_or("depo kökü bulunamadı (masa.toml yok; MASA_ROOT ayarla)")?;
        let data = root.join(
            setting(&root, "paths", "data_dir")
                .and_then(|v| v.as_str().map(String::from))
                .unwrap_or("data".into()),
        );
        let port = parse_port(setting(&root, "daemon", "port").as_ref())?;
        let python = std::env::var("MASA_PYTHONW")
            .map(PathBuf::from)
            .unwrap_or_else(|_| root.join(".venv/Scripts/pythonw.exe"));
        Ok(Env { root, data, port, python })
    })
    .as_ref()
    .map_err(Clone::clone)
}

/// Kabuk günlüğü üst sınırı (bayt); aşılınca `shell.log.1`e döndürülür.
const SHELL_LOG_MAX: u64 = 512 * 1024;
const SHELL_LOG_MAX_CHARS: usize = 1000;
const SECRET_KEYS: &[&str] = &[
    "password", "passwd", "pwd", "passcode", "passphrase", "parola", "şifre", "sifre", "secret",
    "secret_key", "client_secret", "token", "access_token", "refresh_token", "id_token", "api_key",
    "apikey", "api-key", "export_password", "new_password", "old_password", "authorization", "cookie",
    "set-cookie",
];

fn kirp_noktalama(s: &str) -> &str {
    s.trim_matches(|c: char| c.is_whitespace() || "\"'\\{}[](),;:".contains(c))
}

fn sir_anahtari(k: &str) -> bool {
    // Rust 'İ'.to_lowercase() = "i\u{307}"; birleşik noktayı sil ki ŞİFRE/SİFRE eşleşsin.
    let low = kirp_noktalama(k).to_lowercase().replace('\u{307}', "");
    !low.is_empty() && SECRET_KEYS.iter().any(|s| low.contains(s))
}

/// Yaygın token önekleri (ghp_, sk-, sk_live_, hf_, glpat- ...) içeren token'lar.
fn token_gizle(tok: &str) -> bool {
    const PREFIXES: &[&str] = &[
        "ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_", "sk-", "sk_live_", "rk_live_", "hf_",
        "glpat-", "xoxb-", "xoxp-", "AKIA", "AIza",
    ];
    for pat in PREFIXES {
        if let Some(idx) = tok.find(pat) {
            let before = tok[..idx].chars().last();
            let boundary = before.is_none_or(|c| !(c.is_ascii_alphanumeric() || c == '_'));
            let rest = &tok[idx + pat.len()..];
            let enough = rest
                .chars()
                .take_while(|c| c.is_ascii_alphanumeric() || *c == '_' || *c == '-')
                .count()
                >= 8;
            if boundary && enough {
                return true;
            }
        }
    }
    false
}

/// URL'de `://user:pass@host` userinfo'sunu ve `?query`/`%3Fquery`/`#fragment` kısmını temizler.
fn url_temizle(tok: &str) -> String {
    let Some(pos) = tok.find("://") else {
        return tok.to_string();
    };
    let scheme = &tok[..pos + 3];
    let rest = &tok[pos + 3..];
    let authority_end = rest.find(['/', '?', '#']).unwrap_or(rest.len());
    let authority = &rest[..authority_end];
    let cleaned_authority = if let Some(at) = authority.rfind('@') {
        format!("***@{}", &authority[at + 1..])
    } else {
        authority.to_string()
    };
    let combined = format!("{scheme}{cleaned_authority}{}", &rest[authority_end..]);
    let bytes = combined.as_bytes();
    let mut cut = combined.len();
    for (i, b) in bytes.iter().enumerate() {
        if *b == b'?' || *b == b'#' {
            cut = i;
            break;
        }
        if i + 2 < bytes.len() && bytes[i] == b'%' {
            let a = bytes[i + 1].to_ascii_lowercase();
            let c = bytes[i + 2].to_ascii_lowercase();
            if (a == b'3' && c == b'f') || (a == b'2' && c == b'3') {
                cut = i;
                break;
            }
        }
    }
    combined[..cut].to_string()
}

/// Digest başlığındaki tırnaklı değerin token'lar arasında açık kalıp kalmadığını izler.
fn digest_tirnak_guncelle(tok: &str, quote: &mut bool) {
    let mut kacis = false;
    for ch in tok.chars() {
        if *quote {
            if kacis {
                kacis = false;
            } else if ch == '\\' {
                kacis = true;
            } else if ch == '"' {
                *quote = false;
            }
        } else if ch == '"' {
            *quote = true;
        }
    }
}

/// Rust tarafı sır süzgeci: token/password=, Authorization/Bearer, çerez, PEM, token önekleri, URL userinfo ve
/// sorgu parametreleri maskelenir.
fn maske_metin(msg: &str) -> String {
    let mut out: Vec<String> = Vec::new();
    let mut mask_next = false;
    let mut digest_mode = false;
    let mut digest_param_seen = false;
    let mut digest_quote = false;
    let mut digest_value_bekliyor = false;
    let mut digest_esittir_bekliyor = false;
    let mut pem_mode = false;
    let mut pem_end = false;
    let tokens: Vec<&str> = msg.split_whitespace().collect();
    for (idx, raw) in tokens.iter().copied().enumerate() {
        let sonraki = tokens.get(idx + 1).copied();
        if pem_mode {
            if raw.contains("-----END") {
                pem_end = true;
            }
            if pem_end && raw.contains("KEY-----") {
                pem_mode = false;
                pem_end = false;
            }
            continue;
        }
        if raw.contains("-----BEGIN") {
            if !(raw.contains("-----END") && raw.contains("KEY-----")) {
                pem_mode = true;
                pem_end = false;
            }
            out.push("***".to_string());
            continue;
        }
        let tok_owned = url_temizle(raw);
        let tok = tok_owned.as_str();
        let low = tok.to_lowercase().replace('\u{307}', "");
        let trimmed = kirp_noktalama(tok).to_lowercase().replace('\u{307}', "");
        if mask_next {
            if matches!(trimmed.as_str(), "bearer" | "basic" | "token" | "digest" | "apikey" | "negotiate") {
                if trimmed == "digest" {
                    digest_mode = true;
                    digest_param_seen = false;
                    digest_quote = false;
                    digest_value_bekliyor = false;
                    digest_esittir_bekliyor = false;
                }
                out.push(tok.to_string());
                continue;
            }
            if digest_mode {
                if !digest_quote && tok.chars().all(|c| c == ',' || c == ';') {
                    out.push(tok.to_string());
                    continue;
                }
                let anahtar_esittir = sonraki.is_some_and(|n| n.starts_with('='));
                let devam = digest_quote
                    || digest_value_bekliyor
                    || digest_esittir_bekliyor
                    || tok.contains('=')
                    || anahtar_esittir;
                if devam {
                    let tirnak_icindeydi = digest_quote;
                    out.push("***".to_string());
                    digest_tirnak_guncelle(tok, &mut digest_quote);
                    if !tirnak_icindeydi {
                        if tok.contains('=') {
                            digest_param_seen = true;
                            digest_value_bekliyor = tok.ends_with('=');
                            digest_esittir_bekliyor = false;
                        } else if digest_esittir_bekliyor {
                            digest_param_seen = true;
                            digest_value_bekliyor = tok == "=" || tok.ends_with('=');
                            digest_esittir_bekliyor = false;
                        } else if anahtar_esittir {
                            digest_param_seen = true;
                            digest_esittir_bekliyor = true;
                        } else {
                            digest_value_bekliyor = false;
                        }
                    }
                    continue;
                }
                if digest_param_seen {
                    // Digest parametreleri bitti; sonraki başlığı/kelimeyi mask_next sızdırmasın.
                    digest_mode = false;
                    mask_next = false;
                } else {
                    // Şemasız tek Digest değeri (ör. `Authorization: Digest CustomDigest666`).
                    out.push("***".to_string());
                    digest_mode = false;
                    mask_next = false;
                    continue;
                }
            } else {
                let keep = tok.ends_with(';');
                out.push("***".to_string());
                mask_next = keep;
                continue;
            }
        }
        if matches!(trimmed.as_str(), "bearer" | "basic") {
            out.push(tok.to_string());
            mask_next = true;
            continue;
        }
        if token_gizle(tok) {
            out.push("***".to_string());
            continue;
        }
        let sep_at = tok.find(['=', ':']);
        if let Some(idx) = sep_at {
            let key = &tok[..idx];
            let rest = &tok[idx + 1..];
            if sir_anahtari(key) {
                let rest_trimmed = kirp_noktalama(rest).to_lowercase().replace('\u{307}', "");
                if rest.is_empty()
                    || rest_trimmed.is_empty()
                    || matches!(
                        rest_trimmed.as_str(),
                        "bearer" | "basic" | "token" | "digest" | "apikey" | "negotiate"
                    )
                {
                    out.push(tok.to_string());
                    mask_next = true;
                    if rest_trimmed == "digest" {
                        digest_mode = true;
                        digest_param_seen = false;
                        digest_quote = false;
                        digest_value_bekliyor = false;
                        digest_esittir_bekliyor = false;
                    }
                } else {
                    let sep = &tok[idx..=idx];
                    out.push(format!("{key}{sep}***"));
                }
                continue;
            }
        }
        // Anahtar önekli/JSON parçalı token (ör. `json={"token":` ya da `{"token":"abc"}`):
        // sır anahtarı adı geçiyorsa değeri (aynı token içindeyse) maskele, ayırıcıyla bitiyorsa sonraki token'ı maskele.
        if !low.is_empty() && sir_anahtari(tok) {
            if tok.ends_with(':') || tok.ends_with('=') {
                out.push(tok.to_string());
                mask_next = true;
            } else {
                out.push("***".to_string());
            }
            continue;
        }
        out.push(tok.to_string());
    }
    out.join(" ")
}

/// Günlük satırı: `epoch LEVEL mesaj` (önce sır/URL sorgusu maskelenir; tek satır, denetim karakterleri temiz,
/// uzunluk sınırlı).
fn format_log_line(t: u64, level: &str, msg: &str) -> String {
    let lvl = match level {
        "ERROR" | "WARNING" | "DEBUG" | "INFO" => level,
        _ => "INFO",
    };
    let masked = maske_metin(msg);
    let clean: String = masked
        .chars()
        .map(|c| if c == '\r' || c == '\n' || c == '\t' || c.is_control() { ' ' } else { c })
        .take(SHELL_LOG_MAX_CHARS)
        .collect();
    format!("{t} {lvl} {}", clean.trim_end())
}

/// Boyut sınırı aşıldıysa eski günlüğü `.1`e taşır (std ile basit rotasyon; eski `.1` ezilir).
fn rotate_if_needed(path: &Path, max_bytes: u64) {
    if max_bytes == 0 || !std::fs::metadata(path).is_ok_and(|m| m.len() > max_bytes) {
        return;
    }
    let name = path.file_name().and_then(|n| n.to_str()).unwrap_or("shell.log");
    let backup = path.with_file_name(format!("{name}.1"));
    let _ = std::fs::remove_file(&backup);
    let _ = std::fs::rename(path, &backup);
}

fn append_log_line(path: &Path, line: &str) {
    if let Some(dir) = path.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(path) {
        let _ = writeln!(f, "{line}");
    }
}

fn write_shell_line(path: &Path, level: &str, msg: &str) {
    rotate_if_needed(path, SHELL_LOG_MAX);
    let t = std::time::UNIX_EPOCH.elapsed().map(|d| d.as_secs()).unwrap_or(0);
    append_log_line(path, &format_log_line(t, level, msg));
}

fn log_seviye(level: &str, msg: &str) {
    if let Ok(e) = env() {
        let path = e.data.join("logs").join("shell.log");
        let _guard = SHELL_LOG_LOCK.lock().unwrap_or_else(|p| p.into_inner());
        write_shell_line(&path, level, msg);
    }
}

/// Panik kancası için bloklamayan günlük: `env()` çağırmaz (OnceLock re-entrancy deadlock yok), `try_lock` kullanır.
fn log_seviye_panik(level: &str, msg: &str) {
    if let Some(Ok(e)) = ENV.get() {
        if let Ok(_guard) = SHELL_LOG_LOCK.try_lock() {
            let path = e.data.join("logs").join("shell.log");
            write_shell_line(&path, level, msg);
        }
    }
}

/// Kabuk günlüğü: yalnız olay metni + seviye (token ve içerik asla).
pub(crate) fn log(msg: &str) {
    log_seviye("INFO", msg);
}

/// Hata/uyarı düzeyinde kabuk günlüğü.
pub(crate) fn log_hata(msg: &str) {
    log_seviye("WARNING", msg);
}

/// Panik mesajı ve konumunu shell.log'a yazar; önceki panik kancası da çalışmaya devam eder.
pub(crate) fn install_panic_hook() {
    static ONCE: std::sync::Once = std::sync::Once::new();
    ONCE.call_once(|| {
        let previous = std::panic::take_hook();
        std::panic::set_hook(Box::new(move |info| {
            let loc = info
                .location()
                .map(|l| format!("{}:{}", l.file(), l.line()))
                .unwrap_or_else(|| "bilinmiyor".to_string());
            let payload = info
                .payload()
                .downcast_ref::<&str>()
                .map(|s| (*s).to_string())
                .or_else(|| info.payload().downcast_ref::<String>().cloned())
                .unwrap_or_else(|| "panik mesajı yok".to_string());
            log_seviye_panik("ERROR", &format!("panic {loc}: {payload}"));
            previous(info);
        }));
    });
}

fn connect(port: u16) -> Option<TcpStream> {
    TcpStream::connect_timeout(&SocketAddr::from(([127, 0, 0, 1], port)), Duration::from_millis(500)).ok()
}

/// `GET /health` bir Masa daemon'undan yanıt veriyorsa o daemon'un pid'i.
fn health_pid(port: u16) -> Option<u32> {
    let mut s = connect(port)?;
    let _ = s.set_read_timeout(Some(Duration::from_secs(2)));
    // Tek yazma: `write!` isteği parça parça yollar; ilk parçada yanıtlayıp kapatan sunucuda bağlantı sıfırlanır.
    s.write_all(format!("GET /health HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n").as_bytes()).ok()?;
    let mut buf = String::new();
    let _ = (&s).take(8192).read_to_string(&mut buf);
    let v = serde_json::from_str::<serde_json::Value>(buf.split("\r\n\r\n").nth(1)?).ok()?;
    if v["ok"] != true || v.get("protocol_version").is_none() {
        return None;
    }
    v["pid"].as_u64().and_then(|p| u32::try_from(p).ok())
}

/// daemon.json'daki kayıt hazır mı: önce bu kurulumun kilidi (`daemon.lock`) gerçekten tutulmalı, sonra `/health`
/// aynı pid'i söylemeli. Kilit boşsa kayıt bayattır (daemon ölmüş): eski portu alan yerel süreç eski pid'i taklit
/// etse bile (sahte /health ya da pid yeniden kullanımı) token o porta asla verilmez. Pid eşleşmesi ayrıca bayat
/// dosyadaki portu sonradan alan başka kullanıcının daemon'unu ayırır.
fn ready(e: &Env) -> Option<DaemonInfo> {
    #[derive(Deserialize)]
    struct Recorded {
        port: u16,
        token: String,
        pid: Option<u32>,
    }
    if !daemon_lock_held(e) {
        return None;
    }
    let text = std::fs::read_to_string(e.data.join("runtime/daemon.json")).ok()?;
    let r: Recorded = serde_json::from_str(&text).ok()?;
    let pid = r.pid.filter(|p| *p != 0)?;
    (r.port != 0 && health_pid(r.port) == Some(pid)).then_some(DaemonInfo { port: r.port, token: r.token, pid })
}

#[repr(C)]
struct Overlapped {
    internal: usize,
    internal_high: usize,
    offset: u32,
    offset_high: u32,
    event: *mut c_void,
}

#[link(name = "kernel32")]
extern "system" {
    fn LockFileEx(file: *mut c_void, flags: u32, reserved: u32, low: u32, high: u32, ov: *mut Overlapped) -> i32;
    fn UnlockFileEx(file: *mut c_void, reserved: u32, low: u32, high: u32, ov: *mut Overlapped) -> i32;
}

/// Bu kurulumun daemon'u çalışıyor ya da açılıyor mu? Daemon süreç ömrü boyunca `runtime/daemon.lock`'un ilk baytını
/// kilitler (runtime.py `acquire_instance_lock`); kilit alınabiliyorsa hemen bırakılır ve "yok" denir. Port yerine
/// kilit: aynı porttaki başka kullanıcının daemon'u "bizimki" sanılmaz; süreç ölünce kilit kendiliğinden düşer.
fn daemon_lock_held(e: &Env) -> bool {
    use std::os::windows::io::AsRawHandle;
    let Ok(f) = std::fs::OpenOptions::new().read(true).write(true).open(e.data.join("runtime/daemon.lock")) else {
        return false;
    };
    let h = f.as_raw_handle();
    let mut ov = Overlapped { internal: 0, internal_high: 0, offset: 0, offset_high: 0, event: std::ptr::null_mut() };
    // SAFETY: tanıtıcı `f` yaşadıkça geçerli; OVERLAPPED yerel ve çağrı boyunca yaşıyor.
    // LOCKFILE_EXCLUSIVE_LOCK | LOCKFILE_FAIL_IMMEDIATELY: beklemez.
    unsafe {
        if LockFileEx(h, 0x2 | 0x1, 0, 1, 0, &mut ov) != 0 {
            UnlockFileEx(h, 0, 1, 0, &mut ov);
            false
        } else {
            true
        }
    }
}

pub(crate) fn start_log_path(e: &Env) -> PathBuf {
    e.data.join("logs").join("daemon-start.log")
}

/// Son denemenin (son başlık sonrası) son TAIL_LINES satırı; UTF-8 olmayan bayt kayıpsız değil ama güvenli çözülür.
fn tail_of(bytes: &[u8]) -> Vec<String> {
    let text = String::from_utf8_lossy(bytes);
    let last = text.rfind(START_HEADER).map_or(&text[..], |i| &text[i..]);
    let lines: Vec<String> = last
        .lines()
        .skip(usize::from(last.starts_with(START_HEADER)))
        .map(str::trim_end)
        .filter(|l| !l.is_empty())
        .map(|l| {
            if l.chars().count() > TAIL_LINE_CHARS {
                l.chars().take(TAIL_LINE_CHARS).chain(['…']).collect()
            } else {
                l.to_string()
            }
        })
        .collect();
    lines[lines.len().saturating_sub(TAIL_LINES)..].to_vec()
}

fn read_tail(path: &Path) -> Vec<String> {
    let Ok(mut f) = std::fs::File::open(path) else { return Vec::new() };
    let len = f.metadata().map(|m| m.len()).unwrap_or(0);
    if f.seek(SeekFrom::Start(len.saturating_sub(TAIL_READ_BYTES))).is_err() {
        return Vec::new();
    }
    let mut buf = Vec::new();
    let _ = f.read_to_end(&mut buf);
    tail_of(&buf)
}

/// Başlangıç günlüğünü açar (büyükse sıfırlar) ve deneme başlığını yazar; tanıtıcı daemon'un stdout/stderr'i olur.
fn open_start_log(e: &Env) -> std::io::Result<std::fs::File> {
    let path = start_log_path(e);
    std::fs::create_dir_all(path.parent().unwrap_or(&e.data))?;
    let big = std::fs::metadata(&path).is_ok_and(|m| m.len() > START_LOG_MAX);
    if big {
        std::fs::write(&path, b"")?;
    }
    let mut f = std::fs::OpenOptions::new().create(true).append(true).open(&path)?;
    let t = std::time::UNIX_EPOCH.elapsed().map(|d| d.as_secs()).unwrap_or(0);
    writeln!(f, "{START_HEADER} {t} ===")?;
    Ok(f)
}

/// Daemon `-I` (yalıtılmış kip) ile başlar: kullanıcının hiçbir PYTHON* değişkeni, kullanıcı site'ı ve çalışma klasörü
/// (gölge modül) daemon'u etkilemez; `-B` .pyc yazmaz, `-X utf8` UTF-8 kipi. Ortama HİÇBİR değişken eklenmez/silinmez:
/// daemon'un açtığı kullanıcı terminalleri kullanıcının ortamını aynen görür (PYTHONSAFEPATH/PYTHONPATH sızmaz).
/// daemon/src sys.path'e ortamla değil argümanla eklenir (src'deki bir sitecustomize.py da site aşamasında görülmez).
const DAEMON_BASLAT: &str =
    "import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); runpy.run_module('masa_daemon', run_name='__main__', alter_sys=True)";

/// Daemon komutu (saf: global ortamı okumaz). Çalışma klasörü kurulum kökü değil veri klasörü.
fn daemon_komutu(e: &Env) -> Command {
    let mut cmd = Command::new(&e.python);
    cmd.args(["-I", "-B", "-X", "utf8", "-c", DAEMON_BASLAT])
        .arg(e.root.join("daemon").join("src"))
        .arg("--root")
        .arg(&e.root)
        .arg("--managed")
        .current_dir(&e.data);
    cmd
}

fn spawn_daemon(e: &Env) -> Result<Child, StartError> {
    if !e.python.is_file() {
        return Err(StartError::plain(format!(
            "{}: {}. {}",
            dil::pick(dil::is_english(), "Python ortamı bulunamadı", "Python environment not found"),
            e.python.display(),
            dil::pick(
                dil::is_english(),
                "Purrdesk kurulumunu yeniden çalıştır (onarım) ya da MASA_PYTHONW ile yolu belirt.",
                "Re-run the Purrdesk installer (repair) or set the path with MASA_PYTHONW.",
            ),
        )));
    }
    let base = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP;
    let mut last = String::new();
    // Önce Job'dan kopuk (K6); Job izin vermiyorsa bayraksız geri düş.
    for flags in [base | CREATE_BREAKAWAY_FROM_JOB, base] {
        // stdout/stderr başlangıç günlüğüne: günlük kurulmadan önceki çökmeler (içe aktarma, bozuk TOML) kaybolmasın.
        let (out, err) = match open_start_log(e).and_then(|f| Ok((f.try_clone()?, f))) {
            Ok((o, r)) => (Stdio::from(o), Stdio::from(r)),
            Err(_) => (Stdio::null(), Stdio::null()),
        };
        let _ = std::fs::create_dir_all(&e.data);
        match daemon_komutu(e)
            .creation_flags(flags)
            .stdin(Stdio::null())
            .stdout(out)
            .stderr(err)
            .spawn()
        {
            Ok(c) => {
                log(&format!("daemon başlatıldı pid={} bayrak={flags:#x}", c.id()));
                return Ok(c);
            }
            Err(err) => last = err.to_string(),
        }
    }
    Err(StartError::with_log(format!(
        "{}: {last}",
        dil::pick(dil::is_english(), "Daemon başlatılamadı", "Could not start the daemon")
    ), e))
}

/// Erken çıkan daemon için okunur neden; stderr kuyruğundaki bilinen izlere bakar.
fn exit_reason(code: Option<i32>, tail: &[String]) -> String {
    let has = |s: &str| tail.iter().any(|l| l.contains(s));
    let en = dil::is_english();
    let code = code.map_or(dil::pick(en, "bilinmiyor", "unknown").to_string(), |c| c.to_string());
    if code == "3" {
        dil::pick(
            en,
            "Eski bir Purrdesk süreci hâlâ çalışıyor (önceki sürümün daemon'u). Görev Yöneticisi'nden Purrdesk'e ait python süreçlerini kapatıp Purrdesk'i yeniden aç.",
            "An old Purrdesk process is still running (a previous version's daemon). Close Purrdesk's python processes in Task Manager, then open Purrdesk again.",
        ).to_string()
    } else if code == "2" {
        dil::pick(
            en,
            "Daemon için boş port bulunamadı: denenen portların hepsi başka programlarda. masa.local.toml içinde [daemon] port ile boş bir port verip yeniden dene.",
            "No free port found for the daemon: every port tried is in use by another program. Set a free port under [daemon] port in masa.local.toml and try again.",
        ).to_string()
    } else if has("ModuleNotFoundError") || has("ImportError") {
        format!("{}: {code}.", dil::pick(
            en,
            "Daemon açılamadı: Python paketi eksik ya da .venv bozuk (Purrdesk kurulumunu yeniden çalıştır: onarım). Çıkış kodu",
            "Could not start the daemon: a Python package is missing or .venv is broken (re-run the Purrdesk installer: repair). Exit code",
        ))
    } else if has("TOMLDecodeError") {
        format!("{}: {code}.", dil::pick(
            en,
            "Daemon açılamadı: ayar dosyası (masa.toml / masa.local.toml) okunamadı. Çıkış kodu",
            "Could not start the daemon: the config file (masa.toml / masa.local.toml) could not be read. Exit code",
        ))
    } else {
        format!("{} ({code}).", dil::pick(en, "Daemon açılırken kapandı (çıkış kodu", "The daemon closed while starting (exit code"))
    }
}

fn alive(child: &mut Option<Child>) -> bool {
    child.as_mut().is_some_and(|c| matches!(c.try_wait(), Ok(None)))
}

/// Çalışan daemon'u bulur; yoksa kopuk başlatır ve en çok `limit` bekler (ilk kurulumda .venv/antivirüs yavaşlığı).
/// Port kullanıcı başına daemon tarafından seçilir; kabuk portu yalnız daemon.json'dan öğrenir (pid eşleşmeli).
/// Bu kurulumun daemon'u (kilit) yaşadıkça beklenir; kilit boşsa ve çocuk yoksa başlatılır. Çocuk erken çıkarsa
/// beklemeden neden + stderr kuyruğu döner.
fn ensure_with(e: &Env, child: &mut Option<Child>, limit: Duration) -> Result<DaemonInfo, StartError> {
    if let Some(i) = ready(e) {
        return Ok(i);
    }
    if !alive(child) {
        *child = None;
        if !daemon_lock_held(e) {
            *child = Some(spawn_daemon(e).inspect_err(|m| log_hata(&m.reason))?);
        }
    }
    let start = Instant::now();
    while start.elapsed() < limit {
        if let Some(i) = ready(e) {
            return Ok(i);
        }
        let exited = child.as_mut().and_then(|c| c.try_wait().ok().flatten());
        if let Some(status) = exited {
            *child = None;
            let code = status.code();
            log_hata(&format!("daemon erken çıktı kod={code:?}"));
            if code == Some(0) {
                // 0: bu kurulumun daemon'u zaten çalışıyor/açılıyor (kilit onda) ya da daemon kendini kapattı
                // (sihirbaz sonrası yeniden başlatma). Kilit boşsa yeni ayarlarla başlat, değilse hazır olmasını bekle.
                std::thread::sleep(Duration::from_millis(300));
                if let Some(i) = ready(e) {
                    return Ok(i);
                }
                if !daemon_lock_held(e) {
                    *child = Some(spawn_daemon(e).inspect_err(|m| log_hata(&m.reason))?);
                }
                continue;
            }
            let mut err = StartError::with_log("", e);
            err.reason = exit_reason(code, &err.tail);
            return Err(err);
        }
        if child.is_none() && !daemon_lock_held(e) {
            // Kendini yeniden başlatan (sihirbaz sonrası) ya da çöken eski daemon kilidi bıraktı: yenisini başlat.
            *child = Some(spawn_daemon(e).inspect_err(|m| log_hata(&m.reason))?);
            continue;
        }
        std::thread::sleep(Duration::from_millis(150));
    }
    let msg = format!(
        "{} {} {}",
        dil::pick(dil::is_english(), "Daemon", "The daemon was not ready within"),
        limit.as_secs(),
        dil::pick(
            dil::is_english(),
            "sn içinde hazır olmadı. Tekrar deneyebilirsin; sürerse günlüğe bak.",
            "s. Try again; if it keeps happening, check the log.",
        ),
    );
    log_hata(&msg);
    Err(StartError::with_log(msg, e))
}

pub(crate) fn ensure_daemon() -> Result<DaemonInfo, StartError> {
    static LOCK: Mutex<Option<Child>> = Mutex::new(None);
    let mut child = LOCK.lock().unwrap_or_else(|p| p.into_inner());
    let e = env().map_err(StartError::plain)?;
    let info = ensure_with(e, &mut child, READY_LIMIT)?;
    CURRENT_PORT.store(info.port, Ordering::Relaxed);
    CURRENT_PID.store(info.pid, Ordering::Relaxed);
    Ok(info)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::{Read, Write};
    use std::net::TcpListener;

    #[test]
    fn parse_port_gecerli_ve_gecersiz_degerler() {
        assert_eq!(parse_port(None), Ok(None), "ayar yoksa kullanıcı başına otomatik");
        assert_eq!(parse_port(Some(&toml::Value::Integer(0))), Ok(None), "0 = otomatik");
        assert_eq!(parse_port(Some(&toml::Value::Integer(8771))), Ok(Some(8771)));
        assert_eq!(parse_port(Some(&toml::Value::Integer(65535))), Ok(Some(65535)));
        assert!(parse_port(Some(&toml::Value::Integer(-1))).is_err());
        assert!(parse_port(Some(&toml::Value::Integer(65536))).is_err());
        assert!(
            parse_port(Some(&toml::Value::Integer(8770 + 65536))).is_err(),
            "as u16 taşması ile 8770'e dönmemeli"
        );
        for bad in [
            toml::Value::String("8770".into()),
            toml::Value::Boolean(true),
            toml::Value::Float(8770.0),
        ] {
            let err = parse_port(Some(&bad)).unwrap_err();
            assert!(err.contains("tamsayı"), "beklenmeyen hata: {err}");
        }
    }

    #[test]
    fn parse_port_toml_metin_degerini_hata_verir() {
        let root = std::env::temp_dir().join(format!("masa_port_test_{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&root);
        std::fs::create_dir_all(&root).unwrap();
        std::fs::write(root.join("masa.toml"), "[daemon]\nport = \"8770\"\n").unwrap();
        let err = parse_port(setting(&root, "daemon", "port").as_ref()).unwrap_err();
        assert!(err.contains("tamsayı"), "sessizce 8770'e düşmemeli: {err}");
        let _ = std::fs::remove_dir_all(&root);
    }

    /// Sahte `/health`: her bağlantıya verilen gövdeyle yanıt verir (en çok `n` bağlantı).
    fn fake_health(body: &'static str, n: usize) -> (u16, std::thread::JoinHandle<()>) {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let handle = std::thread::spawn(move || {
            for _ in 0..n {
                if let Ok((mut stream, _)) = listener.accept() {
                    let mut req = [0u8; 1024];
                    let _ = stream.read(&mut req);
                    let resp = format!(
                        "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                        body.len()
                    );
                    let _ = stream.write_all(resp.as_bytes());
                    let _ = stream.flush();
                    let _ = stream.shutdown(std::net::Shutdown::Write);
                    let _ = stream.read(&mut req);
                }
            }
        });
        (port, handle)
    }

    #[test]
    fn test_health_pid_masa_yabanci_ve_kapali() {
        let (port, h) = fake_health(r#"{"ok":true,"protocol_version":1,"pid":4321}"#, 1);
        assert_eq!(health_pid(port), Some(4321));
        let _ = h.join();
        let (port, h) = fake_health("merhaba", 1);
        assert_eq!(health_pid(port), None, "Masa olmayan program");
        let _ = h.join();
        assert_eq!(health_pid(free_port()), None, "kapalı port");
    }

    #[test]
    fn test_bayat_daemon_json_baskasinin_daemonuna_token_vermez() {
        // Bayat kayıttaki portu başka kullanıcının Masa daemon'u almış: /health pid'i farklı -> hazır sayılmaz
        let (port, h) = fake_health(r#"{"ok":true,"protocol_version":1,"pid":4321}"#, 2);
        let e = fake_env("bayat", "@echo off\r\n", None);
        std::fs::create_dir_all(e.data.join("runtime")).unwrap();
        let json = |pid: u32| format!(r#"{{"port":{port},"pid":{pid},"token":"t"}}"#);
        let held = hold_lock(&e);
        std::fs::write(e.data.join("runtime/daemon.json"), json(99)).unwrap();
        assert!(ready(&e).is_none());
        std::fs::write(e.data.join("runtime/daemon.json"), json(4321)).unwrap();
        let info = ready(&e).expect("kilit tutuluyor ve pid eşleşince hazır");
        assert_eq!((info.port, info.token.as_str()), (port, "t"));
        drop(held);
        let _ = h.join();
        let _ = std::fs::remove_dir_all(&e.root);
    }

    #[test]
    fn test_kilit_bosken_sahte_health_eski_pidi_taklit_etse_de_token_vermez() {
        // Daemon ölmüş (kilit boş), daemon.json bayat. Yerel saldırgan eski portu alıp /health'te kayıttaki pid'i
        // döndürüyor (ya da pid yeniden kullanıldı): kayıt güvenilmez, token verilmez, health'e bağlanılmaz.
        let (port, h) = fake_health(r#"{"ok":true,"protocol_version":1,"pid":4321}"#, 1);
        let e = fake_env("sahte health", "@echo off\r\n", None);
        std::fs::create_dir_all(e.data.join("runtime")).unwrap();
        std::fs::write(e.data.join("runtime/daemon.json"), format!(r#"{{"port":{port},"pid":4321,"token":"t"}}"#))
            .unwrap();
        assert!(ready(&e).is_none(), "kilit dosyası yok");
        drop(hold_lock(&e));
        assert!(ready(&e).is_none(), "kilit dosyası var ama sahibi kapandı");
        // Sahte sunucu hiç istek almadı: kilit boşken /health'e bile gidilmez. Bağlantıyı kendimiz tüketip kapatırız.
        assert_eq!(health_pid(port), Some(4321));
        let _ = h.join();
        let _ = std::fs::remove_dir_all(&e.root);
    }

    /// Daemon'un tuttuğu kilidi taklit eder (ayrı tanıtıcı: kilitler tanıtıcı başınadır).
    fn hold_lock(e: &Env) -> std::fs::File {
        use std::os::windows::io::AsRawHandle;
        std::fs::create_dir_all(e.data.join("runtime")).unwrap();
        let f = std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(e.data.join("runtime/daemon.lock"))
            .unwrap();
        let mut ov = Overlapped { internal: 0, internal_high: 0, offset: 0, offset_high: 0, event: std::ptr::null_mut() };
        // SAFETY: tanıtıcı `f` yaşıyor, OVERLAPPED yerel.
        assert_ne!(unsafe { LockFileEx(f.as_raw_handle(), 0x3, 0, 1, 0, &mut ov) }, 0);
        f
    }

    #[test]
    fn test_kilit_yoklamasi() {
        let e = fake_env("kilit", "@echo off\r\n", None);
        assert!(!daemon_lock_held(&e), "dosya yok");
        let held = hold_lock(&e);
        assert!(daemon_lock_held(&e));
        assert!(daemon_lock_held(&e), "yoklama kilidi bozmaz");
        drop(held);
        assert!(!daemon_lock_held(&e), "sahip kapanınca kilit düşer");
        assert!(!daemon_lock_held(&e), "yoklama kilidi bırakır");
        let _ = std::fs::remove_dir_all(&e.root);
    }

    fn free_port() -> u16 {
        TcpListener::bind("127.0.0.1:0").unwrap().local_addr().unwrap().port()
    }

    /// Türkçe ve boşluklu geçici kök; sahte "python" bir .cmd betiği.
    fn fake_env(name: &str, script: &str, port: Option<u16>) -> Env {
        let root = std::env::temp_dir().join(format!("masa test Çalış ğüş {name} {}", std::process::id()));
        let _ = std::fs::remove_dir_all(&root);
        std::fs::create_dir_all(&root).unwrap();
        let python = root.join("sahte python.cmd");
        std::fs::write(&python, script).unwrap();
        Env { data: root.join("veri"), root, port, python }
    }

    #[test]
    fn test_tail_son_deneme_ve_utf8_olmayan_bayt() {
        let mut bytes = format!("{START_HEADER} 1 ===\neski hata\n").into_bytes();
        bytes.extend_from_slice(format!("{START_HEADER} 2 ===\nTraceback\n").as_bytes());
        bytes.extend_from_slice(b"bozuk \xff\xfe bayt\r\n\n");
        let tail = tail_of(&bytes);
        assert_eq!(tail.len(), 2);
        assert_eq!(tail[0], "Traceback");
        assert!(tail[1].starts_with("bozuk ") && tail[1].contains('\u{fffd}'));
    }

    #[test]
    fn test_tail_cok_uzun_kesilir() {
        let mut s = String::new();
        for i in 0..500 {
            s.push_str(&format!("satır {i}\n"));
        }
        s.push_str(&"ş".repeat(5000));
        let tail = tail_of(s.as_bytes());
        assert_eq!(tail.len(), TAIL_LINES);
        assert_eq!(tail[0], "satır 481");
        assert_eq!(tail.last().unwrap().chars().count(), TAIL_LINE_CHARS + 1);
    }

    #[test]
    fn test_exit_reason() {
        let imp = vec!["ModuleNotFoundError: No module named 'uvicorn'".to_string()];
        assert!(exit_reason(Some(1), &imp).contains("Python paketi eksik"));
        assert!(exit_reason(Some(1), &["tomllib.TOMLDecodeError: x".into()]).contains("ayar dosyası"));
        assert_eq!(exit_reason(None, &[]), "Daemon açılırken kapandı (çıkış kodu bilinmiyor).");
        assert!(exit_reason(Some(3), &[]).contains("Eski bir Purrdesk süreci"));
    }

    #[test]
    fn test_daemon_komutu_yalitilmis_ve_ortama_dokunmaz() {
        let e = Env {
            root: PathBuf::from(r"C:\Masa Kök"),
            data: PathBuf::from(r"C:\Masa Kök\data"),
            port: None,
            python: PathBuf::from(r"C:\py\pythonw.exe"),
        };
        let cmd = daemon_komutu(&e);
        assert_eq!(cmd.get_envs().count(), 0, "daemon ortamına değişken eklenmez/silinmez (terminallere sızmaz)");
        let args: Vec<String> = cmd.get_args().map(|a| a.to_string_lossy().into_owned()).collect();
        let src = e.root.join("daemon").join("src").to_string_lossy().into_owned();
        let root = e.root.to_string_lossy().into_owned();
        assert_eq!(
            args,
            ["-I", "-B", "-X", "utf8", "-c", DAEMON_BASLAT, src.as_str(), "--root", root.as_str(), "--managed"]
        );
        assert_eq!(cmd.get_current_dir(), Some(e.data.as_path()), "cwd kurulum kökü değil");
    }

    #[test]
    fn test_daemon_gercek_baslatmada_izole_ortam_ve_cwd() {
        // Global ortam değiştirilmez (paralel testlerle yarış yok); sahte python kendi gördüğünü yazar.
        let script = "@echo off\r\necho ARGS[%1] SAFE[%PYTHONSAFEPATH%] PP[%PYTHONPATH%] CWD[%CD%] 1>&2\r\nexit /b 1\r\n";
        let e = fake_env("izole", script, None);
        let err = ensure_with(&e, &mut None, Duration::from_secs(20)).err().unwrap();
        let satir = err.tail.iter().find(|l| l.contains("SAFE[")).cloned().unwrap_or_default();
        let _ = std::fs::remove_dir_all(&e.root);
        assert!(satir.contains("ARGS[-I]"), "{satir}");
        let ust = |ad: &str| std::env::var(ad).unwrap_or_default();
        assert!(satir.contains(&format!("SAFE[{}]", ust("PYTHONSAFEPATH"))), "PYTHONSAFEPATH eklenmemeli: {satir}");
        if std::env::var_os("PYTHONPATH").is_none() {
            assert!(satir.contains("PP[]"), "PYTHONPATH eklenmemeli: {satir}");
        }
        // cmd çıktısı OEM kod sayfasında: Türkçe harfler bozulur, yolun ASCII sonu karşılaştırılır
        assert!(satir.contains(&format!("izole {}\\veri]", std::process::id())), "{satir}");
    }

    #[test]
    fn test_python_yok() {
        let e = Env {
            root: std::env::temp_dir(),
            data: std::env::temp_dir(),
            port: None,
            python: std::env::temp_dir().join("olmayan klasör\\pythonw.exe"),
        };
        let err = ensure_with(&e, &mut None, Duration::from_secs(1)).err().unwrap();
        assert!(err.reason.starts_with("Python ortamı bulunamadı"), "{}", err.reason);
    }

    #[test]
    fn test_erken_cikis_stderr_kuyrugu() {
        let script = "@echo off\r\necho Traceback (most recent call last): 1>&2\r\necho ModuleNotFoundError: No module named 'fastapi' 1>&2\r\nexit /b 1\r\n";
        let e = fake_env("erken", script, None);
        let started = Instant::now();
        let err = ensure_with(&e, &mut None, Duration::from_secs(20)).err().unwrap();
        assert!(started.elapsed() < Duration::from_secs(10), "erken çıkış beklenmeden bildirilmeli");
        assert!(err.reason.contains("Python paketi eksik"), "{}", err.reason);
        assert!(err.reason.contains("Çıkış kodu 1"), "{}", err.reason);
        assert!(err.tail.iter().any(|l| l.contains("No module named 'fastapi'")), "{:?}", err.tail);
        let log = err.log_path.unwrap();
        assert!(log.contains("Çalış ğüş") && log.ends_with("daemon-start.log"));
        let _ = std::fs::remove_dir_all(&e.root);
    }

    #[test]
    fn test_kilit_tutulurken_ikinci_daemon_baslatilmaz_ve_beklenir() {
        // Bu kurulumun daemon'u açılıyor (kilit onda, daemon.json henüz yok): kabuk ikinci süreç başlatmaz, bekler.
        let script = "@echo off\r\necho baslatildi> \"%~dp0isaret.txt\"\r\n";
        let e = fake_env("yavas", script, None);
        let held = hold_lock(&e);
        let started = Instant::now();
        let err = ensure_with(&e, &mut None, Duration::from_secs(3)).err().unwrap();
        assert!(started.elapsed() >= Duration::from_secs(3));
        assert!(err.reason.contains("hazır olmadı"), "{}", err.reason);
        assert!(!e.root.join("isaret.txt").exists(), "kilit tutulurken daemon başlatılmamalı");
        drop(held);
        let _ = std::fs::remove_dir_all(&e.root);
    }

    #[test]
    fn test_bos_port_yok_cikis_kodu_2() {
        let script = "@echo off\r\necho HATA: 127.0.0.1 uzerinde bos port bulunamadi 1>&2\r\nexit /b 2\r\n";
        let e = fake_env("portyok", script, None);
        let started = Instant::now();
        let err = ensure_with(&e, &mut None, Duration::from_secs(20)).err().unwrap();
        assert!(started.elapsed() < Duration::from_secs(10));
        assert!(err.reason.contains("boş port bulunamadı"), "{}", err.reason);
        assert!(err.tail.iter().any(|l| l.contains("bos port")), "{:?}", err.tail);
        let _ = std::fs::remove_dir_all(&e.root);
    }

    #[test]
    fn test_format_log_line_seviye_ve_temizlik() {
        assert_eq!(format_log_line(1700000000, "WARNING", "a\nb\tc"), "1700000000 WARNING a b c");
        assert_eq!(format_log_line(1, "saçma", "x"), "1 INFO x");
        let uzun = "ş".repeat(SHELL_LOG_MAX_CHARS + 50);
        let line = format_log_line(2, "ERROR", &uzun);
        assert!(line.starts_with("2 ERROR "));
        assert_eq!(line.chars().count(), "2 ERROR ".len() + SHELL_LOG_MAX_CHARS);
    }

    #[test]
    fn test_maske_metin_sir_ve_url_sorgusu() {
        let raw = "password=hunter2 Authorization: Bearer TOK123 https://ornek.test/a?token=SECRET&x=1 \
                   {\"token\": \"JsonTok456\"} {'password': 'PyPass111'} Şifre: Turkce456 \
                   https://x.test/b%3Ftoken%3DENC999";
        let out = maske_metin(raw);
        for secret in ["hunter2", "TOK123", "SECRET", "JsonTok456", "PyPass111", "Turkce456", "ENC999"] {
            assert!(!out.contains(secret), "sızdı: {secret} -> {out}");
        }
        assert!(out.contains("https://ornek.test/a"), "{out}");
        assert!(out.contains("https://x.test/b"), "{out}");
        assert!(out.contains("***"), "{out}");
        // günlük satırında da maske + tek satır
        let line = format_log_line(5, "ERROR", "panic password=abc123\n\u{0007} devam");
        assert!(line.starts_with("5 ERROR panic password=***"));
        assert!(!line.contains("abc123") && !line.contains('\u{0007}'));
    }

    #[test]
    fn test_y2_turkce_buyuk_harf_json_auth_userinfo_pem_ve_token_onekleri() {
        let begin = ["-----BEGIN", " RSA ", "PRIVATE KEY-----"].concat();
        let end = ["-----END", " RSA ", "PRIVATE KEY-----"].concat();
        let ghp = ["ghp_", "RustGhp55"].concat();
        let sk = ["sk-", "proj-RustSk6"].concat();
        let live = ["sk_live_", "RustLive7"].concat();
        let hf = ["hf_", "RustHf88"].concat();
        let glpat = ["glpat-", "RustGlpat9"].concat();
        let url = ["https://alice:", "RustUrlPass777@x.test/p"].concat();
        let raw = format!(
            "{{\"Authorization\": \"Bearer RustQuotedBearer999\"}} \
             {{\"Authorization\": \"Basic RustQuotedBasic111\"}} \
             ŞİFRE=RustTrUpperI222 SİFRE=RustTrSI333 \
             {url} \
             {begin} MIIEowRustPem444 {end} {ghp} {sk} {live} {hf} {glpat}"
        );
        let out = maske_metin(&raw);
        for secret in [
            "RustQuotedBearer999", "RustQuotedBasic111", "RustTrUpperI222", "RustTrSI333",
            "RustUrlPass777", "MIIEowRustPem444", "RustGhp55", "RustSk6", "RustLive7", "RustHf88",
            "RustGlpat9",
        ] {
            assert!(!out.contains(secret), "sızdı: {secret} -> {out}");
        }
        assert!(out.contains("https://***@x.test/p"), "{out}");
        assert!(out.contains("***"), "{out}");
        assert!(!format_log_line(5, "ERROR", &raw).contains("RustQuotedBearer999"));
    }

    #[test]
    fn test_t3_rust_kompakt_json_auth_ve_onekli_pem_maskelenir() {
        let compact_bearer = ["{\"Authorization\":\"Bearer ", "RustCompactLeak123\"}"].concat();
        let compact_basic = ["{\"Authorization\":\"Basic ", "RustCompactBasic456\"}"].concat();
        let colon_bearer = ["Authorization:Bearer ", "RustNoSpaceAfterColon321"].concat();
        let pem = ["pem=-----BEGIN RSA ", "PRIVATE KEY----- ", "MIIEowRustPem444", " -----END RSA ", "PRIVATE KEY-----"].concat();
        let raw = format!("{compact_bearer} {compact_basic} {colon_bearer} {pem}");
        let out = maske_metin(&raw);
        for secret in [
            "RustCompactLeak123", "RustCompactBasic456", "RustNoSpaceAfterColon321", "MIIEowRustPem444",
        ] {
            assert!(!out.contains(secret), "sızdı: {secret} -> {out}");
        }
        assert!(!format_log_line(5, "ERROR", &raw).contains("RustCompactLeak123"));
        assert!(!format_log_line(5, "ERROR", &raw).contains("MIIEowRustPem444"));
    }

    #[test]
    fn test_t4_rust_digest_parametreleri_maskelenir() {
        let raw = "Authorization: Digest username=\"Mufasa\", response=\"RustDigestLeak555\"";
        let out = maske_metin(raw);
        assert!(!out.contains("Mufasa"), "sızdı: {out}");
        assert!(!out.contains("RustDigestLeak555"), "sızdı: {out}");
        assert!(out.contains("***"), "{out}");
        let line = format_log_line(5, "ERROR", raw);
        assert!(!line.contains("RustDigestLeak555"), "sızdı: {line}");
        assert!(!line.contains("Mufasa"), "sızdı: {line}");
    }

    #[test]
    fn test_t5_rust_digest_tirnakli_bosluklu_parametreler_maskelenir() {
        let raw = "Authorization: Digest realm=\"Test Realm\", username=\"Mufasa\", response=\"RustDigestLeak555\"";
        let out = maske_metin(raw);
        for secret in ["Mufasa", "RustDigestLeak555"] {
            assert!(!out.contains(secret), "sızdı: {secret} -> {out}");
        }
        assert!(out.contains("***"), "{out}");
        let raw2 = "Authorization: Digest username=\"Mu fasa\", response=\"RustDigestLeak555\"";
        let out2 = maske_metin(raw2);
        for secret in ["Mu fasa", "RustDigestLeak555"] {
            assert!(!out2.contains(secret), "sızdı: {secret} -> {out2}");
        }
        let line = format_log_line(5, "ERROR", raw);
        assert!(!line.contains("RustDigestLeak555"), "sızdı: {line}");
    }

    #[test]
    fn test_shell_log_rotasyonu_ve_seviyeli_satir() {
        let dir = std::env::temp_dir().join(format!("masa_shell_log_{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let path = dir.join("shell.log");
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(&path, b"eski icerik\n").unwrap();
        rotate_if_needed(&path, 4);
        assert!(dir.join("shell.log.1").is_file());
        assert!(!path.exists(), "boyut aşılınca eski dosya .1'e taşınır");
        // ilk .1 korunmaz, yeni rotasyon eskisini ezer
        append_log_line(&path, &format_log_line(10, "INFO", "yeni"));
        std::fs::write(&path, b"daha yeni\n").unwrap();
        rotate_if_needed(&path, 4);
        let yedek = std::fs::read_to_string(dir.join("shell.log.1")).unwrap();
        assert_eq!(yedek.trim(), "daha yeni");
        // sınır altındayken döndürmez
        std::fs::write(&path, b"kucuk\n").unwrap();
        rotate_if_needed(&path, 100);
        assert!(path.is_file() && std::fs::metadata(&path).unwrap().len() == 6);
        append_log_line(&path, &format_log_line(11, "ERROR", "hata"));
        let icerik = std::fs::read_to_string(&path).unwrap();
        assert!(icerik.contains("11 ERROR hata"));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn test_kendini_kapatan_daemon_kilit_bosken_yeniden_baslatilir() {
        // Çıkış 0 ve kilit boş (sihirbaz sonrası yeniden başlatma): yeni süreç başlatılır (sayaç 2'ye çıkar).
        let script = "@echo off\r\necho x>> \"%~dp0sayac.txt\"\r\nexit /b 0\r\n";
        let e = fake_env("yeniden", script, None);
        let _ = ensure_with(&e, &mut None, Duration::from_secs(2));
        let n = std::fs::read_to_string(e.root.join("sayac.txt")).unwrap_or_default().lines().count();
        assert!(n >= 2, "yeniden başlatılmadı: {n}");
        let _ = std::fs::remove_dir_all(&e.root);
    }
}
