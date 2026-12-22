// Bulgu 1: klasörsüz proje kartı (ör. Örnek Proje / Sample Project) uyarı + şef terminaline yönlendirme.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { type Store, useStore } from "../../lib/store";
import type { Terminal } from "../../lib/protocol.gen";

vi.mock("../../app/connection", () => ({
  client: { request: vi.fn(() => Promise.resolve({})) },
}));
vi.mock("../../terminal/TerminalView", () => ({ TerminalView: () => null }));

const { ProjectPage } = await import("./ProjectPage");

const syncStore = (patch: Partial<Store>) => {
  useStore.setState(patch);
  Object.assign(useStore.getInitialState(), useStore.getState());
};

beforeEach(() => {
  vi.stubGlobal("window", {
    location: { hash: "#/proje/ornek-proje" },
    history: { state: { i: 0 }, pushState: vi.fn(), replaceState: vi.fn(), back: vi.fn() },
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  });
  vi.stubGlobal("document", { documentElement: { dataset: {} } });
});

describe("ProjectPage klasörsüz proje kartı", () => {
  it("klasör yoksa LaunchPanel yerine uyarı ve şef terminaline yönlendirme gösterir", () => {
    syncStore({
      view: "project",
      projectId: "ornek-proje",
      terminals: [],
      projects: [{ id: "ornek-proje", name: "Ornek Proje", folder: null, workers: [] }],
      profiles: [{ name: "pwsh", label: "PowerShell" }, { name: "claude", label: "Claude" }],
    });
    const html = renderToStaticMarkup(createElement(ProjectPage));
    expect(html).toContain('data-testid="proje-klasor-yok"');
    expect(html).toContain("Bu proje kartında klasör tanımlı değil");
    expect(html).toContain("Şef terminaline git");
    expect(html).not.toContain("launch-buttons");
  });

  it("klasör tanımlıysa normal LaunchPanel çizer", () => {
    syncStore({
      view: "project",
      projectId: "masa",
      terminals: [],
      projects: [{ id: "masa", name: "Masa", folder: "code/masa", workers: [] }],
      profiles: [{ name: "pwsh", label: "PowerShell" }, { name: "claude", label: "Claude" }],
    });
    const html = renderToStaticMarkup(createElement(ProjectPage));
    expect(html).not.toContain('data-testid="proje-klasor-yok"');
    expect(html).toContain("launch-buttons");
  });

  it("terminal ve görünüm sekmeleri roving tabindex ve aria-controls taşır", () => {
    const term = (id: string): Terminal => ({
      id, launch_id: `l-${id}`, project_id: "masa", profile: "pwsh", title: id, cwd: "code/masa",
      status: "running", started_at: 1, last_activity_at: 1,
    });
    syncStore({
      view: "project",
      projectId: "masa",
      terminalId: "t1",
      terminals: [term("t1"), term("t2")],
      projects: [{ id: "masa", name: "Masa", folder: "code/masa", workers: [] }],
      profiles: [{ name: "pwsh", label: "PowerShell" }, { name: "claude", label: "Claude" }],
    });
    const html = renderToStaticMarkup(createElement(ProjectPage));
    expect(html).toContain('id="proj-term-stage"');
    expect(html).toContain('aria-controls="proj-term-stage"');
    expect(html).toMatch(/role="tab"[^>]*aria-selected="true"[^>]*tabindex="0"/);
    expect(html).toMatch(/role="tab"[^>]*aria-selected="false"[^>]*tabindex="-1"/);
    expect(html).toContain('aria-controls="proj-history-panel"');
    expect(html).toContain('id="proj-workspace-panel"');
  });
});
