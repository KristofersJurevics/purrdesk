// P29: geçmiş araması yardımcıları (saf işlevler; bileşenler bunları kullanır).
import type { HistoryHit, HistorySessionSummary } from "./protocol.gen";
import { t as L, uiLang, uiLocale } from "./dil";
import { dayMonth } from "./format";

export const HISTORY_MIN_QUERY = 2;
export const HISTORY_PALETTE_LIMIT = 8;
export const HISTORY_DEBOUNCE_MS = 180;

/** Palet sorgusu geçmişte aranacak mı: en az 2 anlamlı karakter (boşluk ve noktalama sayılmaz). */
export function historyQueryOk(query: string): boolean {
  return query.replace(/[^\p{L}\p{N}]/gu, "").length >= HISTORY_MIN_QUERY;
}

/** Oturum başlığı: boşsa L("Adsız oturum", "Untitled session"); etiket biçimli parçalar (<command-name> vb.) atılır. */
export function sessionTitle(s: Pick<HistorySessionSummary, "title"> | Pick<HistoryHit, "title">): string {
  const raw = (s.title ?? "").replace(/<[^>]{1,40}>/g, " ").replace(/\s+/g, " ").trim();
  return raw || L("Adsız oturum", "Untitled session");
}

/** Kısa tarih: bugünse saat, bu yılsa gün.ay (TR "3.03", EN "03/03"), değilse gün.ay.yıl (Intl). */
export function shortWhen(ms: number | null | undefined, now: number = Date.now()): string {
  if (!ms) return "";
  const d = new Date(ms);
  const n = new Date(now);
  if (d.toDateString() === n.toDateString()) {
    return new Intl.DateTimeFormat(uiLocale(), { hour: "2-digit", minute: "2-digit", hour12: false }).format(d);
  }
  return dayMonth(d, { year: d.getFullYear() !== n.getFullYear(), numericDay: uiLang() === "tr" });
}

/** Hesap kimliğini etikete çevirir (bilinmiyorsa kimlik, yoksa boş). */
export function accountName(id: string | null | undefined, accounts: readonly { id: string; label: string }[]): string {
  if (!id) return "";
  return accounts.find((a) => a.id === id)?.label ?? id;
}
