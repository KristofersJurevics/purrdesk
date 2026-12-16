// @vitest-environment jsdom
// Dış MCP sunucuları bölümü: ekleme, test, araç keşfi + allowlist, silme onayı ve hata gösterimi.
import { createElement } from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { McpExternalList, McpExternalServer, McpExternalTestResult, McpExternalToolsResult } from "../../lib/protocol.gen";
import { araclarCopy } from "../../metin/araclar";

const m = vi.hoisted(() => ({
  listExternalMcp: vi.fn(),
  addExternalMcp: vi.fn(),
  removeExternalMcp: vi.fn(),
  testExternalMcp: vi.fn(),
  toolsExternalMcp: vi.fn(),
}));

vi.mock("../../lib/araclar", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../lib/araclar")>();
  return {
    ...actual,
    listExternalMcp: m.listExternalMcp,
    addExternalMcp: m.addExternalMcp,
    removeExternalMcp: m.removeExternalMcp,
    testExternalMcp: m.testExternalMcp,
    toolsExternalMcp: m.toolsExternalMcp,
  };
});

import { ExternalMcpSection } from "./ExternalMcpSection";

const t = araclarCopy("tr");

const sunucu = (ek: Partial<McpExternalServer> = {}): McpExternalServer => ({
  id: "yerel", name: "Yerel", transport: "stdio", command: "C:\\Araclar\\mcp.exe", args: ["--stdio"],
  url: "", enabled: true, allowed_tools: ["echo"], env_keys: ["SAFE_DIR"], ...ek,
});

const liste = (...servers: McpExternalServer[]): McpExternalList => ({ servers });

const araclar = (): McpExternalToolsResult => ({
  id: "yerel", server_name: "fake", protocol_version: "2025-06-18", truncated: false,
  tools: [
    { name: "echo", description: "echo aracı", allowed: true, input_schema: {} },
    { name: "gizli_yaz", description: "yazar", allowed: false, input_schema: {} },
  ],
});

beforeEach(() => {
  vi.clearAllMocks();
  Object.defineProperty(window.navigator, "language", { value: "tr-TR", configurable: true });
  m.listExternalMcp.mockResolvedValue(liste(sunucu()));
});

afterEach(() => {
  cleanup();
});

describe("ExternalMcpSection", () => {
  it("kayıtlı sunucuyu gösterir ve yeni sunucu ekler", async () => {
    m.addExternalMcp.mockResolvedValue(liste(sunucu(), sunucu({ id: "sse", name: "SSE", transport: "sse", command: "", args: [], url: "http://127.0.0.1:9000/sse", allowed_tools: [], env_keys: [] })));
    render(createElement(ExternalMcpSection));
    await screen.findByTestId("dis-mcp-yerel");
    expect(screen.getByTestId("dis-mcp-yerel").textContent).toContain("echo");
    fireEvent.change(screen.getByLabelText(t.disMcpAd), { target: { value: "Yeni" } });
    fireEvent.change(screen.getByLabelText(t.disMcpKomut), { target: { value: "C:\\Araclar\\yeni.exe" } });
    fireEvent.change(screen.getByLabelText(t.disMcpArgumanlar), { target: { value: "--a\n--b" } });
    fireEvent.change(screen.getByLabelText(t.disMcpEnv), { target: { value: "SAFE_DIR, OTHER_ONE" } });
    fireEvent.click(screen.getByRole("button", { name: t.disMcpEkle }));
    await waitFor(() => expect(m.addExternalMcp).toHaveBeenCalledWith({
      name: "Yeni", transport: "stdio", command: "C:\\Araclar\\yeni.exe", args: ["--a", "--b"], url: "",
      enabled: true, allowed_tools: [], env_keys: ["SAFE_DIR", "OTHER_ONE"],
    }));
    expect(await screen.findByTestId("dis-mcp-sse")).toBeTruthy();
    expect(screen.getByTestId("dis-mcp-not").textContent).toContain(t.disMcpKaydedildi);
  });

  it("test sonucunu gösterir ve araç keşfi + allowlist seçimi add ile kaydedilir", async () => {
    const testSonuc: McpExternalTestResult = { id: "yerel", ok: true, status: "ok", message: "", duration_ms: 12, server_name: "fake", protocol_version: "2025-06-18", tool_count: 2 };
    m.testExternalMcp.mockResolvedValue(testSonuc);
    m.toolsExternalMcp.mockResolvedValue(araclar());
    m.addExternalMcp.mockResolvedValue(liste(sunucu({ allowed_tools: ["echo", "gizli_yaz"] })));
    render(createElement(ExternalMcpSection));
    const satir = await screen.findByTestId("dis-mcp-yerel");
    fireEvent.click(within(satir).getByRole("button", { name: t.disMcpTest }));
    await waitFor(() => expect(screen.getByTestId("dis-mcp-test-yerel").textContent).toContain(t.disMcpTestDurum.ok));
    expect(m.testExternalMcp).toHaveBeenCalledWith("yerel");
    fireEvent.click(within(satir).getByRole("button", { name: t.disMcpAracKes }));
    const kutu = await screen.findByTestId("dis-mcp-tools-yerel");
    const gizli = within(kutu).getByLabelText("gizli_yaz") as HTMLInputElement;
    expect((within(kutu).getByLabelText("echo") as HTMLInputElement).checked).toBe(true);
    expect(gizli.checked).toBe(false);
    fireEvent.click(gizli);
    await waitFor(() => expect(m.addExternalMcp).toHaveBeenCalledWith({
      name: "Yerel", transport: "stdio", command: "C:\\Araclar\\mcp.exe", args: ["--stdio"], url: "",
      enabled: true, allowed_tools: ["echo", "gizli_yaz"], env_keys: ["SAFE_DIR"],
    }));
    await waitFor(() => expect((within(screen.getByTestId("dis-mcp-tools-yerel")).getByLabelText("gizli_yaz") as HTMLInputElement).checked).toBe(true));
  });

  it("silme iki adımlı onay ister; vazgeçince silmez", async () => {
    m.removeExternalMcp.mockResolvedValue(liste());
    render(createElement(ExternalMcpSection));
    const satir = await screen.findByTestId("dis-mcp-yerel");
    fireEvent.click(within(satir).getByRole("button", { name: t.disMcpSil }));
    expect(m.removeExternalMcp).not.toHaveBeenCalled();
    const onay = within(satir).getByRole("group", { name: `${sunucu().name} ${t.disMcpSilOnay}` });
    fireEvent.click(within(onay).getByRole("button", { name: t.disMcpVazgec }));
    expect(within(satir).queryByRole("button", { name: t.disMcpEvetSil })).toBeNull();
    fireEvent.click(within(satir).getByRole("button", { name: t.disMcpSil }));
    fireEvent.click(within(within(satir).getByRole("group")).getByRole("button", { name: t.disMcpEvetSil }));
    await waitFor(() => expect(m.removeExternalMcp).toHaveBeenCalledWith("yerel"));
    await waitFor(() => expect(screen.queryByTestId("dis-mcp-yerel")).toBeNull());
    expect(screen.getByTestId("dis-mcp-bos").textContent).toContain(t.disMcpBos);
  });

  it("işlem hatası hata metnini gösterir", async () => {
    m.testExternalMcp.mockRejectedValue(new Error("sunucu kapalı"));
    render(createElement(ExternalMcpSection));
    const satir = await screen.findByTestId("dis-mcp-yerel");
    fireEvent.click(within(satir).getByRole("button", { name: t.disMcpTest }));
    await waitFor(() => expect(screen.getByTestId("dis-mcp-hata").textContent).toContain("sunucu kapalı"));
  });
});
