// @vitest-environment jsdom
// Eksik kayıt temizliği: yalnız adaylar, onaysız istek yok, korunma nedeni ve hata görünür.
import { createElement } from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { client } from "../app/connection";
import type { GitStatus, WorktreeInfo } from "../lib/protocol.gen";
import { useStore } from "../lib/store";
import { prunable } from "../lib/worktrees";
import { WorktreeSection } from "./Worktrees";

const wt = (id: string, over: Partial<WorktreeInfo> = {}): WorktreeInfo => ({
  id, path: `C:\\kod\\${id}`, branch: id, detached: false, is_main: false, missing: true, prunable: true,
  locked: false, lock_reason: null, changed: null, commit: null, merged: null, terminals: [], removable: false, blocked_reason: null, ...over,
});
const git: GitStatus = { branch: "master", detached: false, ahead: 0, behind: 0, changed: 0, worktrees: [] };
let items: WorktreeInfo[];
let prune: () => unknown;
const sent = () => vi.mocked(client.request).mock.calls.filter((c) => c[0] === "worktree.prune").map((c) => c[1]);

beforeEach(() => {
  items = [wt("ana", { is_main: true, missing: false, prunable: false }), wt("a"), wt("b"), wt("kilitli", { locked: true }),
    wt("terminalli", { terminals: ["t1"] }), wt("duruyor", { missing: false })];
  vi.spyOn(client, "request").mockImplementation((async (cmd: string) =>
    cmd === "worktree.list" ? { project_id: "p", available: true, items, truncated: false } : prune()) as never);
  useStore.setState({ terminals: [], profiles: [], accounts: [] });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const open = async () => {
  render(createElement(WorktreeSection, { projectId: "p", git }));
  fireEvent.click(await screen.findByRole("button", { name: "Eksik kayıtları temizle (2)" }));
  return screen.getByRole("dialog");
};

describe("eksik kayıtları temizle", () => {
  it("aday: klasörü yok, kilitsiz, terminalsiz; ana klasör ve duran klasör asla", () => {
    expect(prunable(items).map((w) => w.id)).toEqual(["a", "b"]);
  });
  it("eksik kayıt yoksa düğme görünmez", async () => {
    items = items.filter((w) => !w.missing);
    render(createElement(WorktreeSection, { projectId: "p", git }));
    await screen.findByRole("button", { name: "Yeni worktree" });
    expect(screen.queryByRole("button", { name: /Eksik kayıtları temizle/ })).toBeNull();
  });
  it("vazgeçince istek gitmez", async () => {
    const d = await open();
    fireEvent.click(within(d).getByRole("button", { name: "Vazgeç" }));
    expect(sent()).toEqual([]);
  });
  it("yalnız gösterilen kayıtlar yollanır, korunanın nedeni yazılır", async () => {
    prune = () => ({ removed: 1, kept: [{ worktree_id: "b", branch: null, reason: "unreachable" }] });
    const d = await open();
    fireEvent.click(within(d).getByRole("button", { name: "Kayıtları temizle" }));
    expect((await within(d).findByRole("status")).textContent).toBe("1 kayıt temizlendi.");
    expect(sent()).toEqual([{ project_id: "p", worktree_ids: ["a", "b"] }]);
    expect(within(d).getByRole("listitem").textContent).toContain("hiçbir dalda olmayan commit");
  });
  it("hata pencerede kalır ve yeniden denenebilir", async () => {
    prune = () => { throw new Error("Bağlantı yok"); };
    const d = await open();
    const btn = within(d).getByRole("button", { name: "Kayıtları temizle" }) as HTMLButtonElement;
    fireEvent.click(btn);
    expect((await within(d).findByRole("alert")).textContent).toBe("Bağlantı yok");
    await waitFor(() => expect(btn.disabled).toBe(false));
  });
});
