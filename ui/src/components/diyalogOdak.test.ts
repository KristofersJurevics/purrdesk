// @vitest-environment jsdom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it } from "vitest";
import { Dialog } from "./ui";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

describe("diyalog ilk odağı", () => {
  it("ilk odaklanacak öğe seçili olmayan radyoysa grubun seçili kartı odaklanır", async () => {
    const el = document.body.appendChild(document.createElement("div"));
    const root = createRoot(el);
    const card = (label: string, on: boolean) =>
      createElement("button", { type: "button", role: "radio", "aria-checked": on, tabIndex: on ? 0 : -1 }, label);
    await act(async () => root.render(createElement(Dialog, {
      open: true, onClose: () => undefined, title: "s",
      children: createElement("div", { role: "radiogroup" }, card("Türkçe", false), card("English", true)),
    })));
    expect(document.activeElement?.textContent).toBe("English");
    await act(async () => root.unmount());
    el.remove();
  });
});
