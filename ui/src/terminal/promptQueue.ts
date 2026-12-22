// Sohbet görünümü istem kuyruğu (terminal başına, yalnız bellekte: istem metni diske ya da günlüğe yazılmaz).
// Ajan meşgulken yazılan istem bekler; ajan bir turu GERÇEKTEN bitirince (`turns_done` artar) sıradaki tek istem
// gönderilir. Durum titremesi sayacı artırmadığı için aynı tur bitişi iki kez gönderemez.
// Hata, limit, oturum/terminal değişimi ya da bitişinde kuyruk tutulur: kullanıcı "Sürdür" demeden gönderilmez.
import { create } from "zustand";
import type { Agent } from "../lib/protocol.gen";
import { useStore } from "../lib/store";
import { agentForTerminal, rememberPrompt } from "./chatView";
import { sendPromptToTerminal } from "./termPool";

export const QUEUE_LIMIT = 50;
/** Tur bitince bu süre boyunca durum değişmezse gönderilir (CLI kendi kuyruğundakini işlemeye başlarsa vazgeçilir). */
export const SETTLE_MS = 1500;
const RETRY_MS = 3000;

export type HoldReason = "error" | "limit" | "session" | "terminal" | "ended" | "stopped";

export interface QueuedPrompt { id: number; text: string }

export interface PromptQueue {
  items: QueuedPrompt[];
  /** İstemlerin yazıldığı ajan oturumu. */
  sessionId: string | null;
  /** Sıradaki gönderim için `turns_done` bunu aşmalı. */
  turns: number;
  held: HoldReason | null;
  editing: number | null;
}

export const usePromptQueue = create<{ queues: Record<string, PromptQueue> }>(() => ({ queues: {} }));

let nextId = 1;
const timers = new Map<string, ReturnType<typeof setTimeout>>();
let unsubscribe: (() => void)[] | null = null;

const read = (tid: string): PromptQueue | undefined => usePromptQueue.getState().queues[tid];

function write(tid: string, q: PromptQueue | null): void {
  usePromptQueue.setState((s) => {
    const queues = { ...s.queues };
    if (q && q.items.length > 0) queues[tid] = q; else delete queues[tid];
    return { queues };
  });
}

const agentOf = (tid: string): Agent | null => agentForTerminal(useStore.getState().agents, tid);

type Verdict = { hold: HoldReason } | "send" | "wait";

function judge(tid: string, q: PromptQueue): Verdict {
  const s = useStore.getState();
  if (!s.loaded || q.held) return "wait";
  const term = s.terminals.find((x) => x.id === tid);
  if (!term) return { hold: "terminal" };
  if (term.status !== "running") return { hold: "ended" };
  if (term.limit_reached) return { hold: "limit" };
  const agent = agentOf(tid);
  if (!agent) return "wait";
  if (agent.session_id !== q.sessionId) return { hold: "session" };
  if (agent.state === "ended" || agent.state === "interrupted") return { hold: "ended" };
  if (agent.state === "error") return { hold: "error" };
  // Mühürleme kendi istemini yazar; düzenleme sürerken sıranın başı gitmez.
  if (agent.state !== "your_turn" || term.seal === "waiting" || term.seal === "sent" || q.editing !== null) return "wait";
  return (agent.turns_done ?? 0) > q.turns ? "send" : "wait";
}

function cancel(tid: string): void {
  const h = timers.get(tid);
  if (h !== undefined) clearTimeout(h);
  timers.delete(tid);
}

function arm(tid: string, ms: number): void {
  timers.set(tid, setTimeout(() => {
    timers.delete(tid);
    const q = read(tid);
    if (!q || judge(tid, q) !== "send") return;
    const [head, ...rest] = q.items;
    // Önce kuyruk güncellenir: gönderim sırasında gelen olaylar aynı istemi ikinci kez uygun görmesin.
    write(tid, { ...q, items: rest, turns: agentOf(tid)?.turns_done ?? 0 });
    if (sendPromptToTerminal(tid, head.text)) rememberPrompt(tid, head.text);
    else {
      const now = read(tid);
      write(tid, { ...q, items: [head, ...(now?.items ?? rest)] });
      cancel(tid);
      arm(tid, RETRY_MS);
    }
  }, ms));
}

/** Tüm kuyrukları güncel duruma göre değerlendirir: tutar, gönderimi kurar ya da kurulu gönderimden vazgeçer. */
function check(): void {
  for (const [tid, q] of Object.entries(usePromptQueue.getState().queues)) {
    const v = judge(tid, q);
    if (v === "send") { if (!timers.has(tid)) arm(tid, SETTLE_MS); continue; }
    cancel(tid);
    if (v !== "wait") write(tid, { ...q, held: v.hold });
  }
}

function watch(): void {
  unsubscribe ??= [useStore.subscribe(check), usePromptQueue.subscribe(check)];
}

/** Kuyruğa ekler; boş metin ya da dolu kuyruk (QUEUE_LIMIT) false döner ki taslak silinmesin. */
export function enqueuePrompt(tid: string, text: string): boolean {
  if (!text.trim()) return false;
  const cur = read(tid);
  if (cur && cur.items.length >= QUEUE_LIMIT) return false;
  const agent = agentOf(tid);
  if (!agent) return false;
  watch();
  const item = { id: nextId++, text };
  write(tid, cur ? { ...cur, items: [...cur.items, item] }
    : { items: [item], sessionId: agent.session_id, turns: agent.turns_done ?? 0, held: null, editing: null });
  return true;
}

/** Kutudan doğrudan gönderim yapıldı: kuyruk bu yeni turun bitmesini bekler. */
export function noteDirectSend(tid: string): void {
  const q = read(tid);
  if (q) write(tid, { ...q, turns: agentOf(tid)?.turns_done ?? 0 });
}

export function removeQueued(tid: string, id: number): void {
  const q = read(tid);
  if (q) write(tid, { ...q, items: q.items.filter((x) => x.id !== id), editing: q.editing === id ? null : q.editing });
}

export function setEditing(tid: string, id: number | null): void {
  const q = read(tid);
  if (q && q.editing !== id) write(tid, { ...q, editing: id });
}

export function saveQueued(tid: string, id: number, text: string): void {
  const q = read(tid);
  if (!q) return;
  write(tid, { ...q, editing: null, items: q.items.map((x) => (x.id === id && text.trim() ? { ...x, text } : x)) });
}

export function holdQueue(tid: string, reason: HoldReason): void {
  const q = read(tid);
  if (!q) return;
  cancel(tid);
  write(tid, { ...q, held: reason });
}

/** Kullanıcının "Şimdi gönder"i: izin beklerken, bitmiş oturumda ve mühürleme sırasında yine gönderilmez. */
export function sendQueuedNow(tid: string, id: number): boolean {
  const q = read(tid);
  const item = q?.items.find((x) => x.id === id);
  const agent = agentOf(tid);
  const term = useStore.getState().terminals.find((x) => x.id === tid);
  if (!q || !item || !agent || !term || term.status !== "running" || term.seal === "waiting" || term.seal === "sent") return false;
  if (agent.state === "permission" || agent.state === "ended" || agent.state === "interrupted") return false;
  cancel(tid);
  write(tid, { ...q, items: q.items.filter((x) => x.id !== id), turns: agent.turns_done ?? 0, editing: null });
  if (sendPromptToTerminal(tid, item.text)) { rememberPrompt(tid, item.text); return true; }
  write(tid, q);
  return false;
}

/** Tutulan kuyruğu güncel oturuma bağlayıp sürdürür; ajan sırayı bekliyorsa ilk istem hemen uygun olur. */
export function resumeQueue(tid: string): void {
  const q = read(tid);
  const agent = agentOf(tid);
  if (!q || !agent) return;
  const done = agent.turns_done ?? 0;
  write(tid, { ...q, held: null, sessionId: agent.session_id, turns: agent.state === "your_turn" ? done - 1 : done });
}

/** Kapanan terminalin istemlerini açık bir terminale taşır; taşınan kuyruk "Sürdür" denene kadar tutulur. */
export function adoptQueue(from: string, to: string): void {
  const src = read(from);
  if (!src) return;
  const dst = read(to);
  watch();
  cancel(from);
  write(from, null);
  write(to, {
    items: [...(dst?.items ?? []), ...src.items], sessionId: agentOf(to)?.session_id ?? null,
    turns: agentOf(to)?.turns_done ?? 0, held: "terminal", editing: null,
  });
}

/** Testler için sıfırlama. */
export function resetPromptQueue(): void {
  for (const tid of [...timers.keys()]) cancel(tid);
  unsubscribe?.forEach((u) => u());
  unsubscribe = null;
  usePromptQueue.setState({ queues: {} });
}
