// 0.6.0 #14: küresel arama yardımcıları (saf işlevler; palet bunları kullanır).
import type { SearchGlobalResult } from "./protocol.gen";
import { sessionTitle, shortWhen } from "./history";

export const GLOBAL_SEARCH_MIN_QUERY = 2;
export const GLOBAL_SEARCH_LIMIT = 30;
export const GLOBAL_SEARCH_DEBOUNCE_MS = 150;

/** Palet sorgusu küresel aramada aranacak mı: en az 2 anlamlı karakter. */
export function globalSearchQueryOk(query: string): boolean {
  return query.replace(/[^\p{L}\p{N}]/gu, "").length >= GLOBAL_SEARCH_MIN_QUERY;
}

/** Sonuç başlığı: oturum/tur başlığı boşsa "Adsız oturum"; diğerleri olduğu gibi. */
export function globalResultTitle(r: SearchGlobalResult): string {
  if ((r.kind === "turn" || r.kind === "session") && !(r.title ?? "").trim()) return sessionTitle({ title: r.title });
  return r.title || sessionTitle({ title: null });
}

/** Sağ kenardaki kısa ipucu: tur/oturum/dosyada zaman, şablon/alandaki alt başlık. */
export function globalResultHint(r: SearchGlobalResult, now: number = Date.now()): string {
  if (r.kind === "template" || r.kind === "project") return r.subtitle ?? "";
  if (r.kind === "file") return [r.subtitle, shortWhen(r.ts, now)].filter(Boolean).join(" · ");
  return shortWhen(r.ts, now) || r.subtitle || "";
}

export type AramaAction =
  | { kind: "history"; sessionId: string; seq: number | null }
  | { kind: "sohbet"; sessionId: string; idx: number }
  | { kind: "project"; projectId: string }
  | { kind: "template"; templateId: string }
  | null;

/** Tıklanan sonucun gideceği yer: ilgili oturum/tur, arşiv mesajı, proje ya da şablon. */
export function resultAction(r: SearchGlobalResult): AramaAction {
  if (r.kind === "template") {
    const id = r.id.startsWith("tpl:") ? r.id.slice(4) : r.id;
    return { kind: "template", templateId: id };
  }
  if (r.kind === "project") return r.project ? { kind: "project", projectId: r.project } : null;
  if (!r.session_id) return null;
  if (r.kind === "turn" && r.origin === "archive") {
    return { kind: "sohbet", sessionId: r.session_id, idx: r.seq ?? 0 };
  }
  if (r.kind === "turn" || r.kind === "file") {
    return { kind: "history", sessionId: r.session_id, seq: r.seq ?? null };
  }
  return { kind: "history", sessionId: r.session_id, seq: null };
}

/** Sekme rozeti sayısı: tümü için tüm türlerin toplamı. */
export function tabCount(tab: "all" | "turn" | "session" | "template" | "file" | "project",
  counts: Record<string, number>): number {
  if (tab === "all") return Object.values(counts).reduce((a, b) => a + (Number.isFinite(b) ? b : 0), 0);
  return Number.isFinite(counts[tab]) ? counts[tab] : 0;
}
