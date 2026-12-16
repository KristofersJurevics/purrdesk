// 0.5.0 UI hata yakalama: ErrorBoundary, window.onerror ve unhandledrejection → daemon `diag.report`.
// Tekrarlar gruplanır, sırlar/URL sorguları temizlenir, gönderim sınırlıdır; daemon kapalıysa sessizce yutulur.
// Sır desenleri daemon/src/masa_daemon/loglama.py ile eşlenir (JSON/kaçışlı tırnaklı anahtarlar, Türkçe şifre/parola).
import { client } from "../app/connection";
import type { DiagReportParams } from "./protocol.gen";

function guvenliMetin(raw: unknown): string {
  if (typeof raw === "string") return raw;
  if (raw instanceof Error) return `${raw.name}: ${raw.message}`;
  try {
    if (raw === null || raw === undefined) return "";
    return String(raw);
  } catch {
    // Object.create(null) gibi String() dönüşümü TypeError veren değerler
    try {
      const j = JSON.stringify(raw);
      return typeof j === "string" ? j : "Bilinmeyen hata";
    } catch {
      return "Bilinmeyen hata";
    }
  }
}

function kirpBayt(s: string, maxBytes: number): string {
  if (typeof TextEncoder === "undefined") return s.slice(0, maxBytes);
  const enc = new TextEncoder();
  if (enc.encode(s).length <= maxBytes) return s;
  let out = "";
  let used = 0;
  for (const ch of s) {
    const n = enc.encode(ch).length;
    if (used + n > maxBytes) break;
    out += ch;
    used += n;
  }
  return out;
}

const SECRET_KEYS = "password|passwd|pwd|passcode|passphrase|parola|[sşŞ][iİı]fre|secret|secret_key|client_secret|" +
  "token|access_token|refresh_token|id_token|api_key|apikey|api-key|export_password|new_password|old_password|" +
  "authorization|proxy-authorization";
const QUOTED_KV_RE = new RegExp(
  // JS \b Türkçe ş/Ş harflerini word saymaz; ASCII olmayan anahtar başlarında eşleşsin diye lookaround kullanılır.
  // Değer dalı tırnak türüne göre ayrılır; kaçışlı `\"` kapanışı içeriği yutmasın (diğer alanlar korunur).
  String.raw`(\\?["']?)(?<![A-Za-z0-9_])(${SECRET_KEYS})(?![A-Za-z0-9_])(\\?["']?)(\s*[:=]\s*)(\\"(?:\\(?!").|[^\\"])*\\"|\\'(?:\\(?!').|[^\\'])*\\'|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\\["'][^\r\n]*|["'][^\r\n]*|[^\s,;{}"']+)`,
  "gi",
);

function maskeleKv(_m: string, pre: string, key: string, post: string, sep: string, val: string): string {
  let yeni = "***";
  const opener = val.startsWith("\\") && val.length >= 2 && (val[1] === "\"" || val[1] === "'")
    ? val.slice(0, 2)
    : (val[0] === "\"" || val[0] === "'" ? val[0] : "");
  if (opener && val.endsWith(opener) && val.length >= opener.length * 2) yeni = `${opener}***${opener}`;
  return `${pre}${key}${post}${sep}${yeni}`;
}

function maskeleAuth(
  _m: string,
  key: string,
  kq: string,
  sep: string,
  q1: string | undefined,
  q2: string | undefined,
): string {
  // Kapanış tırnağı eşleşmede tüketilmez; açılış tırnağı korunur (`"Authorization": "***"`).
  const q = q1 || q2 || "";
  return `${key}${kq}${sep}${q}***`;
}

/** Metindeki sır desenlerini ve URL sorgu/fragmentını temizler; tavan uzunluğa kırpar. */
export function sanitizeHataMetni(raw: unknown, limit = 1000): string {
  let s = guvenliMetin(raw);
  // PRIVATE KEY blokları
  s = s.replace(/-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----[\s\S]*?(?:-----END (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|$)/g, "***");
  // URL'lerde ve serbest metinde ?query / #fragment / URL-kodlu %3F query atılır
  s = s.replace(/(https?:\/\/[^\s"'<>]+?)(?:[?#]|%3f|%23)[^\s"'<>]*/gi, "$1");
  s = s.replace(/(?:[?#]|%3f|%23)[A-Za-z0-9_%.-]+(?:=|%3d)[^\s"'<>]*/gi, "");
  s = s.replace(/\b(Cookie|Set-Cookie)\s*:\s*[^\r\n]+/gi, "$1: ***");
  // Authorization başlığı (Bearer/Basic/Token/Digest/ApiKey/Negotiate; JSON/kaçışlı tırnak dahil).
  // Tırnaklı değer kendi kapanış tırnağında biter; tırnaksız değer Digest alanları ve tırnaklı token dahil satır sonuna kadar maskelenir.
  s = s.replace(/\b(Authorization|Proxy-Authorization)(\\?["']?)(\s*[:=]\s*)(?:(\\["'])(?:(?!(?<!\\)\4(?=\s*(?:[}\]]|$|,\s*(?:\\?["'{}\]]|$)))).)*|(["'])(?:\\.|(?!\5).)*|(?:(?:Bearer|Basic|Token|Digest|ApiKey|Negotiate)\s+)?[^\r\n]*)/gi, maskeleAuth);
  // JSON/kaçışlı/tek tırnaklı anahtarlar + Türkçe şifre/parola (loglama.py _KEY_VALUE_RE eşi)
  s = s.replace(QUOTED_KV_RE, maskeleKv);
  s = s.replace(/\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{4,}/gi, "$1 ***");
  s = s.replace(/\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b/g, "***");
  s = s.replace(/\bgithub_pat_[A-Za-z0-9_]{20,}\b/g, "***");
  s = s.replace(/\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}\b/g, "***");
  s = s.replace(/\bxox[baprs]-[0-9A-Za-z-]{10,}\b/g, "***");
  s = s.replace(/\b(?:sk|rk)_live_[0-9A-Za-z]{16,}\b/g, "***");
  s = s.replace(/\bAKIA[0-9A-Z]{16}\b/g, "***");
  s = s.replace(/\bAIza[0-9A-Za-z_-]{20,}\b/g, "***");
  s = s.replace(/\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g, "***");
  // ozel/, özel/ (NFD + sıfır-genişlik karakterler dahil) ve .depolar/ yolları (boşluklu dosya adı dahil)
  s = s.replace(/(?:[A-Za-z]:)?(?:[^\s"'<>|,;:()[\]{}]*[\\/])?(?:[öÖoO][\u200b-\u200f\u2060\ufeff]*\u0308?[\u200b-\u200f\u2060\ufeff]*z[\u200b-\u200f\u2060\ufeff]*e[\u200b-\u200f\u2060\ufeff]*l|\.depolar)[\\/][^\r\n"'<>|,;:()[\]{}]*/gi, "***");
  s = s.replace(/(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g, "***@***");
  s = Array.from(s).filter((ch) => {
    const c = ch.charCodeAt(0);
    return !(c <= 8 || c === 11 || c === 12 || (c >= 14 && c <= 31) || c === 127);
  }).join("");
  return s.slice(0, limit);
}

export type HataKok = "boundary" | "window-error" | "unhandledrejection" | "dialog";

/** Hata mesajı + yığın özetini `diag.report` yüküne çevirir (sırlar temizlenmiş, bayt sınırlı). */
export function hataRaporuYuku(error: unknown, opts: { component?: string; stack?: string; kind?: HataKok } = {}): DiagReportParams {
  let msgRaw: string;
  let stackRaw: string;
  try {
    if (error instanceof Error) {
      msgRaw = `${error.name}: ${error.message}`;
      stackRaw = opts.stack || error.stack || "";
    } else {
      msgRaw = guvenliMetin(error);
      stackRaw = opts.stack || "";
    }
  } catch {
    msgRaw = "Bilinmeyen hata";
    stackRaw = "";
  }
  const component = kirpBayt(sanitizeHataMetni(opts.component || "ui", 120), 120) || "ui";
  const message = kirpBayt(sanitizeHataMetni(msgRaw || "Bilinmeyen hata", 1000), 1000) || "Bilinmeyen hata";
  const stack = kirpBayt(sanitizeHataMetni(stackRaw, 8000), 8000);
  return {
    source: "ui",
    level: "error",
    message,
    stack,
    component,
    count: 1,
  };
}

/** Aynı imzayı (component + mesaj) pencere içinde gruplar; gönderim sayısını sınırlar. */
export class HataToplayici {
  private gorulen = new Map<string, { ilk: number; sayi: number }>();
  private gonderilen: number[] = [];

  constructor(private readonly gruplamaMs = 30_000, private readonly pencereMs = 60_000, private readonly pencereSiniri = 10) {}

  /** Gönderilecek `count` (pencere yenilenince önceki grup sayısı); 0 = gönderilmez (tekrar ya da sınır). */
  kabulSayisi(imza: string, now: number): number {
    const eski = this.gorulen.get(imza);
    if (eski && now - eski.ilk < this.gruplamaMs) {
      eski.sayi += 1;
      return 0;
    }
    this.gonderilen = this.gonderilen.filter((t) => now - t < this.pencereMs);
    if (this.gonderilen.length >= this.pencereSiniri) return 0;
    const count = eski ? eski.sayi : 1;
    this.gonderilen.push(now);
    this.gorulen.set(imza, { ilk: now, sayi: 1 });
    if (this.gorulen.size > 200) {
      for (const [k, v] of this.gorulen) if (now - v.ilk > this.gruplamaMs) this.gorulen.delete(k);
    }
    return count;
  }

  /** İmza ilk kez (ya da gruplama süresi dışında) görülüyorsa true; tekrar ise sayaç artar, false. */
  kabul(imza: string, now: number): boolean {
    return this.kabulSayisi(imza, now) > 0;
  }

  sayi(imza: string): number {
    return this.gorulen.get(imza)?.sayi ?? 0;
  }

  sifirla(): void {
    this.gorulen.clear();
    this.gonderilen = [];
  }
}

export const hataToplayici = new HataToplayici();

/** UI hatasını daemon'a raporlar; tekrarları gruplar, sınırı aşanı/gönderilemeyeni sessizce yutar. */
export function reportUiError(error: unknown, opts: { component?: string; stack?: string; kind?: HataKok } = {}): Promise<boolean> {
  try {
    const payload = hataRaporuYuku(error, opts);
    const imza = `${payload.component}|${payload.message}`;
    const now = Date.now();
    const count = hataToplayici.kabulSayisi(imza, now);
    if (!count) return Promise.resolve(false);
    payload.count = Math.max(1, Math.min(10000, count));
    return client.request("diag.report", payload).then(() => true).catch(() => false);
  } catch {
    return Promise.resolve(false);
  }
}

let aktifTemizleyici: (() => void) | null = null;

/** window.onerror + unhandledrejection dinleyicileri (tek kurulum; temizleyici döner). */
export function installGlobalErrorHandlers(): () => void {
  if (typeof window === "undefined" || typeof window.addEventListener !== "function") return () => undefined;
  if (aktifTemizleyici) return aktifTemizleyici;
  const onError = (ev: ErrorEvent) => {
    // Betik yükleme hataları (resource) için error yoktur; yalnız gerçek çalışma zamanı hataları.
    const err = ev?.error ?? new Error(ev?.message || "window.onerror");
    void reportUiError(err, { component: "window", stack: ev?.error?.stack || `${ev?.filename || ""}:${ev?.lineno || 0}`, kind: "window-error" });
  };
  const onRejection = (ev: PromiseRejectionEvent) => {
    void reportUiError(ev?.reason ?? new Error("unhandledrejection"), { component: "promise", kind: "unhandledrejection" });
  };
  window.addEventListener("error", onError as EventListener);
  window.addEventListener("unhandledrejection", onRejection as EventListener);
  aktifTemizleyici = () => {
    window.removeEventListener("error", onError as EventListener);
    window.removeEventListener("unhandledrejection", onRejection as EventListener);
    aktifTemizleyici = null;
  };
  return aktifTemizleyici;
}

/** Yalnız testler için: toplayıcıyı sıfırlar ve kurulu global dinleyiciyi kaldırır. */
export function resetHataYakalama(): void {
  aktifTemizleyici?.();
  aktifTemizleyici = null;
  hataToplayici.sifirla();
}
