// @vitest-environment jsdom
// Ayarlar > Araçlar Masa MCP bölümü etkileşim testleri: render, bayat/bozuk gösterimi, plan önizleme,
// onay/vazgeç, Ayır onayı, yenileme ve listTools/mcpDurum hata ayrıştırma (Promise.allSettled).
import { createElement } from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ExternalToolList, McpApplyResult, McpDurum, McpHedef, McpPlan } from "../../lib/protocol.gen";
import { araclarCopy } from "../../metin/araclar";

const m = vi.hoisted(() => ({
  listTools: vi.fn(),
  mcpDurum: vi.fn(),
  planMcp: vi.fn(),
  applyMcp: vi.fn(),
  planFastsh: vi.fn(),
  applyFastsh: vi.fn(),
  setSetting: vi.fn(),
  openExternalUrl: vi.fn(),
}));

vi.mock("../../lib/araclar", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../lib/araclar")>();
  return {
    ...actual,
    listTools: m.listTools,
    mcpDurum: m.mcpDurum,
    planMcp: m.planMcp,
    applyMcp: m.applyMcp,
    planFastsh: m.planFastsh,
    applyFastsh: m.applyFastsh,
  };
});
vi.mock("../../lib/daemon", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../lib/daemon")>();
  return { ...actual, openExternalUrl: m.openExternalUrl };
});
vi.mock("../../app/actions", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../app/actions")>();
  return { ...actual, setSetting: m.setSetting };
});

import { ToolsSection } from "./ToolsSection";

const t = araclarCopy("tr");

const tools = (): ExternalToolList => ({
  tools: [
    { name: "fastsh", label: "fastsh", state: "kurulu", version: "1.4.3", path: "C:\\A\\fastsh.exe", url: "https://x", min_version: "1.4.0" },
    { name: "obscura", label: "Obscura", state: "yok", version: null, path: null, url: "https://x", min_version: "0.2.9" },
    { name: "pmd", label: "pmd", state: "kurulu", version: null, path: "C:\\A\\pmd.exe", url: "https://x", min_version: null },
  ],
  fastsh_links: [{ agent: "claude-code", label: "Claude Code", state: "bagli_degil" }],
  fastsh_detach_scoped: true,
  headless_read_enabled: false,
  obscura_serve: false,
  pmd_style_custom: false,
  export_dir: "C:\\Belgeler",
});

const hedef = (id: string, agent: McpHedef["agent"], durum: McpHedef["durum"], ek: Partial<McpHedef> = {}): McpHedef => ({
  id, agent, etiket: ek.etiket ?? id, hesap: "ana", yol: `C:\\u\\${agent}.json`, durum,
  neden: ek.neden ?? "", deneysel: ek.deneysel ?? false,
});

const durum = (claudeDurum: McpHedef["durum"] = "bayat"): McpDurum => ({
  hedefler: [
    hedef("claude:ana", "claude", claudeDurum, { etiket: "Claude Code (Ana)", neden: claudeDurum === "bayat" ? "girdi eski" : "" }),
    hedef("codex:ana", "codex", "bozuk", { etiket: "Codex (Ana) · deneysel", neden: "BOM'lu; dokunulmadı", deneysel: true }),
    hedef("opencode:ana", "opencode", "bagli", { etiket: "OpenCode (Ana)", neden: "" }),
    hedef("agy:ana", "agy", "bagli_degil", { etiket: "Antigravity (Ana)" }),
  ],
});

const plan = (action: "bagla" | "ayir", id = "plan-1", etiket = "Claude Code (Ana)"): McpPlan => ({
  plan_id: id, hedef: "claude:ana", agent: "claude", etiket, action,
  summary: action === "bagla" ? "mcpServers.masa ekle\nDosya: C:\\u\\.claude.json" : "mcpServers.masa sil",
  deneysel: false, expires_at: Date.now() + 60_000,
});

const sonuc = (d: McpDurum, ok = true, summary = "uygulandı. Yedek dosyası: .claude.json.masa.20261216-000000.bak"): McpApplyResult => ({
  ok, summary, durum: d,
});

async function kur(d: McpDurum = durum(), liste: ExternalToolList = tools()) {
  m.listTools.mockResolvedValue(liste);
  m.mcpDurum.mockResolvedValue(d);
  render(createElement(ToolsSection));
  await screen.findByTestId("mcp-claude:ana");
}

beforeEach(() => {
  vi.clearAllMocks();
  Object.defineProperty(window.navigator, "language", { value: "tr-TR", configurable: true });
});

afterEach(() => {
  cleanup();
});

describe("ToolsSection Masa MCP bölümü", () => {
  it("hedefleri durumlarıyla gösterir; bozuk dosyada düğme yok, deneysel işaret görünür", async () => {
    await kur();
    const claude = screen.getByTestId("mcp-claude:ana");
    const bozuk = screen.getByTestId("mcp-codex:ana");
    const bagli = screen.getByTestId("mcp-opencode:ana");
    const degil = screen.getByTestId("mcp-agy:ana");
    expect(claude.textContent).toContain(t.mcpDurum.bayat);
    expect(claude.textContent).toContain("girdi eski");
    expect(bozuk.textContent).toContain(t.mcpDurum.bozuk);
    expect(bozuk.textContent).toContain("BOM'lu; dokunulmadı");
    expect(bozuk.textContent).toContain(t.mcpDeneysel);
    expect(within(bozuk).queryAllByRole("button")).toHaveLength(0);
    expect(within(claude).getByRole("button", { name: t.mcpGuncelle })).toBeTruthy();
    expect(within(claude).getByRole("button", { name: t.ayir })).toBeTruthy();
    expect(within(bagli).queryByRole("button", { name: t.bagla })).toBeNull();
    expect(within(bagli).getByRole("button", { name: t.ayir })).toBeTruthy();
    expect(within(degil).getByRole("button", { name: t.bagla })).toBeTruthy();
    expect(within(degil).queryByRole("button", { name: t.ayir })).toBeNull();
  });

  it("Bağla/Güncelle plan önizlemesi açar; onaylayınca applyMcp çağrılır ve durum yenilenir", async () => {
    await kur();
    const yeniDurum = durum("bagli");
    m.planMcp.mockResolvedValue(plan("bagla"));
    m.applyMcp.mockResolvedValue(sonuc(yeniDurum));
    const satir = screen.getByTestId("mcp-claude:ana");
    fireEvent.click(within(satir).getByRole("button", { name: t.mcpGuncelle }));
    const bolge = await screen.findByRole("region", { name: t.mcpOzetBaslik("Claude Code (Ana)", true) });
    expect(m.planMcp).toHaveBeenCalledWith("claude:ana", "bagla");
    expect(m.applyMcp).not.toHaveBeenCalled();
    expect(bolge.textContent).toContain("mcpServers.masa ekle");
    fireEvent.click(within(bolge).getByRole("button", { name: t.onayla }));
    await waitFor(() => expect(m.applyMcp).toHaveBeenCalledWith("plan-1"));
    await waitFor(() => expect(screen.getByTestId("mcp-claude:ana").textContent).toContain(t.mcpDurum.bagli));
    expect(screen.queryByRole("region", { name: t.mcpOzetBaslik("Claude Code (Ana)", true) })).toBeNull();
    expect(screen.getByRole("status").textContent).toContain(t.mcpUygulandi);
    expect(screen.getByTestId("mcp-claude:ana").textContent).not.toContain(t.mcpDeneysel);
  });

  it("Vazgeç planı kapatır, applyMcp çağrılmaz", async () => {
    await kur();
    m.planMcp.mockResolvedValue(plan("bagla"));
    fireEvent.click(within(screen.getByTestId("mcp-claude:ana")).getByRole("button", { name: t.mcpGuncelle }));
    const bolge = await screen.findByRole("region", { name: t.mcpOzetBaslik("Claude Code (Ana)", true) });
    fireEvent.click(within(bolge).getByRole("button", { name: t.vazgec }));
    expect(screen.queryByRole("region", { name: t.mcpOzetBaslik("Claude Code (Ana)", true) })).toBeNull();
    expect(m.applyMcp).not.toHaveBeenCalled();
  });

  it("Ayır önce onay planı ister (doğrudan yazmaz), onaylayınca applyMcp çağrılır", async () => {
    await kur();
    const yeniDurum: McpDurum = {
      hedefler: durum().hedefler.map((h) => (h.id === "opencode:ana" ? { ...h, durum: "bagli_degil" } : h)),
    };
    m.planMcp.mockResolvedValue({ ...plan("ayir", "plan-ayir", "OpenCode (Ana)"), hedef: "opencode:ana", agent: "opencode" });
    m.applyMcp.mockResolvedValue(sonuc(yeniDurum));
    fireEvent.click(within(screen.getByTestId("mcp-opencode:ana")).getByRole("button", { name: t.ayir }));
    const bolge = await screen.findByRole("region", { name: t.mcpOzetBaslik("OpenCode (Ana)", false) });
    expect(m.planMcp).toHaveBeenCalledWith("opencode:ana", "ayir");
    expect(m.applyMcp).not.toHaveBeenCalled();
    expect(bolge.textContent).toContain("mcpServers.masa sil");
    fireEvent.click(within(bolge).getByRole("button", { name: t.onayla }));
    await waitFor(() => expect(m.applyMcp).toHaveBeenCalledWith("plan-ayir"));
    await waitFor(() => expect(screen.getByTestId("mcp-opencode:ana").textContent).toContain(t.mcpDurum.bagli_degil));
  });

  it("apply sonucu ok=false ise hata gösterilir", async () => {
    await kur();
    m.planMcp.mockResolvedValue(plan("bagla"));
    m.applyMcp.mockResolvedValue(sonuc(durum(), false, "olmadı"));
    fireEvent.click(within(screen.getByTestId("mcp-claude:ana")).getByRole("button", { name: t.mcpGuncelle }));
    const bolge = await screen.findByRole("region", { name: t.mcpOzetBaslik("Claude Code (Ana)", true) });
    fireEvent.click(within(bolge).getByRole("button", { name: t.onayla }));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain(t.mcpBasarisiz));
  });

  it("Yeniden algıla eski plan önizlemesini temizler ve verileri yeniler", async () => {
    await kur();
    m.planMcp.mockResolvedValue(plan("bagla"));
    fireEvent.click(within(screen.getByTestId("mcp-claude:ana")).getByRole("button", { name: t.mcpGuncelle }));
    await screen.findByRole("region", { name: t.mcpOzetBaslik("Claude Code (Ana)", true) });
    m.mcpDurum.mockResolvedValue(durum("bagli"));
    m.listTools.mockResolvedValue(tools());
    fireEvent.click(screen.getByRole("button", { name: t.yenile }));
    await waitFor(() => expect(screen.queryByRole("region", { name: t.mcpOzetBaslik("Claude Code (Ana)", true) })).toBeNull());
    await waitFor(() => expect(screen.getByTestId("mcp-claude:ana").textContent).toContain(t.mcpDurum.bagli));
    expect(m.listTools).toHaveBeenCalledTimes(2);
    expect(m.mcpDurum).toHaveBeenCalledTimes(2);
  });

  it("mcpDurum hatası araç sekmesini çökertmez; listTools sonucu yine görünür", async () => {
    m.listTools.mockResolvedValue(tools());
    m.mcpDurum.mockRejectedValue(new Error("mcp kapalı"));
    render(createElement(ToolsSection));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("mcp kapalı"));
    expect(screen.getByTestId("arac-fastsh").textContent).toContain("fastsh");
    expect(screen.getByTestId("mcp-bolumu").textContent).toContain(t.mcpBaslik);
  });

  it("listTools hatası MCP hedeflerinin görünmesini engellemez", async () => {
    m.listTools.mockRejectedValue(new Error("araç listesi yok"));
    m.mcpDurum.mockResolvedValue(durum());
    render(createElement(ToolsSection));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("araç listesi yok"));
    expect(screen.getByTestId("mcp-claude:ana").textContent).toContain(t.mcpDurum.bayat);
    expect(screen.getByTestId("mcp-codex:ana").textContent).toContain(t.mcpDurum.bozuk);
  });
});
