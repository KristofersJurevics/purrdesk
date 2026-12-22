// v3: arayüz dili. Seçim tarayıcı deposunda ("masa.dil") tutulur; uygulama açılmadan önce okunur ki ilk karede doğru
// dil görünsün. Kayıt yoksa işletim sistemi dili izlenir: tr ile başlıyorsa Türkçe, değilse English (kabuk ile aynı kural).
// "system" de aynı kuralı uygular; kayıtlı "tr"/"en" her zaman kazanır.
export type Lang = "tr" | "en";
export type LangPref = "system" | Lang;
export const LANG_KEY = "masa.dil";

function store(): Storage | undefined {
  try { return typeof window === "undefined" ? undefined : window.localStorage; } catch { return undefined; }
}

export function parseLangPref(v: unknown): LangPref | null {
  return v === "system" || v === "tr" || v === "en" ? v : null;
}

/** Kayıtlı tercih; yoksa null. */
export function readLangPref(): LangPref | null {
  try { return parseLangPref(store()?.getItem(LANG_KEY)); } catch { return null; }
}

export function systemLang(): Lang {
  const nav = typeof navigator === "undefined" ? "" : navigator.language || "";
  return nav.toLowerCase().startsWith("tr") ? "tr" : "en";
}

export function resolveLang(pref: LangPref | null): Lang {
  if (pref === "tr" || pref === "en") return pref;
  return systemLang();
}

let cached: Lang | null = null;

/** Şu anki arayüz dili (ilk okumada önbelleğe alınır; dil değişince pencere zaten yenilenir). */
export function uiLang(): Lang {
  if (cached === null) cached = resolveLang(readLangPref());
  return cached;
}

/** Testler ve dil değişimi için önbelleği bırakır. */
export function resetLangCache(): void {
  cached = null;
}

/** `<html lang>` değerini seçili dile çeker (çift dilli modüller bunu da okur). */
export function applyDocumentLang(): Lang {
  const l = uiLang();
  if (typeof document !== "undefined") document.documentElement.lang = l;
  return l;
}

/** Tercihi kaydeder; dil gerçekten değiştiyse pencereyi yeniler (metinler açılışta seçilir). */
export function chooseLang(pref: LangPref, reload: () => void = () => window.location.reload()): boolean {
  const before = uiLang();
  try { store()?.setItem(LANG_KEY, pref); } catch { /* depo yoksa yalnız bu oturum */ }
  cached = null;
  const changed = resolveLang(pref) !== before;
  if (changed) reload();
  return changed;
}

/** Kısa çift dilli metin: arayüzde sabit yazılmış Türkçe dizgiler için (`t("Kapat", "Close")`). */
export function t(tr: string, en: string): string {
  return uiLang() === "en" ? en : tr;
}

/** Tarih ve sayı biçimleri için yerel ayar (İngilizcede gün/ay sırası için en-GB). */
export function uiLocale(): string {
  return uiLang() === "en" ? "en-GB" : "tr-TR";
}
