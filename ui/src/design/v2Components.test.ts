// Tasarım v2 yeni bileşen ve yardımcı testleri: NeedsYouSection, RetainedPaneHost, lazyWithRetry, tema 2-rAF geçişi.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NeedsYouSection, partitionNeedsYou } from "../components/NeedsYouSection";
import { RetainedPaneHost } from "../components/RetainedPaneHost";
import { isChunkLoadError, loadWithRetry, RELOAD_WINDOW_MS } from "../lib/lazyWithRetry";
import type { AttentionItem } from "../lib/protocol.gen";
import { THEME_TRANSITION_CLASS, applyTheme } from "../lib/theme";
import { useStore } from "../lib/store";

const mkAttn = (session_id: string, state: AttentionItem["state"], since = 1000): AttentionItem => ({
  session_id,
  state,
  since,
  project_id: null,
  terminal_id: null,
});

describe("NeedsYouSection (onay öncelikli katlama)", () => {
  it("onayları (permission) her zaman üstte ayırır ve 5'ten fazla diğer öğe olsa bile katlamaz", () => {
    const items: AttentionItem[] = [
      ...Array.from({ length: 7 }, (_, i) => mkAttn(`turn-${i}`, "your_turn", 100 + i)),
      mkAttn("perm-1", "permission", 500),
      mkAttn("perm-2", "permission", 600),
    ];
    const { approvals, others } = partitionNeedsYou(items);
    expect(approvals.map((a) => a.session_id)).toEqual(["perm-1", "perm-2"]);
    expect(others).toHaveLength(7);

    useStore.setState({ agents: [], terminals: [], projects: [], settings: {} });
    const html = renderToStaticMarkup(createElement(NeedsYouSection, { items }));
    expect(html).toContain('data-approval="true"');
    expect(html).toContain("2 bekleyen daha göster");
  });
});

describe("RetainedPaneHost", () => {
  it("tüm panelleri DOM'da tutar ve yalnızca aktif olmayanları hidden ile gizler", () => {
    const html = renderToStaticMarkup(
      createElement(RetainedPaneHost, {
        activeId: "p2",
        panes: [
          { id: "p1", render: () => createElement("span", null, "birinci") },
          { id: "p2", render: () => createElement("span", null, "ikinci") },
        ],
      }),
    );
    expect(html).toContain("birinci");
    expect(html).toContain("ikinci");
    expect(html).toContain('data-pane-id="p1" data-active="false" hidden=""');
    expect(html).toContain('data-pane-id="p2" data-active="true"');
  });
});

describe("lazyWithRetry / loadWithRetry", () => {
  it("geçici hatadan sonra yeniden dener ve chunk hatasını tanır", async () => {
    expect(isChunkLoadError(new Error("Failed to fetch dynamically imported module: /x.js"))).toBe(true);
    expect(isChunkLoadError(new Error("Network timeout"))).toBe(false);

    let calls = 0;
    const res = await loadWithRetry(async () => {
      calls += 1;
      if (calls < 2) throw new Error("transient");
      return { ok: true };
    }, { retries: 2, delayMs: 1 });
    expect(res).toEqual({ ok: true });
    expect(calls).toBe(2);
  });

  it("chunk yenileme hatasında belge başına en fazla 2 reload tetikler", async () => {
    const reloads = vi.fn();
    const store = new Map<string, string>();
    vi.stubGlobal("sessionStorage", {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => { store.set(k, v); },
    });

    for (let i = 0; i < 3; i += 1) {
      await expect(
        loadWithRetry(
          async () => { throw new Error("Loading chunk 42 failed"); },
          { retries: 0, storageKey: "test.reloads", onReload: reloads },
        ),
      ).rejects.toThrow("Loading chunk 42 failed");
    }
    expect(reloads).toHaveBeenCalledTimes(2);
    vi.unstubAllGlobals();
  });

  it("başka bir chunk'ın başarılı yüklenmesi sayacı sıfırlamaz (sonsuz yenileme döngüsü yok)", async () => {
    const reloads = vi.fn();
    const store = new Map<string, string>();
    vi.stubGlobal("sessionStorage", {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => { store.set(k, v); },
    });
    const opts = { retries: 0, storageKey: "test.dongu", onReload: reloads };
    for (let sayfa = 0; sayfa < 6; sayfa += 1) {
      await loadWithRetry(async () => ({ ok: true }), opts);
      await expect(loadWithRetry(async () => { throw new Error("Loading chunk 7 failed"); }, opts)).rejects.toThrow();
    }
    expect(reloads).toHaveBeenCalledTimes(2);
    vi.unstubAllGlobals();
  });

  it("son yenilemeden 5 dakika sonra sayaç yeniden başlar", async () => {
    const reloads = vi.fn();
    const store = new Map<string, string>();
    vi.stubGlobal("sessionStorage", {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => { store.set(k, v); },
    });
    store.set("test.pencere", `2:${Date.now() - RELOAD_WINDOW_MS - 1000}`);
    await expect(
      loadWithRetry(async () => { throw new Error("Loading chunk 9 failed"); },
        { retries: 0, storageKey: "test.pencere", onReload: reloads }),
    ).rejects.toThrow();
    expect(reloads).toHaveBeenCalledTimes(1);
    vi.unstubAllGlobals();
  });
});

describe("tema geçişinde 2 rAF koruması", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("applyTheme tema değişince .theme-transition-disabled ekler ve 2 rAF sonra kaldırır", () => {
    const classes = new Set<string>();
    const rafQueue: FrameRequestCallback[] = [];
    vi.stubGlobal("document", {
      documentElement: {
        dataset: { theme: "dark" },
        classList: {
          add: (c: string) => classes.add(c),
          remove: (c: string) => classes.delete(c),
        },
      },
    });
    vi.stubGlobal("window", { dispatchEvent: vi.fn() });
    vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => {
      rafQueue.push(cb);
      return rafQueue.length;
    });

    applyTheme("light");
    expect(classes.has(THEME_TRANSITION_CLASS)).toBe(true);
    expect(rafQueue).toHaveLength(1);
    rafQueue.shift()!(0);
    expect(classes.has(THEME_TRANSITION_CLASS)).toBe(true);
    expect(rafQueue).toHaveLength(1);
    rafQueue.shift()!(16);
    expect(classes.has(THEME_TRANSITION_CLASS)).toBe(false);
  });
});
