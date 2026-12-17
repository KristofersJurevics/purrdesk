// Paneller yönlendirme ve üst/yan çubuk gezinme testleri.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { hashToRoute, routeToHash } from "../../lib/route";
import { useStore } from "../../lib/store";
import type { Store } from "../../lib/store";

vi.mock("../../app/connection", () => ({ client: { request: vi.fn(() => Promise.resolve({})) } }));
vi.mock("../../terminal/TerminalView", () => ({ TerminalView: () => null }));
const { Sidebar, TopBar } = await import("../../components/Shell");

const syncStore = (patch: Partial<Store>) => {
  useStore.setState(patch);
  Object.assign(useStore.getInitialState(), useStore.getState());
};

beforeEach(() => {
  vi.stubGlobal("window", { location: { hash: "#/" }, history: { state: { i: 0 }, pushState: vi.fn(), replaceState: vi.fn(), back: vi.fn() }, addEventListener: vi.fn() });
  vi.stubGlobal("document", { documentElement: { dataset: {} } });
  syncStore({ panels: [], view: "home", settings: {}, projects: [], tasks: [], agents: [], terminals: [], attention: [] } as Partial<Store>);
});

describe("yönlendirme", () => {
  it("#/paneller ↔ panels; parametresiz #/panel Paneller'e döner", () => {
    expect(routeToHash({ view: "panels" })).toBe("#/paneller");
    expect(hashToRoute("#/paneller")).toEqual({ view: "panels" });
    expect(hashToRoute("#/panel")).toEqual({ view: "panels" });
    expect(hashToRoute("#/panel/limit")).toEqual({ view: "panel", panelId: "limit" });
  });
});

describe("gezinme: bulunulan sayfa belli", () => {
  it("tek panel sayfasında Paneller öğesi etkin; üst çubukta üst sayfa + başlık", () => {
    syncStore({ view: "panel", panelId: "limit" } as Partial<Store>);
    const side = renderToStaticMarkup(createElement(Sidebar));
    expect(side).toMatch(/aria-current="page"[^>]*>|title="Paneller" aria-label="Paneller" aria-current="page"/);
    expect(side.match(/aria-current="page"/g)).toHaveLength(1);
    const top = renderToStaticMarkup(createElement(TopBar));
    expect(top).toContain("Paneller");
    expect(top).toContain("<b>Limit durumu</b>");
  });
  it("her görünümün üst çubukta adı var", () => {
    for (const [view, label] of [["home", "Ana ekran"], ["settings", "Ayarlar"], ["panels", "Paneller"]] as const) {
      syncStore({ view } as Partial<Store>);
      expect(renderToStaticMarkup(createElement(TopBar)), view).toContain(`<b>${label}</b>`);
    }
  });
});
