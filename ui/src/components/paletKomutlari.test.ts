// @vitest-environment jsdom
// Palet: Codex öteki araçlar gibi başlatılır; ayar sekmeleri yalnız yazınca bulunur ve doğru sekme açılır.
import { createElement } from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
vi.mock("../app/connection", () => ({ client: { request: vi.fn().mockResolvedValue({}) } }));
import { useStore } from "../lib/store";
import { Settings } from "../views/settings/Settings";
import { Palette } from "./Palette";

const labels = () => screen.getAllByRole("option").map((o) => o.textContent ?? "");
beforeEach(() => { window.location.hash = ""; useStore.setState({ paletteOpen: true, view: "home" }); });
afterEach(() => { cleanup(); useStore.setState({ paletteOpen: false }); });

it("Codex başlatma komutu var; ayar sekmeleri boş listede yok", () => {
  render(createElement(Palette));
  expect(labels().some((l) => l.includes("Codex başlat"))).toBe(true);
  expect(labels().some((l) => l.includes("Ayarlar · "))).toBe(false);
});

it("'kısayollar' yazınca Ayarlar o sekmede açılır; Ayarlar açıkken de sekme değişir", async () => {
  render(createElement(Palette));
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "ayarlar kısayollar" } });
  await act(async () => { fireEvent.click(screen.getAllByRole("option").find((o) => o.textContent?.includes("Kısayollar"))!); });
  expect(window.location.hash).toBe("#/ayarlar/kisayollar");
  expect(useStore.getState().view).toBe("settings");
  render(createElement(Settings, {}));
  expect(screen.getByRole("tab", { selected: true }).textContent).toContain("Kısayollar");
  const { openSettingsTab } = await import("../lib/settingsTabs");
  act(() => openSettingsTab("gorunum"));
  expect(screen.getByRole("tab", { selected: true }).textContent).toContain("Görünüm");
});
