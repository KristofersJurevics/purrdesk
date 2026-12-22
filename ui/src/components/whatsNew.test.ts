// @vitest-environment jsdom
// Yenilikler: güncellemeden sonra bir kez, kaçırılan sürümlerle birlikte; yeni kurulumda ve yayınlanmamış sürümde görünmez.
import { createElement } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const set = vi.hoisted(() => vi.fn(async () => undefined));
vi.mock("../app/actions", () => ({ setSetting: set }));
import { useStore } from "../lib/store";
import { RELEASE_NOTES } from "../metin/yenilikler";
import { LAYOUT_KEY } from "../terminal/layout";
import { compareVersions, SEEN_VERSION_KEY, unseenNotes, WhatsNewCard } from "./WhatsNew";

beforeEach(() => { useStore.setState({ loaded: true, settings: {} }); });
afterEach(() => { cleanup(); vi.clearAllMocks(); });
const used = { [LAYOUT_KEY]: { tabs: [] } };
const versions = (settings: Record<string, unknown>, v: string) => unseenNotes(settings, v).map((n) => n.version);

it("notlar yeniden eskiye sıralı ve iki dilde dolu", () => {
  RELEASE_NOTES.forEach((n, i) => {
    if (i > 0) expect(compareVersions(RELEASE_NOTES[i - 1].version, n.version)).toBeGreaterThan(0);
    for (const x of n.items) expect(x.tr.trim() && x.en.trim()).toBeTruthy();
  });
});

it("görülmeyen sürümler", () => {
  expect(compareVersions("0.10.0", "0.9.9")).toBeGreaterThan(0);
  expect(versions({}, "0.7.1")).toEqual([]);
  expect(versions(used, "0.7.1")).toEqual(["0.7.1"]);
  expect(versions({ [SEEN_VERSION_KEY]: "0.6.11" }, "0.7.1")).toEqual(["0.7.1", "0.7.0"]);
  expect(versions({ [SEEN_VERSION_KEY]: "0.7.1" }, "0.7.1")).toEqual([]);
  expect(versions({ [SEEN_VERSION_KEY]: "0.7.1" }, "bilinmiyor")).toEqual([]);
});

it("kart: pencereyi açar, kapanınca görüldü yazar", async () => {
  useStore.setState({ settings: { ...used, [SEEN_VERSION_KEY]: "0.7.0" } });
  render(createElement(WhatsNewCard, { version: "0.7.1" }));
  fireEvent.click(screen.getByText("Yenilikleri gör"));
  expect(screen.getByText("Yol alanlarında Gözat düğmesi.")).toBeTruthy();
  fireEvent.click(screen.getByText("Kapat"));
  expect(set).toHaveBeenCalledWith(SEEN_VERSION_KEY, "0.7.1");
});

it("yeni kurulumda kart yok, sürüm sessizce görüldü sayılır; veri gelmeden hiçbiri olmaz", async () => {
  useStore.setState({ loaded: false });
  render(createElement(WhatsNewCard, { version: "0.7.1" }));
  expect(set).not.toHaveBeenCalled();
  useStore.setState({ loaded: true });
  await waitFor(() => expect(set).toHaveBeenCalledWith(SEEN_VERSION_KEY, "0.7.1"));
  expect(screen.queryByRole("region")).toBeNull();
});
