// 0.5.0 Fırsat #4: birleşik kota + maliyet şeridi metinleri (TR + EN). Dil: Windows dili Türkçe ise TR (kasaLang).
import { kasaLang } from "./kasa";

export type KotaLang = "tr" | "en";
export type KotaKesinlik = "official" | "measured" | "estimated";
export type KotaKaynakAnahtari =
  | "official" | "accountFile" | "vaultFile" | "localUsage" | "apiCounter" | "pool" | "agyLog";

export type KotaCopy = {
  seritBaslik: string;
  seritAria: string;
  bilinmiyor: string;
  kaynakYok: string;
  kaynak: string;
  maliyet: string;
  maliyetBilinmiyor: string;
  tokenPayi: string;
  tokenEtiket: string;
  yerelBaslik: string;
  yerelAciklama: string;
  yerelBos: string;
  yerelNot: string;
  guncelleme: string;
  pencere: Record<"5h" | "7d" | "30d", string>;
  kesinlik: Record<KotaKesinlik, string>;
  kaynaklar: Record<KotaKaynakAnahtari, string>;
  saglayici: Record<"claude" | "codex" | "opencode" | "antigravity" | "havuz" | "api", string>;
  apiHarcama: string;
  toplamMaliyet: (metin: string) => string;
  cevrimdisiYok: string;
};

const TR: KotaCopy = {
  seritBaslik: "Birleşik kota ve maliyet",
  seritAria: "Birleşik kota ve maliyet şeridi",
  bilinmiyor: "bilinmiyor",
  kaynakYok: "Kaynak yok; değer uydurulmaz.",
  kaynak: "kaynak",
  maliyet: "maliyet",
  maliyetBilinmiyor: "maliyet bilinmiyor",
  tokenPayi: "token payı",
  tokenEtiket: "giren / çıkan token",
  yerelBaslik: "Yerel kullanım ve tahmini maliyet",
  yerelAciklama: "Claude, Codex ve OpenCode yerel kullanım dosyalarından yalnız token, maliyet ve zaman damgası okunur; mesaj içeriği ve özel/gizli klasörler okunmaz.",
  yerelBos: "Yerel kullanım kaydı yok",
  yerelNot: "Not",
  guncelleme: "Yerel tarama",
  pencere: { "5h": "5 saat", "7d": "7 gün", "30d": "30 gün" },
  kesinlik: { official: "resmî", measured: "ölçülen", estimated: "tahmini" },
  kaynaklar: {
    official: "sağlayıcının kendi alanı",
    accountFile: "hesap kullanım önbelleği",
    vaultFile: "vault ölçümü (.runtime/limit.json)",
    localUsage: "yerel kullanım dosyası",
    apiCounter: "API kullanım sayacı",
    pool: "havuz dosyası/URL",
    agyLog: "Antigravity günlüğü",
  },
  saglayici: { claude: "Claude", codex: "Codex", opencode: "OpenCode", antigravity: "Antigravity", havuz: "Ücretsiz havuz", api: "API" },
  apiHarcama: "aylık harcama",
  toplamMaliyet: (metin) => `yerel tahmini maliyet: ${metin}`,
  cevrimdisiYok: "daemon bağlantısı yok",
};

const EN: KotaCopy = {
  seritBaslik: "Unified quota & cost",
  seritAria: "Unified quota and cost strip",
  bilinmiyor: "unknown",
  kaynakYok: "No source; nothing is invented.",
  kaynak: "source",
  maliyet: "cost",
  maliyetBilinmiyor: "cost unknown",
  tokenPayi: "token share",
  tokenEtiket: "input / output tokens",
  yerelBaslik: "Local usage & estimated cost",
  yerelAciklama: "Only tokens, cost and timestamps are read from local Claude, Codex and OpenCode usage files; message content and private/hidden folders are never read.",
  yerelBos: "No local usage recorded",
  yerelNot: "Note",
  guncelleme: "Local scan",
  pencere: { "5h": "5 hours", "7d": "7 days", "30d": "30 days" },
  kesinlik: { official: "official", measured: "measured", estimated: "estimated" },
  kaynaklar: {
    official: "provider-reported field",
    accountFile: "account usage cache",
    vaultFile: "vault measurement (.runtime/limit.json)",
    localUsage: "local usage file",
    apiCounter: "API usage counter",
    pool: "pool file/URL",
    agyLog: "Antigravity log",
  },
  saglayici: { claude: "Claude", codex: "Codex", opencode: "OpenCode", antigravity: "Antigravity", havuz: "Free pool", api: "API" },
  apiHarcama: "monthly spend",
  toplamMaliyet: (metin) => `local estimated cost: ${metin}`,
  cevrimdisiYok: "no daemon connection",
};

export function kotaDil(lang: string | null | undefined = kasaLang()): KotaLang {
  return lang != null && lang.toLowerCase().startsWith("en") ? "en" : "tr";
}

export function kotaCopy(lang: string | null | undefined = kasaLang()): KotaCopy {
  return kotaDil(lang) === "en" ? EN : TR;
}

/** Backend'den gelen sabit yerel kullanım notlarını seçili dile çevirir; bilinmeyen metin olduğu gibi kalır. */
export function yerelNotText(note: string | null | undefined, lang: KotaLang = kasaLang() == "en" ? "en" : "tr"): string | null {
  if (!note) return null;
  if (lang === "tr") return note;
  const map: Record<string, string> = {
    "yerel kullanım kaynağı yok (Claude/Codex/OpenCode dizinleri bulunamadı)":
      "no local usage source (Claude/Codex/OpenCode directories not found)",
    "son 30 günde yerel kullanım kaydı yok": "no local usage recorded in the last 30 days",
  };
  if (map[note]) return map[note];
  if (note.startsWith("bazı yerel kaynaklar okunamadı: ")) {
    return `some local sources could not be read: ${note.slice("bazı yerel kaynaklar okunamadı: ".length)}`;
  }
  if (note.startsWith("yerel kullanım kaynakları okunamadı: ")) {
    return `local usage sources could not be read: ${note.slice("yerel kullanım kaynakları okunamadı: ".length)}`;
  }
  return note;
}

export function formatKotaPct(value: number | null | undefined, lang: KotaLang): string {
  if (value == null || !Number.isFinite(value)) return lang === "tr" ? "%?" : "?";
  const n = value.toLocaleString(lang === "tr" ? "tr-TR" : "en-US", { maximumFractionDigits: 1 });
  return lang === "tr" ? `%${n}` : `${n}%`;
}

export function formatKotaUsd(value: number | null | undefined, lang: KotaLang): string | null {
  if (value == null || !Number.isFinite(value)) return null;
  return `$${value.toLocaleString(lang === "tr" ? "tr-TR" : "en-US", {
    minimumFractionDigits: 2, maximumFractionDigits: value < 1 ? 4 : 2,
  })}`;
}

export function formatKotaTokens(value: number, lang: KotaLang): string {
  return value.toLocaleString(lang === "tr" ? "tr-TR" : "en-US");
}
