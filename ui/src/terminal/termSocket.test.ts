import { afterEach, describe, expect, it, vi } from "vitest";
import { TermSocket, type TermHandlers } from "./termSocket";

afterEach(() => vi.useRealTimers());

describe("terminal soketi", () => {
  it("daemon bilgisi alınamıyorsa ilk denemede de çevrimdışı görünür ve yeniden dener", async () => {
    vi.useFakeTimers();
    const states: string[] = [];
    const handlers = { onState: (s: string) => states.push(s) } as unknown as TermHandlers;
    let asked = 0;
    const sock = new TermSocket("t1", async () => { asked += 1; return null; }, handlers, { cols: 80, rows: 24 });
    sock.start();
    await vi.advanceTimersByTimeAsync(0);
    expect(sock.current).toBe("offline");
    expect(states.at(-1)).toBe("offline");
    await vi.advanceTimersByTimeAsync(60_000);
    expect(asked).toBeGreaterThan(1);
    sock.dispose();
  });
});
