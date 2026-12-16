// 0.6.0 / #12: Rutinler yardımcıları (saf işlevler; UI ve testler ortak kullanır).
import type { Routine, RoutineRun } from "./protocol.gen";
import type { RoutinesCopy } from "../metin/routines";

export type RoutineSchedule = "interval" | "cron" | "once";
export type RoutineAction = "command" | "agent";
export type RoutineRunStatus = RoutineRun["status"];
export const ROUTINE_SCHEDULES: readonly RoutineSchedule[] = ["interval", "cron", "once"];

/** Argüman metni: her satır bir argüman; boş satırlar atlanır, boşluklar korunur. */
export function parseArgs(text: string): string[] {
  return text.replace(/\r\n?/g, "\n").split("\n").filter((line) => line.length > 0);
}

export function formatArgs(args: readonly string[]): string {
  return args.join("\n");
}

export function formatInterval(seconds: number, copy: RoutinesCopy): string {
  if (seconds % 86400 === 0) return copy.gun(seconds / 86400);
  if (seconds % 3600 === 0) return copy.saat(seconds / 3600);
  if (seconds % 60 === 0) return copy.dakika(seconds / 60);
  return copy.saniye(seconds);
}

export function scheduleLabel(r: Pick<Routine, "schedule" | "interval_s" | "cron" | "run_at">, copy: RoutinesCopy): string {
  if (r.schedule === "interval") return `${copy.aralik} · ${formatInterval(r.interval_s ?? 0, copy)}`;
  if (r.schedule === "cron") return `${copy.cron} · ${r.cron ?? ""}`;
  return r.run_at ? `${copy.tek} · ${formatWhenShort(r.run_at, copy)}` : copy.tek;
}

export function actionLabel(r: Pick<Routine, "action" | "command" | "args" | "profile">, copy: RoutinesCopy): string {
  if (r.action === "agent") return `${copy.ajan} · ${r.profile ?? ""}`;
  const args = r.args ?? [];
  const tail = args.length > 0 ? ` ${args.join(" ")}` : "";
  return `${copy.komut} · ${r.command ?? ""}${tail}`;
}

export function runStatusLabel(status: RoutineRunStatus | null | undefined, copy: RoutinesCopy): string {
  return status ? copy.durumlar[status] ?? status : copy.hicCalismadi;
}

export function statusTone(r: Pick<Routine, "running" | "enabled" | "last_status">): "accent" | "green" | "red" | "gray" {
  if (r.running || r.last_status === "running") return "accent";
  if (!r.enabled) return "gray";
  if (r.last_status === "ok") return "green";
  if (r.last_status === "error" || r.last_status === "timeout") return "red";
  return "gray";
}

/** datetime-local değeri (yerel) ↔ Unix ms. Boş/geçersiz → null. */
export function toDatetimeLocal(ms: number | null | undefined): string {
  if (!ms || ms <= 0) return "";
  const d = new Date(ms);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function fromDatetimeLocal(value: string): number | null {
  if (!value) return null;
  const ms = new Date(value).getTime();
  return Number.isFinite(ms) && ms >= 0 ? ms : null;
}

export function formatWhenShort(ms: number | null | undefined, copy: RoutinesCopy): string {
  if (!ms || ms <= 0) return copy.planliDegil;
  try {
    return new Date(ms).toLocaleString(copy.dil === "en" ? "en-GB" : "tr-TR", {
      year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
    });
  } catch {
    return new Date(ms).toISOString().slice(0, 16).replace("T", " ");
  }
}

export function summarizeOutput(text: string | null | undefined, max = 240): string {
  const clean = (text ?? "").replace(/\s+/g, " ").trim();
  if (clean.length <= max) return clean;
  return `${clean.slice(0, Math.max(0, max - 1)).trimEnd()}…`;
}

export function sortRoutines(list: readonly Routine[]): Routine[] {
  return [...list].sort((a, b) => Number(b.enabled) - Number(a.enabled) || b.updated_at - a.updated_at || a.name.localeCompare(b.name, "tr-TR"));
}

export function lastRunOf(runs: readonly RoutineRun[]): RoutineRun | null {
  return runs.length > 0 ? runs[0] : null;
}

export function isBusyError(e: unknown): boolean {
  return (e as { code?: string } | null)?.code === "busy";
}
