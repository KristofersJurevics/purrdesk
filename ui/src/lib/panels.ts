// Durum sayfaları (ana ekrandan açılan görev panosu, limit, otomasyon). v3 (20.12.2026): ayrı "Paneller" sayfası
// kalktı; uygulama yalnız kodlama/ajan işine odaklı. "Bugün" ve "Vault inbox" panelleri çıkarıldı (inbox notu kısayolla açılır).
import type { Route } from "./route";
import { t } from "./dil";

export type PanelId =
  | "agents" | "projects" | "tasks" | "automation" | "limit";

export interface PanelDef {
  id: PanelId;
  title: string;
  /** Daemon'dan bugün veri gelen paneller canlıdır; diğerleri "henüz bağlı değil". */
  live: boolean;
  caption: string;
  route: Route;
}

export const PANELS: PanelDef[] = [
  { id: "agents", title: t("Ajanlar ve terminaller", "Agents and terminals"), live: true, caption: t("Çalışan ajanlar, açık terminaller", "Running agents, open terminals"), route: { view: "terminals" } },
  { id: "projects", title: t("Projeler", "Projects"), live: true, caption: t("Aktif ve pasif projeler", "Active and inactive projects"), route: { view: "projects" } },
  { id: "tasks", title: t("Görev panosu", "Task board"), live: true, caption: t("Ajanlara verilmiş açık işler", "Open work given to agents"), route: { view: "panel", panelId: "tasks" } },
  { id: "limit", title: t("Limit durumu", "Limit status"), live: true, caption: t("Beş saatlik ve haftalık kullanım", "Five-hour and weekly usage"), route: { view: "panel", panelId: "limit" } },
  { id: "automation", title: t("Otomasyon sağlığı", "Automation health"), live: true, caption: t("Zamanlanmış rutinlerin son durumu", "Latest state of scheduled routines"), route: { view: "routines" } },
];

export const panelById = (id: string | null | undefined): PanelDef | undefined => PANELS.find((p) => p.id === id);

/**
 * W1-C: toplayıcı panellerinin kendi sayfaları (#/paneller/<id>/<sekme>). `panel` = daemon'daki panel adı;
 * sekmeler veriden gelir (haber kategorileri, piyasa grupları), panel.toml'da düzenlenir.
 */
export interface DataPageDef { id: string; title: string; panel: string; caption: string }
export const DATA_PAGES: DataPageDef[] = [];
export const dataPageById = (id: string | null | undefined): DataPageDef | undefined => DATA_PAGES.find((d) => d.id === id);
