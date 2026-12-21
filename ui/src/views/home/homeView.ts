// v0.3 ana ekran için saf yardımcılar: canlı cümle, etkinlik metni, Bugün zaman çizelgesi, halka ölçüsü.
// Hepsi gerçek veriden türetilir; veri yoksa null/boş döner (sahte veri yok). Metinler düz metin düğümü olarak basılır.
import { formatToolName, normalizeTsMs } from "../../lib/agents";
import type { ActivityItem, Agent, AttentionItem } from "../../lib/protocol.gen";
import { t, uiLang, uiLocale } from "../../lib/dil";

export interface HomeCounts {
  waiting: number;
  working: number;
}

/** Çalışan (bitmemiş, dikkat istemeyen) ve bekleyen ajan sayısı; bir oturum yalnız bir kez sayılır. */
export function homeCounts(agents: readonly Agent[], attention: readonly AttentionItem[]): HomeCounts {
  const waitingIds = new Set(attention.map((a) => a.session_id));
  const working = agents.filter((a) => !waitingIds.has(a.session_id)
    && (a.state === "starting" || a.state === "running" || a.state === "tool")).length;
  return { waiting: waitingIds.size, working };
}

const SAYI = ["Hiç", "Bir", "İki", "Üç", "Dört", "Beş", "Altı", "Yedi", "Sekiz", "Dokuz", "On"];
const sayi = (n: number, buyuk: boolean) => {
  const w = n <= 10 ? SAYI[n] : String(n);
  return buyuk ? w : w.toLocaleLowerCase("tr-TR");
};

const EN_NUM = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"];
const enNum = (n: number, upper: boolean) => {
  const w = n <= 10 ? EN_NUM[n] : String(n);
  return upper ? w : w.toLowerCase();
};

/** Ana ekranın tek gösterişli cümlesi: kimin seni beklediği önde, kaç ajanın çalıştığı arkada. */
export function liveSentence(c: HomeCounts): string {
  if (uiLang() === "en") {
    const agents = (n: number) => (n === 1 ? "agent" : "agents");
    if (c.waiting > 0) {
      const head = `${enNum(c.waiting, true)} ${agents(c.waiting)} waiting for you`;
      return c.working === 0 ? head : `${head}, ${enNum(c.working, false)} at work`;
    }
    if (c.working > 0) return `${enNum(c.working, true)} ${agents(c.working)} working, nothing needs you`;
    return "Purrdesk is quiet; ready to start something new";
  }
  if (c.waiting > 0) {
    const head = `${sayi(c.waiting, true)} ajan seni bekliyor`;
    if (c.working === 0) return head;
    return `${head}, ${sayi(c.working, false)} ajan işinde`;
  }
  if (c.working > 0) return `${sayi(c.working, true)} ajan çalışıyor, sıra sende değil`;
  return "Purrdesk sakin; yeni bir iş başlatmaya hazır";
}

/** Etkinlik olayını kısa Türkçe ifadeye çevirir (araç adı varsa eklenir). Prompt metni hiç yoktur (AGENTS.md). */
export function activityText(item: Pick<ActivityItem, "kind" | "detail">): string {
  const raw = item.detail?.tool_name;
  const tool = typeof raw === "string" && raw ? formatToolName(raw) : null;
  switch (item.kind) {
    case "session.start": return t("Oturum başladı", "Session started");
    case "session.end": return t("Oturum bitti", "Session ended");
    case "prompt": return t("Yeni istek aldı", "Got a new request");
    case "tool.start": return tool ? t(`${tool} çalıştırıyor`, `${tool} running`) : t("Araç çalıştırıyor", "Running a tool");
    case "tool.end": return tool ? t(`${tool} bitti`, `${tool} done`) : t("Araç bitti", "Tool done");
    case "tool.error": return tool ? t(`${tool} hata verdi`, `${tool} failed`) : t("Araç hata verdi", "Tool failed");
    case "permission.request": return tool ? t(`${tool} için izin istiyor`, `${tool} needs permission`) : t("İzin istiyor", "Needs permission");
    case "waiting.user": return t("Senden yanıt bekliyor", "Waiting for your reply");
    case "turn.end": return t("Turu bitirdi", "Finished its turn");
    case "turn.error": return t("Tur hatayla bitti", "Turn ended with an error");
    case "subagent.start": return t("Alt ajan açtı", "Started a subagent");
    case "subagent.end": return t("Alt ajan bitti", "Subagent done");
    case "compact": return t("Bağlamı sıkıştırdı", "Compacted context");
  }
}

/** Oturumun en son etkinliği (kimlik eşleşmesiyle); yoksa null. */
export function lastActivityFor(sessionId: string, items: readonly ActivityItem[]): ActivityItem | null {
  let best: ActivityItem | null = null;
  for (const it of items) {
    if (it.session_id !== sessionId) continue;
    if (!best || normalizeTsMs(it.ts) > normalizeTsMs(best.ts)) best = it;
  }
  return best;
}

/** Zaman çizelgesine giren olaylar: başlangıç, bitiş, izin/yanıt bekleme ve hatalar (araç gürültüsü girmez). */
const NOTABLE: ReadonlySet<ActivityItem["kind"]> = new Set([
  "session.start", "session.end", "permission.request", "waiting.user", "turn.error", "tool.error",
]);

export type TimelineTone = "green" | "violet" | "red" | "gray";

export interface TimelineEntry {
  id: string;
  ts: number;
  text: string;
  tone: TimelineTone;
  projectId: string | null;
  terminalId: string | null;
}

const toneOf = (kind: ActivityItem["kind"]): TimelineTone => {
  if (kind === "permission.request" || kind === "waiting.user") return "violet";
  if (kind === "turn.error" || kind === "tool.error") return "red";
  if (kind === "session.start") return "green";
  return "gray";
};

/** Bugünün (yerel gece yarısından beri) dikkate değer olayları; yinelenen kimlik bir kez, en yeni önce, en çok `cap`. */
export function todayTimeline(items: readonly ActivityItem[], now: number, cap = 8): TimelineEntry[] {
  const start = new Date(now);
  start.setHours(0, 0, 0, 0);
  const from = start.getTime();
  const seen = new Set<string>();
  const out: TimelineEntry[] = [];
  for (const it of items) {
    const ts = normalizeTsMs(it.ts);
    if (!NOTABLE.has(it.kind) || ts < from || ts > now + 60_000 || seen.has(it.id)) continue;
    seen.add(it.id);
    out.push({ id: it.id, ts, text: activityText(it), tone: toneOf(it.kind),
      projectId: it.project_id ?? null, terminalId: it.terminal_id ?? null });
  }
  out.sort((a, b) => b.ts - a.ts);
  return out.slice(0, cap);
}

/** Halka göstergesi için yüzde → 0..1 (null: ölçüm yok); düzey rengi seçer (≥90 kırmızı, ≥70 kehribar). */
export function ringValue(pct: number | null | undefined): { frac: number | null; level: "low" | "mid" | "high" | "none" } {
  if (pct == null || !Number.isFinite(pct)) return { frac: null, level: "none" };
  const v = Math.max(0, Math.min(100, pct));
  return { frac: v / 100, level: v >= 90 ? "high" : v >= 70 ? "mid" : "low" };
}

/** "Çarşamba, 2 Aralık · 14:05" (tr-TR, Intl ile; metne gömülü biçim yok). */
export function heroDate(now: number): string {
  const d = new Date(now);
  const weekday = new Intl.DateTimeFormat(uiLocale(), { weekday: "long" }).format(d);
  const day = new Intl.DateTimeFormat(uiLocale(), { day: "numeric", month: "long" }).format(d);
  const time = new Intl.DateTimeFormat(uiLocale(), { hour: "2-digit", minute: "2-digit", hour12: false }).format(d);
  return `${weekday.charAt(0).toLocaleUpperCase(uiLocale())}${weekday.slice(1)}, ${day} · ${time}`;
}
