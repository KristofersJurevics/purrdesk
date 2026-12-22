// @vitest-environment jsdom
// RichText aynı metinle yeniden çizilince Markdown bloklarını yeniden ayrıştırmaz.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it, vi } from "vitest";

const parseSpy = vi.hoisted(() => vi.fn());
vi.mock("../terminal/chatMarkdown", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../terminal/chatMarkdown")>();
  return { ...actual, parseBlocks: (text: string) => { parseSpy(text); return actual.parseBlocks(text); } };
});

const { RichText } = await import("./RichText");
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

describe("RichText ayrıştırma belleği", () => {
  it("aynı metinle ikinci çizimde parseBlocks yeniden çağrılmaz", async () => {
    parseSpy.mockClear();
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);
    const tree = () => createElement(RichText, { text: "bir paragraf\n\n- madde" });
    await act(async () => { root.render(tree()); });
    const first = parseSpy.mock.calls.length;
    expect(first).toBeGreaterThan(0);
    await act(async () => { root.render(tree()); });
    expect(parseSpy.mock.calls.length).toBe(first);
    act(() => root.unmount());
    host.remove();
  });
});
