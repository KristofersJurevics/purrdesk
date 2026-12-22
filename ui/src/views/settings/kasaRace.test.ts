// @vitest-environment jsdom
// Kasa araması: geç gelen eski sorgu yanıtı yeni sorgunun sonucunu ezmez.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useStore } from "../../lib/store";
import type { KasaStatus } from "../../lib/protocol.gen";

let listImpl: (q: string) => Promise<unknown>;
vi.mock("../../app/actions/kasaActions", () => ({
  cleanPath: (p: string) => p,
  importSummary: () => "",
  kasaApprove: vi.fn(async () => undefined),
  kasaCopy: vi.fn(async () => ({ clear_after_s: 1 })),
  kasaDelete: vi.fn(async () => undefined),
  kasaDeleteSource: vi.fn(async () => undefined),
  kasaErrorText: (_e: unknown, fallback: string) => fallback,
  kasaForgetDevice: vi.fn(async () => undefined),
  kasaImport: vi.fn(async () => ({})),
  kasaList: (q: string) => listImpl(q),
  kasaLock: vi.fn(async () => undefined),
  kasaRevoke: vi.fn(async () => undefined),
  kasaSettings: vi.fn(async () => undefined),
  kasaSetup: vi.fn(async () => undefined),
  kasaStatus: vi.fn(async () => null),
  kasaUnlock: vi.fn(async () => undefined),
  kasaUnlockRemembered: vi.fn(async () => undefined),
  locksAtText: () => "",
}));

const { KasaSection, KASA_SEARCH_DEBOUNCE_MS } = await import("./KasaSection");
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const unlocked: KasaStatus = {
  exists: true, unlocked: true, entry_count: 1, remembered: false, idle_minutes: 15, clipboard_seconds: 20,
  locks_at: 1_000_000, retry_after_ms: 0, recovered: false, rollback: false, source_pending: false,
};
const entry = (id: string, name: string) => ({
  id, name, site: `${id}.example`, host: `${id}.example`, username: null, folder: null, approved: true,
});

type Resolver = (v: unknown) => void;
const wait = (ms: number) => act(async () => { await new Promise((r) => setTimeout(r, ms)); });

beforeEach(() => {
  useStore.setState({ kasa: unlocked, conn: "online" });
  Object.assign(useStore.getInitialState(), useStore.getState());
});

afterEach(() => {
  document.body.innerHTML = "";
  vi.restoreAllMocks();
});

describe("KasaSection arama yarışı", () => {
  it("geç gelen eski sorgu sonucu yeni sorgunun listesini ezmez", async () => {
    const pending = new Map<string, Resolver>();
    listImpl = (q) => new Promise((resolve) => { pending.set(q, resolve); });
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);
    await act(async () => { root.render(createElement(KasaSection)); });
    await wait(KASA_SEARCH_DEBOUNCE_MS + 30);
    await act(async () => { pending.get("")?.({ entries: [entry("bos", "KAYIT-BOS")], total: 1, approvals: [] }); });
    await wait(10);
    expect(host.textContent).toContain("KAYIT-BOS");

    const input = host.querySelector<HTMLInputElement>('input[aria-label="Kasada ara"]')!;
    const type = async (value: string) => {
      await act(async () => {
        const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
        setter.call(input, value);
        input.dispatchEvent(new Event("input", { bubbles: true }));
      });
    };
    await type("a");
    await wait(KASA_SEARCH_DEBOUNCE_MS + 30);
    expect(pending.has("a")).toBe(true);
    await type("ab");
    await wait(KASA_SEARCH_DEBOUNCE_MS + 30);
    expect(pending.has("ab")).toBe(true);

    // Yeni sorgu ("ab") önce döner, eski ("a") sonra döner.
    await act(async () => { pending.get("ab")?.({ entries: [entry("ab", "YENI-SONUC")], total: 1, approvals: [] }); });
    await wait(10);
    expect(host.textContent).toContain("YENI-SONUC");
    await act(async () => { pending.get("a")?.({ entries: [entry("a", "ESKI-SONUC")], total: 1, approvals: [] }); });
    await wait(10);
    expect(host.textContent).toContain("YENI-SONUC");
    expect(host.textContent).not.toContain("ESKI-SONUC");

    act(() => root.unmount());
  });
});
