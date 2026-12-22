// @vitest-environment jsdom
// Sekme bağlam menüsü: kapanınca odağı açan öğeye geri verir; üstte diyalog açıkken Esc'i yutmaz.
import { act, createElement, useState } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { registerDialogToken } from "../components/ui";
import { TabContextMenu } from "./TabContextMenu";
import type { TabMenuState } from "./TabContextMenu";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

function Harness({ onClosed }: { onClosed: () => void }) {
  const [menu, setMenu] = useState<TabMenuState | null>({ tabId: "t1", x: 20, y: 20 });
  return createElement(TabContextMenu, {
    menu,
    totalTabs: 2,
    hasRightTabs: true,
    selectedCount: 0,
    inSelection: false,
    onClose: () => { setMenu(null); onClosed(); },
    onRename: () => undefined,
    onCloseTab: () => undefined,
    onCloseSelected: () => undefined,
    onCloseOthers: () => undefined,
    onCloseRight: () => undefined,
    onCloseAll: () => undefined,
  });
}

afterEach(() => {
  document.body.innerHTML = "";
  vi.restoreAllMocks();
});

describe("TabContextMenu odak ve katman", () => {
  it("kapanınca odak önceki öğeye döner; diyalog açıkken Esc menüyü kapatmaz", async () => {
    const trigger = document.createElement("button");
    trigger.textContent = "sekme";
    document.body.appendChild(trigger);
    trigger.focus();
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);
    const onClosed = vi.fn();

    await act(async () => {
      root.render(createElement(Harness, { onClosed }));
    });
    expect(host.contains(document.activeElement)).toBe(true);

    // Üstte bir modal diyalog açıkken Esc önce diyaloğu kapatmalı; menü dokunmamalı.
    const token = Symbol("ust-diyalog");
    const unreg = registerDialogToken(token, () => null);
    const escTop = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true });
    await act(async () => { window.dispatchEvent(escTop); });
    expect(onClosed).not.toHaveBeenCalled();
    expect(host.querySelector(".tab-ctx-menu")).not.toBeNull();
    unreg();

    const esc = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true });
    await act(async () => { window.dispatchEvent(esc); });
    expect(onClosed).toHaveBeenCalledTimes(1);
    await act(async () => { root.render(createElement(Harness, { onClosed })); });
    // Harness içinde menü kapandığı için menü yok ve odak açan düğmeye dönmüş olmalı.
    expect(host.querySelector(".tab-ctx-menu")).toBeNull();
    expect(document.activeElement).toBe(trigger);
    act(() => root.unmount());
  });
});
