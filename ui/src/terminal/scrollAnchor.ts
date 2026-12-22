// Kaydırma çıpası: ekran tampondan yeniden kurulunca (sayfa değişimi, yeniden bağlanma, resync) satır numaraları
// değişir ve xterm dibe iner. Okunan yer, görünen ilk satırların metniyle bulunur; bulunamazsa dibe uzaklık korunur.
// Metin yalnız bellekte durur.
import type { Terminal } from "@xterm/xterm";

const LINES = 4;

export interface ScrollAnchor {
  lines: string[];
  /** Görünümün dibe uzaklığı (satır). */
  fromBottom: number;
}

const lineAt = (term: Terminal, y: number): string => term.buffer.active.getLine(y)?.translateToString(true) ?? "";

/** Kullanıcı yukarı kaydırdıysa okunan yer; dipteyse ya da tam ekran uygulamadaysa (alternatif tampon) null. */
export function captureAnchor(term: Terminal): ScrollAnchor | null {
  const buf = term.buffer.active;
  if (buf.type !== "normal" || buf.viewportY >= buf.baseY) return null;
  return {
    lines: Array.from({ length: LINES }, (_, i) => lineAt(term, buf.viewportY + i)),
    fromBottom: buf.baseY - buf.viewportY,
  };
}

/** Çıpanın yeni tampondaki satırı: aynı satır grubu birden çok yerdeyse beklenen yere en yakını. */
export function findAnchor(term: Terminal, anchor: ScrollAnchor): number {
  const { baseY } = term.buffer.active;
  const expected = Math.max(0, baseY - anchor.fromBottom);
  if (anchor.lines.every((l) => l === "")) return expected;
  const matches = (y: number) => anchor.lines.every((l, i) => lineAt(term, y + i) === l);
  for (let d = 0; d <= baseY; d++) {
    // Çıkış sürdüyse okunan yer yukarı kaymıştır: eşit uzaklıkta önce yukarısı.
    if (expected - d >= 0 && matches(expected - d)) return expected - d;
    if (expected + d <= baseY && matches(expected + d)) return expected + d;
  }
  return expected;
}

export function applyAnchor(term: Terminal, anchor: ScrollAnchor): void {
  if (term.buffer.active.type !== "normal") return;
  term.scrollToLine(findAnchor(term, anchor));
}
