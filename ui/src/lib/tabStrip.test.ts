import { describe, expect, it } from "vitest";
import { revealTab, wheelTabs } from "./tabStrip";

const list = (over: object) => ({ scrollLeft: 0, clientWidth: 400, scrollWidth: 2000, ...over }) as unknown as HTMLElement;
const box = (offsetLeft: number, offsetWidth = 120) => ({ offsetLeft, offsetWidth }) as unknown as HTMLElement;

describe("sekme şeridi", () => {
  it("dışarıda kalan seçili sekme görünür yapılır, görünen sekme şeridi oynatmaz", () => {
    const l = list({});
    revealTab(l, box(100));
    expect(l.scrollLeft).toBe(0);
    revealTab(l, box(900));
    expect(l.scrollLeft).toBe(900 + 120 + 24 - 400);
    revealTab(l, box(300));
    expect(l.scrollLeft).toBe(276);
    revealTab(l, box(0));
    expect(l.scrollLeft).toBe(0);
  });
  it("şeritten geniş sekmenin başı görünür", () => {
    const l = list({});
    revealTab(l, box(800, 600));
    expect(l.scrollLeft).toBe(776);
  });
  it("dikey tekerlek yana kaydırır; Ctrl, yatay hareket ve taşmayan şerit dokunulmaz", () => {
    const l = list({});
    const w = (o: object) => wheelTabs({ deltaX: 0, deltaY: 100, deltaMode: 0, ctrlKey: false, shiftKey: false, currentTarget: l, ...o });
    w({});
    expect(l.scrollLeft).toBe(100);
    w({ ctrlKey: true });
    w({ deltaX: 200 });
    expect(l.scrollLeft).toBe(100);
    w({ deltaY: -3, deltaMode: 1 });
    expect(l.scrollLeft).toBe(52);
    const kisa = list({ scrollWidth: 400 });
    w({ currentTarget: kisa });
    expect(kisa.scrollLeft).toBe(0);
  });
});
