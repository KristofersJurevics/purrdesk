// @vitest-environment jsdom
// Worktree'yi araç seçerek açma: Claude sabit değil, yalnız kurulu araçlar, hesap seçimi, hata; yeni worktree'den sonra akış.
import { createElement } from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { client } from "../app/connection";
import type { AccountSummary, GitStatus, ProfileSummary, WorktreeInfo } from "../lib/protocol.gen";
import { useStore } from "../lib/store";
import { WorktreeSection } from "./Worktrees";

const wt = (over: Partial<WorktreeInfo> = {}): WorktreeInfo => ({
  id: "w1", path: "C:\\kod\\a", branch: "özellik/a", detached: false, is_main: false, missing: false, prunable: false,
  locked: false, lock_reason: null, changed: 0, commit: null, merged: false, terminals: [], removable: false, blocked_reason: null, ...over,
});
const git: GitStatus = { branch: "master", detached: false, ahead: 0, behind: 0, changed: 0, worktrees: [{ id: "w1", path: "C:\\kod\\a", branch: "özellik/a" }] };
const prof = (name: string, available = true) => ({ name, label: name, available }) as ProfileSummary;
const acc = (id: string) => ({ id, label: id, tool: "claude", logged_in: true }) as AccountSummary;
let items: WorktreeInfo[];
let handlers: Record<string, (d: Record<string, unknown>) => unknown>;
const opened = () => vi.mocked(client.request).mock.calls.filter((c) => c[0] === "terminal.open").map((c) => c[1]);

beforeEach(() => {
  items = [wt(), wt({ id: "w2", branch: "gitti", missing: true })];
  handlers = {
    "worktree.list": () => ({ project_id: "p", available: true, items, truncated: false }),
    "terminal.open": (d) => ({ id: "t9", launch_id: "l", project_id: "p", profile: d.profile, title: "x", cwd: "C:\\kod\\a", status: "running", started_at: 1, last_activity_at: 1 }),
  };
  vi.spyOn(client, "request").mockImplementation((async (cmd: string, d: Record<string, unknown>) => (handlers[cmd] ?? (() => ({})))(d)) as never);
  useStore.setState({ terminals: [], accounts: [], selectedAccounts: {}, profiles: [prof("claude"), prof("codex"), prof("agy", false), prof("opencode", false), prof("pwsh")] });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const show = () => render(createElement(WorktreeSection, { projectId: "p", git }));
const openBtn = async () => {
  await screen.findByRole("button", { name: "Yeni worktree" }); // tam liste geldi
  return screen.getByRole("button", { name: "özellik/a için terminal aç" });
};

describe("worktree'yi araç seçerek aç", () => {
  it("Aç hemen Claude başlatmaz; yalnız kurulu araçlar çıkar ve seçilen araç o worktree'de açılır", async () => {
    show();
    fireEvent.click(await openBtn());
    const menu = await screen.findByRole("group", { name: "özellik/a içinde açılacak araç" });
    expect(opened()).toEqual([]);
    expect(within(menu).getAllByRole("button").map((b) => b.textContent)).toEqual(["Claude", "Codex", "PowerShell"]);
    fireEvent.click(within(menu).getByRole("button", { name: "Codex" }));
    await waitFor(() => expect(opened()).toEqual([expect.objectContaining({ profile: "codex", project_id: "p", worktree_id: "w1" })]));
    await waitFor(() => expect(screen.queryByRole("group", { name: "özellik/a içinde açılacak araç" })).toBeNull());
  });
  it("çok hesapta seçilen hesap gönderilir", async () => {
    useStore.setState({ accounts: [acc("is"), acc("ev")] });
    show();
    fireEvent.click(await openBtn());
    fireEvent.click(await screen.findByRole("button", { name: "Claude hesabı seç" }));
    fireEvent.click(screen.getByRole("menuitem", { name: /ev/ }));
    await waitFor(() => expect(opened()).toEqual([expect.objectContaining({ profile: "claude", worktree_id: "w1", account_id: "ev" })]));
  });
  it("açılamazsa hata görünür ve seçim açık kalır; diskte olmayan worktree açılamaz", async () => {
    handlers["terminal.open"] = () => { throw new Error("worktree hazırlanıyor"); };
    show();
    fireEvent.click(await openBtn());
    fireEvent.click(await screen.findByRole("button", { name: "Codex" }));
    expect((await screen.findByRole("alert")).textContent).toBe("worktree hazırlanıyor");
    expect((screen.getByRole("button", { name: "gitti için terminal aç" }) as HTMLButtonElement).disabled).toBe(true);
  });
  it("yeni worktree oluşunca o satırın araç seçimi açık gelir", async () => {
    handlers["worktree.branches"] = () => ({ project_id: "p", branches: ["master"], default: "master" });
    handlers["worktree.create"] = () => { items = [...items, wt({ id: "w3", branch: "taze" })]; return { state: "done", worktree_id: "w3" }; };
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Yeni worktree" }));
    fireEvent.change(screen.getByLabelText("Yeni dalın adı"), { target: { value: "taze" } });
    fireEvent.click(screen.getByRole("button", { name: "Oluştur" }));
    expect(await screen.findByRole("group", { name: "taze içinde açılacak araç" })).toBeTruthy();
    expect(opened()).toEqual([]);
  });
  it("liste yüklenirken açılan araç seçimi tam liste gelince kapanmaz", async () => {
    let ready: (v: unknown) => void = () => undefined;
    handlers["worktree.list"] = () => new Promise((r) => { ready = r; });
    show();
    fireEvent.click(await screen.findByRole("button", { name: "özellik/a için terminal aç" }));
    ready({ project_id: "p", available: true, items, truncated: false });
    await screen.findByRole("button", { name: "Yeni worktree" });
    expect(screen.getByRole("group", { name: "özellik/a içinde açılacak araç" })).toBeTruthy();
  });
  it("eski daemon'da yalın listede de araç seçilir", async () => {
    handlers["worktree.list"] = () => { throw new Error("bilinmeyen komut"); };
    show();
    fireEvent.click(await screen.findByRole("button", { name: "özellik/a için terminal aç" }));
    fireEvent.click(await screen.findByRole("button", { name: "PowerShell" }));
    await waitFor(() => expect(opened()).toEqual([expect.objectContaining({ profile: "pwsh", worktree_id: "w1" })]));
  });
});
