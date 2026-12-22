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

  it("açılırken yazılan tuşlar bekler ve sırayla gider; bağlantı koptuktan sonra yazılan gitmez", async () => {
    vi.useFakeTimers();
    class Fake {
      static OPEN = 1;
      static all: Fake[] = [];
      readyState = 0;
      binaryType = "";
      sent: string[] = [];
      onopen: (() => void) | null = null;
      onclose: (() => void) | null = null;
      onmessage: ((e: { data: unknown }) => void) | null = null;
      constructor() { Fake.all.push(this); }
      send(d: string | Uint8Array) { this.sent.push(typeof d === "string" ? "metin" : new TextDecoder().decode(d)); }
      close() { this.readyState = 3; }
      ready() { this.readyState = 1; this.onopen?.(); }
      data() { this.onmessage?.({ data: new ArrayBuffer(2) }); }
    }
    vi.stubGlobal("WebSocket", Fake);
    const handlers = { onState: () => undefined, onData: () => undefined } as unknown as TermHandlers;
    const sock = new TermSocket("t1", async () => ({ port: 1, token: "x" }) as never, handlers, { cols: 80, rows: 24 });
    sock.start();
    sock.type("e");
    await vi.advanceTimersByTimeAsync(0);
    const first = Fake.all[0];
    first.ready();
    sock.type("c");
    expect(first.sent).toEqual(["metin"]);
    first.data();
    sock.type("ho");
    expect(first.sent).toEqual(["metin", "e", "c", "ho"]);
    sock.reattach(); // ekran tampondan yeniden kurulurken yazılan da kaybolmaz
    sock.type("x");
    await vi.advanceTimersByTimeAsync(0);
    Fake.all[1].ready();
    Fake.all[1].data();
    expect(Fake.all[1].sent).toEqual(["metin", "x"]);
    Fake.all[1].readyState = 3;
    Fake.all[1].onclose?.();
    sock.type("rm\r");
    await vi.advanceTimersByTimeAsync(5_000);
    Fake.all[2].ready();
    Fake.all[2].data();
    expect(Fake.all[2].sent).toEqual(["metin"]);
    sock.dispose();
    vi.unstubAllGlobals();
  });
});
