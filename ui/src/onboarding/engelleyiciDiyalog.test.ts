// @vitest-environment jsdom
import { act, createElement, Fragment } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Dialog } from "../components/ui";
import { useStore } from "../lib/store";
import { requestTourStart } from "./controller";
import { LOCAL_INTRO, LOCAL_TOUR, SESSION_TOUR_STEP } from "./logic";
import { Onboarding } from "./Onboarding";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let el: HTMLElement;
let root: Root;
const onClose = vi.fn();
const tour = () => document.querySelector('[data-testid="tour"]');
const render = (dialog: boolean) => act(async () => root.render(createElement(Fragment, null,
  createElement(Onboarding),
  createElement(Dialog, { open: dialog, onClose, title: "onay", children: createElement("button", { type: "button" }, "Evet") }),
)));

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  onClose.mockClear();
  useStore.setState({ conn: "online", loaded: true, settings: {}, quitConfirmOpen: false });
  el = document.body.appendChild(document.createElement("div"));
  root = createRoot(el);
});
afterEach(async () => { await act(async () => root.unmount()); el.remove(); });

describe("engelleyici diyalog açıkken karşılama katmanları", () => {
  it("tur gizlenir, odak ve Esc diyaloğundur; kapanınca aynı adımdan sürer, 'görüldü' yazılmaz", async () => {
    localStorage.setItem(LOCAL_INTRO, "1");
    sessionStorage.setItem(SESSION_TOUR_STEP, "sidebar");
    await render(false);
    await act(async () => requestTourStart());
    const step = () => tour()?.querySelector("[data-step]")?.getAttribute("data-step");
    expect(step()).toBe("sidebar");
    await render(true);
    expect(tour()).toBeNull();
    expect(document.activeElement?.textContent).toBe("Evet");
    await act(async () => { document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); });
    expect(onClose).toHaveBeenCalledOnce();
    await render(false);
    expect(step()).toBe("sidebar");
    expect(localStorage.getItem(LOCAL_TOUR)).toBeNull();
  });

  it("tanıtım animasyonu çıkış onayını örtmez", async () => {
    await render(false);
    await act(async () => new Promise((r) => setTimeout(r, 20)));
    expect(document.querySelector('[data-testid="intro"]')).not.toBeNull();
    await act(async () => useStore.setState({ quitConfirmOpen: true }));
    expect(document.querySelector('[data-testid="intro"]')).toBeNull();
    expect(localStorage.getItem(LOCAL_INTRO)).toBeNull();
  });
});
