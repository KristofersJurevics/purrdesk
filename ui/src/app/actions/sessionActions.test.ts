import { beforeEach, describe, expect, it, vi } from "vitest";

const request = vi.fn();
vi.mock("../connection", () => ({ client: { request: (...a: unknown[]) => request(...a) } }));

const { useStore } = await import("../../lib/store");
const { setSetting } = await import("./sessionActions");

describe("setSetting geri alma", () => {
  beforeEach(() => {
    request.mockReset();
    useStore.setState({ settings: { a: 1, b: 1 } });
  });

  it("başarısız istek yalnız kendi anahtarını geri alır, arada değişen başka ayarı korur", async () => {
    let failA: (e: Error) => void = () => undefined;
    request.mockImplementation((_m: string, p: { key: string }) =>
      p.key === "a" ? new Promise((_, rej) => { failA = rej; }) : Promise.resolve({}),
    );
    const pa = setSetting("a", 2);
    await setSetting("b", 2);
    failA(new Error("x"));
    await expect(pa).rejects.toThrow("x");
    expect(useStore.getState().settings).toEqual({ a: 1, b: 2 });
  });

  it("önceden olmayan anahtar hata olunca silinir", async () => {
    request.mockRejectedValue(new Error("y"));
    await expect(setSetting("c", true)).rejects.toThrow("y");
    expect("c" in useStore.getState().settings).toBe(false);
  });
});
