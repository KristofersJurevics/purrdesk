// Dış araçlar (fastsh, Obscura, pmd) metinleri (TR + EN). Dil: Windows dili Türkçe ise TR, değilse EN (kasaLang).
import { kasaLang } from "./kasa";

export type AraclarCopy = {
  sekme: string;
  baslik: string;
  aciklama: string;
  yenile: string;
  yukleniyor: string;
  durum: Record<"yok" | "kurulu" | "eski" | "dogrulanamadi" | "yol_hatali", string>;
  surum: (v: string | null) => string;
  enAz: (v: string) => string;
  kurulumSayfasi: string;
  yolAyari: string;
  fastshBaslik: string;
  fastshAciklama: string;
  fastshUyari: string;
  bag: Record<"bagli" | "bagli_degil" | "ajan_yok" | "bilinmiyor", string>;
  bagla: string;
  ayir: string;
  ozetBaslik: (ajan: string, bagla: boolean) => string;
  tumAjanlar: string;
  onayla: string;
  vazgec: string;
  uygulandi: string;
  basarisiz: string;
  obscuraBaslik: string;
  obscuraAciklama: string;
  okumaIzni: string;
  servisNotu: string;
  pmdBaslik: string;
  pmdAciklama: (ozelStil: boolean) => string;
  acik: string;
  kapali: string;
  pdfDugme: string;
  pdfKlasor: string;
  pdfKlasorIpucu: string;
  pdfAktar: string;
  pdfKapsam: (acik: boolean) => string;
  pdfTamam: (adet: number, yol: string) => string;
  pdfYerlesikUyari: string;
  pdfAracYok: string;
  mcpBaslik: string;
  mcpAciklama: string;
  mcpNot: string;
  mcpDurum: Record<"bagli" | "bagli_degil" | "bayat" | "bozuk", string>;
  mcpDeneysel: string;
  mcpDeneyselNot: string;
  mcpGuncelle: string;
  mcpOzetBaslik: (etiket: string, bagla: boolean) => string;
  mcpBos: string;
  mcpUygulandi: string;
  mcpBasarisiz: string;
};

const TR: AraclarCopy = {
  sekme: "Araçlar",
  baslik: "Dış araçlar",
  aciklama: "İsteğe bağlı yardımcı araçlar. Yol, masa.local.toml içindeki [araclar] bölümünden ya da PATH'ten bulunur.",
  yenile: "Yeniden algıla",
  yukleniyor: "Algılanıyor...",
  durum: { yok: "Kurulu değil", kurulu: "Kurulu", eski: "Eski sürüm", dogrulanamadi: "Doğrulanamadı", yol_hatali: "Ayardaki yol bulunamadı" },
  surum: (v) => (v ? `sürüm ${v}` : "sürüm bilinmiyor"),
  enAz: (v) => `en az ${v} önerilir`,
  kurulumSayfasi: "Kurulum sayfası",
  yolAyari: "Yol ayarı: masa.local.toml > [araclar] (klasor, fastsh, obscura, pmd).",
  fastshBaslik: "fastsh MCP bağlantısı",
  fastshAciklama: "Purrdesk'in açtığı ajanlara fastsh MCP sunucusunu ekler ya da kaldırır. Her işlemden önce fastsh'ın kuru çalıştırma özeti gösterilir.",
  fastshUyari: "Dikkat: fastsh MCP araçları tam kabuk yetkisiyle ve onay sormadan komut çalıştırır (ör. dosyayı yerinde değiştiren sed -i). Yalnız güvendiğin ajanlara bağla.",
  bag: { bagli: "Bağlı", bagli_degil: "Bağlı değil", ajan_yok: "Ajan bulunamadı", bilinmiyor: "Bilinmiyor" },
  bagla: "Bağla",
  ayir: "Ayır",
  ozetBaslik: (ajan, bagla) => `${ajan}: ${bagla ? "bağlama" : "ayırma"} özeti (henüz bir şey değişmedi)`,
  tumAjanlar: "Bu fastsh sürümü tek ajandan ayırmayı desteklemiyor: onaylarsan fastsh listelenen TÜM ajanlardan kaldırılır.",
  onayla: "Onayla ve uygula",
  vazgec: "Vazgeç",
  uygulandi: "Uygulandı. Ajanı yeniden başlatınca etkinleşir.",
  basarisiz: "fastsh işlemi başarısız oldu; çıktıya bak.",
  obscuraBaslik: "Obscura başsız tarayıcı",
  obscuraAciklama: "Ajan, Purrdesk MCP'sindeki masa_sayfa_oku aracıyla herkese açık bir sayfayı metin/markdown olarak okuyabilir. Yerel ve özel ağ adresleri her zaman reddedilir; gizlenme (stealth) kipi kullanılmaz.",
  okumaIzni: "Ajan başsız tarayıcıyla sayfa okuyabilir",
  servisNotu: "CDP sunucusu (obscura serve) için masa.local.toml'da [araclar] obscura_serve = true yap; Paneller > Sistem Bileşenleri'nden başlatılır, Purrdesk kapanınca durur.",
  pmdBaslik: "PDF dışa aktarma (pmd)",
  pmdAciklama: (ozel) => (ozel
    ? "Notlar sekmesinden PDF alınır. Ayardaki stil dosyası kullanılır."
    : "Notlar sekmesinden PDF alınır. Türkçe harfler için sistemdeki Arial yazı tipi kullanılır; başka stil için [araclar] pmd_stil."),
  acik: "Açık",
  kapali: "Kapalı",
  pdfDugme: "PDF olarak dışa aktar",
  pdfKlasor: "Kaydedilecek klasör",
  pdfKlasorIpucu: "Tam yol; vault içine yazılmaz.",
  pdfAktar: "Dışa aktar",
  pdfKapsam: (acik) => (acik ? "Açık notlar aktarılır." : "Tüm notlar aktarılır."),
  pdfTamam: (adet, yol) => `${adet} not PDF'e aktarıldı: ${yol}`,
  pdfYerlesikUyari: "Sistemde Arial bulunamadı; Türkçe harfler eksik görünebilir.",
  pdfAracYok: "pmd kurulu değil (Ayarlar > Araçlar).",
  mcpBaslik: "Masa MCP köprüsü",
  mcpAciklama: "Masa'nın salt-okuma MCP sunucusunu (masa_* araçları) ajan ayar dosyalarına bağlar ya da ayırır. Yalnız masa girdisi eklenir/güncellenir; diğer ayarlar korunur ve yazımdan önce zaman damgalı yedek alınır.",
  mcpNot: "Token veya şifre ayar dosyasına yazılmaz; MCP yalnız 127.0.0.1'e salt-okuma bağlanır. Değişiklik ajanı yeniden başlatınca etkinleşir.",
  mcpDurum: { bagli: "Bağlı", bagli_degil: "Bağlı değil", bayat: "Bayat (eski komut/betik yolu)", bozuk: "Bozuk dosya (dokunulmadı)" },
  mcpDeneysel: "deneysel",
  mcpDeneyselNot: "Codex bu makinede kurulu değil; ayar biçimi canlı doğrulanmadı (deneysel).",
  mcpGuncelle: "Güncelle",
  mcpOzetBaslik: (etiket, bagla) => `${etiket}: ${bagla ? "bağlama" : "ayırma"} planı (henüz bir şey değişmedi)`,
  mcpBos: "Masa MCP hedefi bulunamadı.",
  mcpUygulandi: "Uygulandı. Ajanı yeniden başlatınca etkinleşir.",
  mcpBasarisiz: "MCP bağlama işlemi başarısız oldu; çıktıya bak.",
};

const EN: AraclarCopy = {
  sekme: "Tools",
  baslik: "External tools",
  aciklama: "Optional helper tools. Paths come from the [araclar] section of masa.local.toml or from PATH.",
  yenile: "Detect again",
  yukleniyor: "Detecting...",
  durum: { yok: "Not installed", kurulu: "Installed", eski: "Outdated", dogrulanamadi: "Could not verify", yol_hatali: "Configured path not found" },
  surum: (v) => (v ? `version ${v}` : "version unknown"),
  enAz: (v) => `${v} or newer recommended`,
  kurulumSayfasi: "Install page",
  yolAyari: "Path setting: masa.local.toml > [araclar] (klasor, fastsh, obscura, pmd).",
  fastshBaslik: "fastsh MCP link",
  fastshAciklama: "Adds or removes the fastsh MCP server for agents Purrdesk launches. fastsh's dry-run summary is shown before every change.",
  fastshUyari: "Warning: fastsh MCP tools run commands with full shell access and without asking (e.g. in-place sed -i). Link only agents you trust.",
  bag: { bagli: "Linked", bagli_degil: "Not linked", ajan_yok: "Agent not found", bilinmiyor: "Unknown" },
  bagla: "Link",
  ayir: "Unlink",
  ozetBaslik: (ajan, bagla) => `${ajan}: ${bagla ? "link" : "unlink"} preview (nothing changed yet)`,
  tumAjanlar: "This fastsh version cannot unlink a single agent: if you confirm, fastsh is removed from ALL listed agents.",
  onayla: "Confirm and apply",
  vazgec: "Cancel",
  uygulandi: "Applied. Restart the agent to activate it.",
  basarisiz: "The fastsh command failed; check the output.",
  obscuraBaslik: "Obscura headless browser",
  obscuraAciklama: "Agents can read a public page as text/markdown with the masa_sayfa_oku tool in Purrdesk MCP. Local and private network addresses are always refused; stealth mode is never used.",
  okumaIzni: "Agents may read pages with the headless browser",
  servisNotu: "For the CDP server (obscura serve) set [araclar] obscura_serve = true in masa.local.toml; start it from Panels > System Components, it stops when Purrdesk closes.",
  pmdBaslik: "PDF export (pmd)",
  pmdAciklama: (ozel) => (ozel
    ? "Export notes to PDF from the Notes tab. The configured style sheet is used."
    : "Export notes to PDF from the Notes tab. The system Arial font is used for Turkish letters; set [araclar] pmd_stil for another style."),
  acik: "On",
  kapali: "Off",
  pdfDugme: "Export as PDF",
  pdfKlasor: "Destination folder",
  pdfKlasorIpucu: "Full path; never inside the vault.",
  pdfAktar: "Export",
  pdfKapsam: (acik) => (acik ? "Open notes are exported." : "All notes are exported."),
  pdfTamam: (n, yol) => `${n} notes exported to PDF: ${yol}`,
  pdfYerlesikUyari: "Arial was not found; Turkish letters may be missing.",
  pdfAracYok: "pmd is not installed (Settings > Tools).",
  mcpBaslik: "Masa MCP bridge",
  mcpAciklama: "Connects or disconnects Masa's read-only MCP server (masa_* tools) in each agent's config file. Only the masa entry is added/updated; other settings are preserved and a timestamped backup is taken before writing.",
  mcpNot: "No token or secret is written to the config; MCP only connects read-only to 127.0.0.1. Restart the agent to activate the change.",
  mcpDurum: { bagli: "Linked", bagli_degil: "Not linked", bayat: "Stale (old command/script path)", bozuk: "Broken file (untouched)" },
  mcpDeneysel: "experimental",
  mcpDeneyselNot: "Codex is not installed on this machine; the config format was not verified live (experimental).",
  mcpGuncelle: "Update",
  mcpOzetBaslik: (label, connect) => `${label}: ${connect ? "link" : "unlink"} plan (nothing changed yet)`,
  mcpBos: "No Masa MCP target found.",
  mcpUygulandi: "Applied. Restart the agent to activate it.",
  mcpBasarisiz: "The MCP link operation failed; check the output.",
};

export const araclarCopy = (lang: string | null | undefined = kasaLang()): AraclarCopy => (lang == null || lang.toLowerCase().startsWith("tr") ? TR : EN);
