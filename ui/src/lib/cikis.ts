// Kapanış hareketi (v5): React öğeyi hemen kaldırır, yerine tıklanamayan kısa ömürlü bir kopya solar.
// Böylece durum makineleri, odak iadesi ve diyalog yığını değişmez; kapanış beklenmez.
const CIKIS_MS = 120;

function hareketKapali(): boolean {
  return document.documentElement.dataset.reduceMotion === "true"
    || (typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
}

/** `el` DOM'dan gerçekten kalktıysa kopyasını `host` içinde soldurur. Kopya ekran okuyucuya ve odağa kapalıdır. */
export function soldur(el: Element | null, host: HTMLElement | null, olcek = 1): void {
  if (!el || !host || typeof el.cloneNode !== "function" || typeof queueMicrotask !== "function") return;
  queueMicrotask(() => {
    if (el.isConnected || !host.isConnected || hareketKapali()) return;
    const kopya = el.cloneNode(true) as HTMLElement;
    if (typeof kopya.animate !== "function") return;
    for (const n of [kopya, ...kopya.querySelectorAll<HTMLElement>("[id], [data-testid], [role], [aria-modal], input, textarea")]) {
      n.removeAttribute("id");
      n.removeAttribute("data-testid");
      n.removeAttribute("role");
      n.removeAttribute("aria-modal");
      // Yazılmış değer (ör. kasa parolası) kopyada kalmasın.
      if (n instanceof HTMLInputElement || n instanceof HTMLTextAreaElement) n.value = "";
    }
    kopya.setAttribute("aria-hidden", "true");
    kopya.inert = true;
    kopya.dataset.cikis = "";
    host.appendChild(kopya);
    const sil = () => kopya.remove();
    kopya.animate([{ opacity: 1, scale: "1" }, { opacity: 0, scale: String(olcek) }], { duration: CIKIS_MS, easing: "ease-in", fill: "forwards" })
      .finished.then(sil, sil);
  });
}
