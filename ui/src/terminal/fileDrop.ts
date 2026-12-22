// Pencereye bırakılan dosyaların yolu, altındaki terminale ya da sohbet kutusuna yazılır (Enter basılmaz; dosya okunmaz).
import { chatInserters } from "./chatView";
import { pasteToTerminal } from "./termPool";

export interface DropPoint { x: number; y: number }

const PLAIN = /^[\p{L}\p{N}\\/:._+@-]+$/u;

/** Yollar boşlukla ayrılır; gerekirse tırnaklanır. `$` ve ters tırnak PowerShell'de çift tırnak içinde de açılır: tek tırnak kullanılır. */
export function pathsText(paths: readonly string[]): string {
  // eslint-disable-next-line no-control-regex
  const safe = paths.filter((p) => p && !/[\u0000-\u001f\u007f]/.test(p));
  if (safe.length === 0) return "";
  return safe.map((p) => (PLAIN.test(p) ? p : /[$`]/.test(p) ? `'${p.replace(/'/g, "''")}'` : `"${p}"`)).join(" ") + " ";
}

/** Fiziksel pikselle verilen noktadaki hedef; üstte pencere ya da menü varsa hedef yoktur. */
export function dropTarget(at: DropPoint, doc: Document = document, ratio = window.devicePixelRatio || 1): { el: HTMLElement; id: string; chat: boolean } | null {
  const hit = doc.elementFromPoint(at.x / ratio, at.y / ratio);
  const chat = hit?.closest<HTMLElement>("[data-chat-term]");
  if (chat) return { el: chat, id: chat.dataset.chatTerm!, chat: true };
  const term = hit?.closest<HTMLElement>("[data-term]");
  return term ? { el: term, id: term.dataset.term!, chat: false } : null;
}

let marked: HTMLElement | null = null;
export function markDropTarget(el: HTMLElement | null): void {
  if (marked === el) return;
  marked?.removeAttribute("data-drop");
  el?.setAttribute("data-drop", "");
  marked = el;
}

export function dropFiles(paths: readonly string[], at: DropPoint): boolean {
  markDropTarget(null);
  const target = dropTarget(at);
  const text = pathsText(paths);
  if (!target || !text) return false;
  if (!target.chat) return pasteToTerminal(target.id, text);
  const insert = chatInserters.get(target.id);
  insert?.(text);
  return insert !== undefined;
}
