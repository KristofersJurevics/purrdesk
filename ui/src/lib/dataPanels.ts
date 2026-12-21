// F3-1: toplayıcı panelleri (data/panels/<ad>.json) için saf yardımcılar. Sözleşme: docs/paneller.md.
import type { DataPanel } from "./protocol.gen";
import { uiLocale, t as L } from "./dil";

const ROW_CAP = 8;
const TEXT_CAP = 160;

/** Daemon bayatlığı olayla bildirir; olay gelmese de istemci saatine göre bayatlar (Ö14: yalnız o kart). */
export function panelStale(panel: DataPanel, nowMs: number): boolean {
  if (panel.stale !== false || panel.generated_at == null) return true;
  return nowMs - panel.generated_at > panel.stale_after_s * 1000;
}

export function upsertPanel(list: DataPanel[], panel: DataPanel): DataPanel[] {
  return list.some((p) => p.name === panel.name) ? list.map((p) => (p.name === panel.name ? panel : p)) : [...list, panel];
}

const isObj = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null && !Array.isArray(x);

function short(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "string") return value.length > TEXT_CAP ? `${value.slice(0, TEXT_CAP - 1)}…` : value;
  if (typeof value === "number") return Number.isFinite(value) ? new Intl.NumberFormat(uiLocale()).format(value) : "—";
  if (typeof value === "boolean") return value ? L("evet", "yes") : L("hayır", "no");
  if (Array.isArray(value)) return `${value.length} ${L("öğe", "items")}`;
  return `${Object.keys(value as object).length} alan`;
}

/** Görünümü kayıtlı olmayan panel için düz anahtar/değer satırları (en çok 8). Metin olarak basılır, HTML değil. */
export function panelEntries(data: unknown): Array<[string, string]> {
  if (!isObj(data)) return [];
  return Object.entries(data).slice(0, ROW_CAP).map(([k, v]) => [k, short(v)]);
}

export function formatPanelTime(ms: number | null | undefined): string {
  if (ms == null || !Number.isFinite(ms)) return "";
  return new Intl.DateTimeFormat(uiLocale(), { hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date(ms));
}
