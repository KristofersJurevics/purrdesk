// @vitest-environment jsdom
import { cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { client } from "../app/connection";
import type { ProjectDetail, Terminal } from "./protocol.gen";
import { useStore } from "./store";
import { branchBadge, useWorktreeDetails } from "./worktreeBadge";

const term = (over: Partial<Terminal> = {}): Terminal => ({
  id: "t1", launch_id: "l", project_id: "p", profile: "codex", title: "x", cwd: "C:\\wt\\a", status: "running",
  started_at: 1, last_activity_at: 1, worktree_id: "w1", ...over,
} as Terminal);
const detail = (branch: string | null, id = "w1"): ProjectDetail => ({
  project: { id: "p", name: "P", workers: [] }, decisions: [],
  git: { branch: "master", detached: false, ahead: 0, behind: 0, changed: 0, worktrees: [{ id, path: "C:\\wt\\a", branch }] },
});

afterEach(() => { cleanup(); vi.restoreAllMocks(); useStore.setState({ details: {}, projects: [] }); });

describe("dal rozeti", () => {
  it("worktree terminalinde güncel dalı gösterir; ana klasör ve gizli terminalde rozet yok", () => {
    expect(branchBadge(term(), { p: detail("özellik/x") })?.text).toBe("özellik/x");
    expect(branchBadge(term(), { p: detail(null) })?.text).toBe("ayrık HEAD");
    expect(branchBadge(term({ worktree_id: null }), { p: detail("a") })).toBeUndefined();
    expect(branchBadge(term({ hidden: true }), { p: detail("a") })).toBeUndefined();
    expect(branchBadge(undefined, {})).toBeUndefined();
  });
  it("dal bilinmiyorsa ya da worktree kaydı silindiyse yanlış ad yazmaz", () => {
    expect(branchBadge(term(), {})?.text).toBe("worktree");
    expect(branchBadge(term(), { p: detail("a", "baska") })?.text).toBe("worktree");
  });
  it("eksik proje ayrıntısını bağlantı başına bir kez ister, yeniden bağlanınca tekrar dener", async () => {
    const req = vi.spyOn(client, "request").mockRejectedValue(new Error("Bağlantı yok"));
    const list = [term(), term({ id: "t2" }), term({ id: "t3", project_id: "q", worktree_id: null }), term({ id: "t4", project_id: "g", hidden: true })];
    const h = renderHook(() => useWorktreeDetails(list));
    h.rerender();
    await waitFor(() => expect(req.mock.calls).toEqual([["project.get", { project_id: "p" }]]));
    req.mockResolvedValue(detail("dal") as never);
    useStore.setState((s) => ({ snapshotSeq: s.snapshotSeq + 1 }));
    await waitFor(() => expect(branchBadge(term(), h.result.current)?.text).toBe("dal"));
    expect(req).toHaveBeenCalledTimes(2);
  });
});
