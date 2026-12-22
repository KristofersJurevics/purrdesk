import { afterEach, describe, expect, it, vi } from "vitest";
import { soldur } from "./cikis";

function kur(reduce: boolean) {
  const eklenen: unknown[] = [];
  vi.stubGlobal("document", { documentElement: { dataset: reduce ? { reduceMotion: "true" } : {} } });
  vi.stubGlobal("window", {});
  vi.stubGlobal("HTMLInputElement", class {});
  vi.stubGlobal("HTMLTextAreaElement", class {});
  let bitir: () => void = () => undefined;
  const kopya = {
    dataset: {} as Record<string, string>, attrs: {} as Record<string, string>, inert: false, silindi: false,
    querySelectorAll: () => [], removeAttribute: vi.fn(), setAttribute(k: string, v: string) { this.attrs[k] = v; },
    animate: () => ({ finished: new Promise<void>((r) => { bitir = r; }) }), remove() { this.silindi = true; },
  };
  const el = { isConnected: false, cloneNode: () => kopya };
  const host = { isConnected: true, appendChild: (n: unknown) => eklenen.push(n) };
  return { eklenen, kopya, el, host, bitir: () => bitir() };
}

describe("kapanış kopyası", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("kopya erişilemez olur ve hareket bitince silinir", async () => {
    const k = kur(false);
    soldur(k.el as unknown as Element, k.host as unknown as HTMLElement);
    await Promise.resolve();
    expect(k.eklenen).toEqual([k.kopya]);
    expect(k.kopya.inert).toBe(true);
    expect(k.kopya.attrs["aria-hidden"]).toBe("true");
    expect(k.kopya.removeAttribute).toHaveBeenCalledWith("role");
    k.bitir();
    await new Promise((r) => setTimeout(r, 0));
    expect(k.kopya.silindi).toBe(true);
  });

  it("öğe hâlâ sayfadaysa ya da hareket azaltılmışsa kopya yok", async () => {
    const a = kur(false);
    a.el.isConnected = true;
    soldur(a.el as unknown as Element, a.host as unknown as HTMLElement);
    await Promise.resolve();
    expect(a.eklenen).toEqual([]);
    const b = kur(true);
    soldur(b.el as unknown as Element, b.host as unknown as HTMLElement);
    await Promise.resolve();
    expect(b.eklenen).toEqual([]);
  });
});
