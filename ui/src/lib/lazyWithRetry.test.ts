// @vitest-environment jsdom
// Başarısız lazy chunk yüklemesinden sonra hata sınırının "yeniden dene"si yeni bir lazy örneğiyle tekrar yükler.
import { Component, Suspense, act, createElement } from "react";
import type { ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it, vi } from "vitest";
import { lazyWithRetry, resetLazyRetries } from "./lazyWithRetry";

class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    return this.state.failed
      ? createElement("button", { id: "retry", onClick: () => { resetLazyRetries(); this.setState({ failed: false }); } }, "retry")
      : this.props.children;
  }
}

describe("lazyWithRetry yeniden deneme", () => {
  it("chunk yüklemesi başarısız olduktan sonra sınır sıfırlanınca loader yeniden çağrılır ve görünüm açılır", async () => {
    const errSpy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    let calls = 0;
    let fail = true;
    const Lazy = lazyWithRetry(async () => {
      calls += 1;
      if (fail) throw new Error("Loading chunk 7 failed");
      return { default: () => createElement("span", { id: "ok" }, "yüklendi") };
    }, { retries: 0, storageKey: "test.lazy.yeniden", onReload: () => undefined });

    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);
    const flush = async () => {
      await act(async () => {
        for (let i = 0; i < 6; i++) await Promise.resolve();
      });
    };

    await act(async () => {
      root.render(createElement(Boundary, null, createElement(Suspense, { fallback: null }, createElement(Lazy, null))));
    });
    await flush();

    const button = host.querySelector<HTMLButtonElement>("#retry");
    expect(button).not.toBeNull();
    expect(host.querySelector("#ok")).toBeNull();
    const before = calls;

    fail = false;
    await act(async () => {
      button!.click();
    });
    await flush();

    expect(calls).toBeGreaterThan(before);
    expect(host.querySelector("#ok")?.textContent).toBe("yüklendi");
    act(() => root.unmount());
    host.remove();
    errSpy.mockRestore();
  });
});
