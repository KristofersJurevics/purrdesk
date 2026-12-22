// @vitest-environment jsdom
// Durum çubuğundaki "Değişiklikler": terminalin kendi klasörünü açar, git'siz ve gizli terminalde görünmez.
import { createElement } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const m = vi.hoisted(() => ({ list: vi.fn(), dialog: vi.fn() }));
vi.mock("../app/actions", () => ({ listWorktrees: m.list }));
vi.mock("./WorktreeDiff", () => ({ WorktreeDiffDialog: (p: { w: { id: string } }) => { m.dialog(p.w.id); return createElement("p", null, `diff ${p.w.id}`); } }));
import type { Terminal, WorktreeInfo } from "../lib/protocol.gen";
import { useStore } from "../lib/store";
import { folderOf, TerminalChanges } from "./TerminalChanges";

const wt = (id: string, over: Partial<WorktreeInfo> = {}) => ({ id, is_main: false, missing: false, terminals: [], ...over }) as unknown as WorktreeInfo;
const items = [wt("ana", { is_main: true }), wt("w1"), wt("w2", { terminals: ["t9"] })];
const term = (over: Partial<Terminal> = {}) => ({ id: "t1", project_id: "p1", worktree_id: "w1", hidden: false, ...over }) as Terminal;

beforeEach(() => { m.list.mockResolvedValue({ available: true, items }); useStore.setState({ details: {} }); });
afterEach(() => { cleanup(); vi.clearAllMocks(); });

it("klasörü bulur: worktree, içinde görünen satır, ana klasör; silinmiş worktree ana klasöre düşmez", () => {
  expect(folderOf({ id: "t1", worktree_id: "w1" }, items)?.id).toBe("w1");
  expect(folderOf({ id: "t9", worktree_id: null }, items)?.id).toBe("w2");
  expect(folderOf({ id: "t1", worktree_id: null }, items)?.id).toBe("ana");
  expect(folderOf({ id: "t1", worktree_id: "yok" }, items)).toBeUndefined();
});

it("pencereyi açar; klasör yoksa söyler", async () => {
  render(createElement(TerminalChanges, { term: term() }));
  fireEvent.click(screen.getByText("Değişiklikler"));
  expect(await screen.findByText("diff w1")).toBeTruthy();
  cleanup();
  render(createElement(TerminalChanges, { term: term({ worktree_id: "yok" }) }));
  fireEvent.click(screen.getByText("Değişiklikler"));
  expect((await screen.findByRole("alert")).textContent).toBe("Klasör artık yok");
});

it("gizli, projesiz ya da git'siz terminalde düğme yok", () => {
  for (const x of [term({ hidden: true }), term({ project_id: null }), term({ worktree_id: null })]) {
    render(createElement(TerminalChanges, { term: x }));
    expect(screen.queryByText("Değişiklikler")).toBeNull();
    cleanup();
  }
  useStore.setState({ details: { p1: { git: {} } } } as never);
  render(createElement(TerminalChanges, { term: term({ worktree_id: null }) }));
  expect(screen.getByText("Değişiklikler")).toBeTruthy();
});
