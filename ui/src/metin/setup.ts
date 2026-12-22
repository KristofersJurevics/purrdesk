// Kurulum/sihirbaz daemon iletileri: daemon makine okunur kod + parametre döndürür; arayüz TR/EN metni üretir.
// Bilinmeyen kodda daemon'ın ham `message`/`note` metni gösterilir (eski daemon yedekleri dahil).
import { t, uiLang } from "../lib/dil";

type Lang = "tr" | "en";
type Params = Record<string, string> | null | undefined;
type Render = (p: Record<string, string>) => string;

function whatName(value: string, en: boolean): string {
  if (!en) return value;
  return ({ Vault: "Vault", Kod: "Code", "Ham veri": "Raw data", "Şef klasörü": "Chief folder" } as Record<string, string>)[value] ?? value;
}

const TR_ERRORS: Record<string, Render> = {
  path_empty: ({ what }) => `${whatName(what, false)} yolu boş ya da geçersiz`,
  path_unc: ({ what }) => `${whatName(what, false)} için ağ yolu desteklenmiyor (sunucu/paylaşım); yerel sürücüden bir klasör seç`,
  path_not_absolute: ({ what }) => `${whatName(what, false)} yolu tam yol olmalı (örn. D:/Notlarim/Vault)`,
  path_drive_root: ({ what, path }) => `${whatName(what, false)} yolu sürücü kökü olamaz (${path}); içinde bir klasör seç`,
  path_closed: ({ what }) => `${whatName(what, false)} yolu özel/kapalı bir klasörü (ozel, .depolar) gösteremez`,
  path_not_found: ({ what, path }) => `${whatName(what, false)} klasörü bulunamadı: ${path}`,
  path_parent_link: ({ what, path }) => `${whatName(what, false)} üst klasörü bağlantı (junction/symlink) olamaz: ${path}`,
  path_link: ({ what }) => `${whatName(what, false)} yolu junction veya sembolik bağ olamaz; gerçek bir yerel klasör seç`,
  path_not_folder: ({ what, path }) => `${whatName(what, false)} yolu bir klasör olmalı (dosya seçilemez): ${path}`,
  unsupported_lang: ({ lang }) => `Desteklenmeyen dil: ${lang}`,
  raw_inside_vault: () => "Ham veri klasörü vault klasörünün içinde olamaz; vault dışında yerel bir klasör seç",
  projeler_junction: () => "Vault içindeki 'projeler' klasörü junction veya sembolik bağ olamaz",
  invalid_subfolder: () => "Geçersiz alt klasör adı",
  target_link: ({ path }) => `Hedef alt klasör junction/symlink olamaz: ${path}`,
  vault_not_recognized: () => "Tanınmayan dolu klasöre yazılamaz",
  vault_readonly: () => "Seçilen klasör salt okunur veya yazma izni yok",
  template_dir_missing: ({ path }) => `Vault şablon klasörü bulunamadı: ${path}`,
  vault_mkdir_failed: ({ error }) => `Vault klasörü oluşturulamadı (salt okunur/izin hatası): ${error}`,
  vault_subfolder_link: ({ path }) => `Vault alt klasörü junction/symlink olamaz: ${path}`,
  chief_inside_vault: () => "Şef klasörü vault klasörünün içinde olamaz",
  chief_not_folder: ({ path }) => `Şef klasörü yolu bir klasör değil: ${path}`,
  chief_mkdir_failed: ({ error }) => `Şef klasörü oluşturulamadı: ${error}`,
  project_card_bad_name: ({ name }) => `Geçersiz proje kartı adı: ${name}`,
  project_rel_invalid: ({ path }) => `Proje göreli yolu geçersiz: ${path}`,
  project_rel_absolute: ({ path }) => `Proje göreli yolu mutlak olamaz: ${path}`,
  project_path_closed: ({ path }) => `Proje yolu kapalı klasör içeremez: ${path}`,
  project_card_no_name: ({ name }) => `Proje kartı için boş ad bulunamadı: ${name}`,
  project_dir_link: ({ path }) => `Proje klasörü junction/symlink olamaz: ${path}`,
  wizard_unrecognized: () => "Tanınmayan dolu klasöre yazılamaz; altında 'Masa-vault' alt klasörü oluşturmayı onayla",
  wizard_subfolder_full: ({ path }) => `Alt klasör de tanınmayan dosyalarla dolu, yazılamadı: ${path}`,
  code_not_folder: ({ path }) => `Kod yolu bir klasör değil: ${path}`,
  code_mkdir_failed: ({ path, error }) => `Kod klasörü oluşturulamadı: ${path} (${error})`,
  code_not_writable: ({ path, error }) => `Kod klasörü yazılabilir değil: ${path} (${error})`,
  instruction_tool_load: ({ error }) => `Talimat aracı yüklenemedi: ${error}`,
  isolation_tool_load: ({ error }) => `Yalıtım aracı yüklenemedi: ${error}`,
  config_bom: () => "masa.local.toml BOM'lu (UTF-8 BOM) kaydedilmiş; Not Defteri'nde BOM'suz UTF-8 olarak kaydet",
  config_not_utf8: () => "masa.local.toml UTF-8 değil; BOM'suz UTF-8 olarak kaydet",
  config_number_finite: () => "sayı sonlu olmalı",
  config_control_char: () => "değer denetim karakteri içeremez",
  config_format: () => "masa.local.toml biçimi beklenenden farklı; elle düzenle",
  config_readonly: () => "masa.local.toml salt okunur ya da başka bir program tarafından kullanılıyor; özelliğini kontrol et",
  config_corrupt: () => "masa.local.toml bozuk, elle düzelt",
  onedrive_warning: () => "Seçilen klasör OneDrive eşitlemesi altında görünüyor. Bulut eşitlemesi not çakışmalarına yol açabilir; yerel bir klasör seçmen önerilir (Purrdesk veritabanı yerel klasörde kalır).",
  setup_starting: () => "Kurulum başlıyor",
  setup_already_installed: () => "Zaten kurulu",
  setup_unverified: () => "Kurulu ama sürüm doğrulanamadı (--version yanıt vermedi; antivirüs taraması olabilir). Araç açılmazsa yeniden kur.",
  setup_net_unreachable: () => "Ağa ulaşılamadı. Bağlantıyı denetleyip tekrar dene.",
  setup_install_failed: () => "Kurulum tamamlanamadı.",
  setup_no_winget: () => "winget bulunamadı. İndirme sayfasından elle kur.",
  setup_cancelled: () => "Kurulum iptal edildi",
  setup_installing: ({ name }) => `Kuruluyor (${name})`,
  setup_verifying: () => "Sürüm denetleniyor",
  setup_reverifying: () => "Sürüm yeniden denetleniyor",
  setup_installed: () => "Kuruldu",
  setup_verify_mismatch: () => "Kurulum bitti ama güncel sürüm doğrulanamadı (yarım kurulum olabilir). Tekrar dene.",
  setup_install_timeout: () => "Kurulum zaman aşımına uğradı.",
  setup_start_failed: () => "Kurulum başlatılamadı. Elle kurulum bağlantısını kullan.",
  setup_unexpected_error: () => "Beklenmeyen hata. Elle kurulum bağlantısını kullan.",
  setup_blocked: () => "Antivirüs ya da izin kurulumu engelledi. Elle kurulum bağlantısını kullan.",
  setup_interrupted: () => "Önceki kurulum yarıda kaldı (Purrdesk kapanmış). Tekrar dene.",
  note_outdated: () => "Sürüm eski: Kur düğmesi `claude update` çalıştırır.",
  note_unverified_note: () => "Sürüm doğrulanamadı (--version yanıt vermedi); kurulum yarım olabilir. Kur düğmesi yeniden dener.",
  note_no_git: () => "Git for Windows yok: Claude Code PowerShell aracıyla çalışır; Git kurman önerilir.",
};

const EN_ERRORS: Record<string, Render> = {
  path_empty: ({ what }) => `${whatName(what, true)} path is empty or invalid`,
  path_unc: ({ what }) => `Network paths are not supported for ${whatName(what, true)}; pick a folder on a local drive`,
  path_not_absolute: ({ what }) => `${whatName(what, true)} must be a full path (e.g. D:/Notes/Vault)`,
  path_drive_root: ({ what, path }) => `${whatName(what, true)} can't be a drive root (${path}); pick a folder inside it`,
  path_closed: ({ what }) => `${whatName(what, true)} can't point to a private/closed folder (ozel, .depolar)`,
  path_not_found: ({ what, path }) => `${whatName(what, true)} folder not found: ${path}`,
  path_parent_link: ({ what, path }) => `${whatName(what, true)} parent folder can't be a link (junction/symlink): ${path}`,
  path_link: ({ what }) => `${whatName(what, true)} can't be a junction or symlink; pick a real local folder`,
  path_not_folder: ({ what, path }) => `${whatName(what, true)} must be a folder (a file can't be picked): ${path}`,
  unsupported_lang: ({ lang }) => `Unsupported language: ${lang}`,
  raw_inside_vault: () => "The raw data folder can't be inside the vault; pick a local folder outside the vault",
  projeler_junction: () => "The 'projeler' folder inside the vault can't be a junction or symlink",
  invalid_subfolder: () => "Invalid subfolder name",
  target_link: ({ path }) => `Target subfolder can't be a junction/symlink: ${path}`,
  vault_not_recognized: () => "Can't write to an unrecognized non-empty folder",
  vault_readonly: () => "The selected folder is read-only or not writable",
  template_dir_missing: ({ path }) => `Vault template folder not found: ${path}`,
  vault_mkdir_failed: ({ error }) => `Could not create the vault folder (read-only/permission error): ${error}`,
  vault_subfolder_link: ({ path }) => `Vault subfolder can't be a junction/symlink: ${path}`,
  chief_inside_vault: () => "The chief folder can't be inside the vault",
  chief_not_folder: ({ path }) => `Chief folder path is not a folder: ${path}`,
  chief_mkdir_failed: ({ error }) => `Could not create the chief folder: ${error}`,
  project_card_bad_name: ({ name }) => `Invalid project card name: ${name}`,
  project_rel_invalid: ({ path }) => `Invalid project relative path: ${path}`,
  project_rel_absolute: ({ path }) => `Project relative path can't be absolute: ${path}`,
  project_path_closed: ({ path }) => `Project path can't contain a closed folder: ${path}`,
  project_card_no_name: ({ name }) => `No free name found for the project card: ${name}`,
  project_dir_link: ({ path }) => `Project folder can't be a junction/symlink: ${path}`,
  wizard_unrecognized: () => "Can't write to an unrecognized non-empty folder; confirm creating a 'Masa-vault' subfolder inside it",
  wizard_subfolder_full: ({ path }) => `The subfolder is also full of unrecognized files, so nothing was written: ${path}`,
  code_not_folder: ({ path }) => `Code path is not a folder: ${path}`,
  code_mkdir_failed: ({ path, error }) => `Could not create the code folder: ${path} (${error})`,
  code_not_writable: ({ path, error }) => `The code folder is not writable: ${path} (${error})`,
  instruction_tool_load: ({ error }) => `Could not load the instruction tool: ${error}`,
  isolation_tool_load: ({ error }) => `Could not load the isolation tool: ${error}`,
  config_bom: () => "masa.local.toml was saved with a UTF-8 BOM; save it as UTF-8 without BOM in Notepad",
  config_not_utf8: () => "masa.local.toml is not UTF-8; save it as UTF-8 without BOM",
  config_number_finite: () => "number must be finite",
  config_control_char: () => "value can't contain control characters",
  config_format: () => "masa.local.toml has an unexpected layout; edit it by hand",
  config_readonly: () => "masa.local.toml is read-only or in use by another program; check its properties",
  config_corrupt: () => "masa.local.toml is corrupt; fix it by hand",
  onedrive_warning: () => "The selected folder appears to be under OneDrive sync. Cloud sync can cause note conflicts; a local folder is recommended (the Purrdesk database stays local).",
  setup_starting: () => "Starting installation",
  setup_already_installed: () => "Already installed",
  setup_unverified: () => "Installed, but the version could not be verified (--version did not answer; antivirus scanning may be the cause). Install again if the tool doesn't open.",
  setup_net_unreachable: () => "Couldn't reach the network. Check the connection and try again.",
  setup_install_failed: () => "Installation could not finish.",
  setup_no_winget: () => "winget was not found. Install manually from the download page.",
  setup_cancelled: () => "Installation cancelled",
  setup_installing: ({ name }) => `Installing (${name})`,
  setup_verifying: () => "Checking version",
  setup_reverifying: () => "Checking version again",
  setup_installed: () => "Installed",
  setup_verify_mismatch: () => "Installation finished but the current version could not be verified (it may be incomplete). Try again.",
  setup_install_timeout: () => "Installation timed out.",
  setup_start_failed: () => "Installation could not start. Use the manual install link.",
  setup_unexpected_error: () => "Unexpected error. Use the manual install link.",
  setup_blocked: () => "Antivirus or permissions blocked installation. Use the manual install link.",
  setup_interrupted: () => "The previous installation was interrupted (Purrdesk closed). Try again.",
  note_outdated: () => "Old version: Install runs `claude update`.",
  note_unverified_note: () => "Version could not be verified (--version did not answer); the install may be incomplete. Install tries again.",
  note_no_git: () => "Git for Windows is missing: Claude Code runs through the PowerShell installer; installing Git is recommended.",
};

// Daemon kodları (setup.service `_PROGRESS_CODES`): ilerleme/not kodları "setup_"/"note_" ön ekiyle sözlükte.
const ERROR_TR: Record<string, Render> = TR_ERRORS;
const ERROR_EN: Record<string, Render> = EN_ERRORS;

function lookup(code: string | null | undefined, lang: Lang): Render | null {
  if (!code) return null;
  const table = lang === "en" ? ERROR_EN : ERROR_TR;
  for (const key of [code, `setup_${code}`, `note_${code}`]) {
    if (table[key]) return table[key];
  }
  return null;
}

function render(code: string | null | undefined, params: Params, fallback: string | null | undefined, lang: Lang): string | null {
  const fn = lookup(code, lang);
  if (fn) return fn(params ?? {});
  return fallback ?? null;
}

/** Sihirbaz/vault hata iletisi: bilinen kodda seçili dilde metin, bilinmeyen kodda ham ileti. */
export function setupErrorText(
  code: string | null | undefined,
  params: Params,
  raw: string | null | undefined,
  lang: Lang = uiLang(),
): string {
  return render(code, params, raw, lang) ?? t("İşlem başarısız", "Action failed");
}

/** Setup ilerleme iletisi: önce kod, yoksa daemon'ın ham `message`ı. */
export function setupProgressMessage(
  code: string | null | undefined,
  params: Params,
  raw: string | null | undefined,
  lang: Lang = uiLang(),
): string | null {
  return render(code, params, raw, lang);
}

/** Setup araç notu: önce kod, yoksa daemon'ın ham `note`u. */
export function setupToolNote(
  code: string | null | undefined,
  params: Params,
  raw: string | null | undefined,
  lang: Lang = uiLang(),
): string | null {
  return render(code, params, raw, lang);
}

/** OneDrive uyarısı: önce kod, yoksa ham `onedrive_warning`. */
export function setupOnedriveWarning(
  code: string | null | undefined,
  params: Params,
  raw: string | null | undefined,
  lang: Lang = uiLang(),
): string | null {
  return render(code, params, raw, lang);
}
