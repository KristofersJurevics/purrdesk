// Kısayol yöneticisi (plan §6.4): tek tablo; paletteki ipuçları da buradan okunur.
import { t } from "./dil";
export interface Shortcut {
  id: string;
  combo: string; // "Ctrl+Shift+T" biçimi
  label: string;
}

export const SHORTCUTS: Shortcut[] = [
  { id: "palette", combo: "Ctrl+K", label: t("Komut paleti", "Command palette") },
  { id: "project", combo: "Ctrl+1..9", label: t("Projeye git", "Go to project") },
  { id: "tab.next", combo: "Ctrl+Tab", label: t("Sonraki sekme", "Next tab") },
  { id: "tab.prev", combo: "Ctrl+Shift+Tab", label: t("Önceki sekme", "Previous tab") },
  { id: "terminal.new", combo: "Ctrl+Shift+T", label: t("Yeni terminal", "New terminal") },
  { id: "split", combo: "Ctrl+\\", label: t("Yan yana böl", "Split side by side") },
  { id: "pane.next", combo: "Ctrl+Shift+ArrowRight", label: t("Sonraki bölme", "Next pane") },
  { id: "pane.prev", combo: "Ctrl+Shift+ArrowLeft", label: t("Önceki bölme", "Previous pane") },
  { id: "terminal.close", combo: "Ctrl+Shift+W", label: t("Terminali kapat", "Close terminal") },
  { id: "aside", combo: "Ctrl+B", label: t("Yan sütun", "Side column") },
  { id: "attention", combo: "Ctrl+Shift+A", label: t("Dikkat isteyen ajana git", "Go to agent needing attention") },
  { id: "chat.toggle", combo: "Ctrl+Shift+M", label: t("Sohbet görünümünü aç/kapat (deneysel)", "Toggle chat view (experimental)") },
];

export const comboOf = (id: string) => SHORTCUTS.find((s) => s.id === id)?.combo ?? "";

/** Klavye olayını "Ctrl+Shift+T" biçimine çevirir; yalnız Ctrl'li birleşimler. */
export function eventCombo(e: Pick<KeyboardEvent, "ctrlKey" | "shiftKey" | "altKey" | "metaKey" | "key">): string | null {
  if (!e.ctrlKey || e.altKey || e.metaKey) return null;
  const key = e.key.length === 1 ? e.key.toUpperCase() : e.key;
  if (["Control", "Shift", "Alt", "Meta"].includes(key)) return null;
  return `Ctrl+${e.shiftKey ? "Shift+" : ""}${key}`;
}

/** Birleşimi kısayol kimliğine çevirir; `arg` Ctrl+1..9 için rakamdır. */
export function resolveShortcut(combo: string): { id: string; arg?: number } | null {
  const digit = /^Ctrl\+([1-9])$/.exec(combo);
  if (digit) return { id: "project", arg: Number(digit[1]) };
  const hit = SHORTCUTS.find((s) => s.combo === combo);
  return hit ? { id: hit.id } : null;
}

export interface ShortcutContext {
  view: string;
  paletteOpen: boolean;
  noteOpen: boolean;
  launchOpen: boolean;
  /** Herhangi bir modal/pencere açık (isAnyOverlayOpen). */
  anyOverlayOpen?: boolean;
  /** Terminal kapatma onayı açık (isCloseConfirmOpen). */
  closeConfirmOpen?: boolean;
}

/** Genel kısayol şu an çalışabilir mi? Palet her zaman serbest; yan sütun yalnız proje görünümünde; diyalog açıkken diğerleri engelli. */
export function shortcutAllowed(id: string, c: ShortcutContext): boolean {
  if (id === "palette") return true;
  if (c.paletteOpen || c.noteOpen || c.launchOpen || c.anyOverlayOpen || c.closeConfirmOpen) return false;
  return id === "aside" ? c.view === "project" : true;
}
