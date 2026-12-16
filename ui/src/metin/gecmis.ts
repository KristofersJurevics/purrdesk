// Fırsat #5: geçmiş sağlayıcı rozeti ve filtresi metinleri (TR + EN). Dil: kasaLang (Windows dili).
import { kasaLang } from "./kasa";

export type GecmisLang = "tr" | "en";

export interface GecmisCopy {
  readonly filtreEtiket: string;
  readonly tumu: string;
  readonly saglayiciRozetEtiket: (ad: string) => string;
  readonly bilinmeyenSaglayici: string;
  readonly devamEdilemez: string;
}

const TR: GecmisCopy = {
  filtreEtiket: "Sağlayıcı filtresi",
  tumu: "Tümü",
  saglayiciRozetEtiket: (ad) => `Sağlayıcı: ${ad}`,
  bilinmeyenSaglayici: "Bilinmiyor",
  devamEdilemez: "Bu sağlayıcının oturumu buradan sürdürülemiyor",
};

const EN: GecmisCopy = {
  filtreEtiket: "Provider filter",
  tumu: "All",
  saglayiciRozetEtiket: (ad) => `Provider: ${ad}`,
  bilinmeyenSaglayici: "Unknown",
  devamEdilemez: "This provider's session cannot be resumed here",
};

export const GECMIS_TR = TR;
export const GECMIS_EN = EN;

export const HISTORY_PROVIDERS = ["claude", "codex", "opencode"] as const;
export type HistoryProvider = (typeof HISTORY_PROVIDERS)[number];
export type HistoryProviderFilter = "" | HistoryProvider;

export function gecmisCopy(lang: GecmisLang = kasaLang()): GecmisCopy {
  return lang === "en" ? EN : TR;
}

export function providerLabel(provider: string | null | undefined, lang: GecmisLang = kasaLang()): string {
  const key = (provider ?? "").trim().toLowerCase();
  if (key === "claude") return "Claude";
  if (key === "codex") return "Codex";
  if (key === "opencode") return "OpenCode";
  if (key === "agy" || key === "antigravity") return "Antigravity";
  return (provider ?? "").trim() || gecmisCopy(lang).bilinmeyenSaglayici;
}

export function providerFilterOptions(lang: GecmisLang = kasaLang()): { value: HistoryProviderFilter; label: string }[] {
  const copy = gecmisCopy(lang);
  return [
    { value: "", label: copy.tumu },
    ...HISTORY_PROVIDERS.map((value) => ({ value, label: providerLabel(value, lang) })),
  ];
}
