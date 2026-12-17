// F3-1 (Dk6) panel görünümü kaydı. Yeni panel: `panels/<ad>/` + (isterse) buraya tek satır `"<ad>": Görünüm`.
// Kayıtsız panel genel anahtar/değer görünümüyle çalışır (Ö15: kayıt zorunlu değil).
import type { ComponentType } from "react";
import type { DataPanel } from "../../lib/protocol.gen";

export type PanelView = ComponentType<{ panel: DataPanel; stale: boolean }>;

export const PANEL_VIEWS: Record<string, PanelView | null> = {};

export const panelView = (name: string): PanelView | null | undefined =>
  Object.prototype.hasOwnProperty.call(PANEL_VIEWS, name) ? PANEL_VIEWS[name] : undefined;
