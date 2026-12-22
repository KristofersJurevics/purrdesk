// Ayarlar > Sürüm: uygulama sürümü, commit ve derleme tarihi derleme anında (vite.config.ts `define`) gömülür.
// Tanımsızsa (ör. define'sız araç) "bilinmiyor"; arayüz hiçbir durumda çökmez.
import { t, uiLocale } from "./dil";

declare const __APP_VERSION__: string | undefined;
declare const __GIT_COMMIT__: string | undefined;
declare const __BUILD_DATE__: string | undefined;

export const UNKNOWN = "bilinmiyor";

/** İçerideki bilinmiyor işaretini seçili dilde gösterir. */
export function unknownText(v: string): string {
  return v === UNKNOWN ? t("bilinmiyor", "unknown") : v;
}

const read = (f: () => string | undefined): string => {
  try {
    const v = f();
    return typeof v === "string" && v.trim() !== "" ? v.trim() : UNKNOWN;
  } catch {
    return UNKNOWN; // ReferenceError: sabit gömülmemiş
  }
};

export const BUILD = {
  version: read(() => __APP_VERSION__),
  commit: read(() => __GIT_COMMIT__),
  date: read(() => __BUILD_DATE__),
};

/** ISO derleme tarihi → TR "24.11.2026 09:42", EN "24/11/2026, 09:42"; tanınmayan değer olduğu gibi. */
export function formatBuildDate(iso: string): string {
  const d = new Date(iso);
  if (iso === UNKNOWN) return unknownText(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat(uiLocale(), {
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false,
  }).format(d);
}

/** Panoya kopyalanan tek satır (hata bildirimine yapıştırmak için). */
export function versionText(
  build: { version: string; commit: string; date: string },
  daemon: { daemon: string; protocol: number } | null,
): string {
  const d = daemon ? `daemon ${daemon.daemon} · ${t("protokol", "protocol")} ${daemon.protocol}` : t("daemon bağlantı yok", "daemon not connected");
  return `Purrdesk ${unknownText(build.version)} (${unknownText(build.commit)}) · ${t("derleme", "build")} ${formatBuildDate(build.date)} · ${d}`;
}

/** Panoya yazar: Clipboard API yoksa ya da reddederse gizli textarea + execCommand; ikisi de olmazsa false. */
export async function copyText(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // aşağıdaki yedek yol
  }
  try {
    if (typeof document === "undefined") return false;
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    ta.remove();
    return ok;
  } catch {
    return false;
  }
}
