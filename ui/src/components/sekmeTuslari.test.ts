// @vitest-environment jsdom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it, vi } from "vitest";
import { TabBar } from "./ui";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

describe("sekme klavyesi", () => {
  it("Backspace terminali kapatmaz, yalnız Delete kapatır", async () => {
    const onClose = vi.fn();
    const el = document.body.appendChild(document.createElement("div"));
    const root = createRoot(el);
    await act(async () => root.render(createElement(TabBar, { tabs: [{ id: "a", label: "A" }], active: "a", onSelect: () => undefined, onClose, label: "s" })));
    const tab = el.querySelector('[role="tab"]')!;
    const press = (key: string) => act(async () => { tab.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true })); });
    await press("Backspace");
    expect(onClose).not.toHaveBeenCalled();
    await press("Delete");
    expect(onClose).toHaveBeenCalledExactlyOnceWith("a");
    await act(async () => root.unmount());
    el.remove();
  });
});
