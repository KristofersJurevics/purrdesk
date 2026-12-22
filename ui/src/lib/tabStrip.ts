// Taşan sekme şeridi: seçili sekme görünür kalır, fare tekerleği şeridi yana kaydırır (kaydırma çubuğu gizli).
// Yalnız şeridin kendi scrollLeft'i değişir; scrollIntoView üst kapları da oynatabildiği için kullanılmaz.

/** Seçili sekmenin iki yanında komşusundan görünen pay (px): daha fazla sekme olduğu belli olur. */
const PEEK = 24;

export function revealTab(list: HTMLElement, box: HTMLElement): void {
  const left = box.offsetLeft - PEEK;
  const right = box.offsetLeft + box.offsetWidth + PEEK;
  if (left < list.scrollLeft) list.scrollLeft = Math.max(0, left);
  else if (right > list.scrollLeft + list.clientWidth) {
    // Sekme şeritten genişse başı görünsün.
    list.scrollLeft = Math.min(right - list.clientWidth, Math.max(0, left));
  }
}

/** Dikey tekerlek şeridi yana kaydırır; Ctrl (yakınlaştırma) ve zaten yatay olan hareket olduğu gibi kalır. */
export function wheelTabs(e: Pick<WheelEvent, "deltaX" | "deltaY" | "deltaMode" | "ctrlKey" | "shiftKey"> & { currentTarget: EventTarget & HTMLElement }): void {
  if (e.ctrlKey || e.shiftKey || !e.deltaY || Math.abs(e.deltaX) >= Math.abs(e.deltaY)) return;
  const el = e.currentTarget;
  if (el.scrollWidth <= el.clientWidth) return;
  el.scrollLeft += e.deltaMode === 1 ? e.deltaY * 16 : e.deltaMode === 2 ? e.deltaY * el.clientWidth : e.deltaY;
}
