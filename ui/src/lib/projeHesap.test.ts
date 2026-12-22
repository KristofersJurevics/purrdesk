import { beforeEach, describe, expect, it, vi } from "vitest";

const calls: { method: string; params: Record<string, unknown> }[] = [];
vi.mock("../app/connection", () => ({
  client: {
    request: vi.fn(async (method: string, params: Record<string, unknown>) => {
      calls.push({ method, params });
      if (method === "terminal.open") return { id: `t${calls.length}`, launch_id: "l", profile: params.profile, title: "x", cwd: "C:/x", status: "running", started_at: 1, last_activity_at: 1 };
      if (method === "account.remove") return { accounts: [] };
      return {};
    }),
  },
}));

import { openTerminal, rememberProjectAccount, removeAccount } from "../app/actions";
import { PROJECT_ACCOUNTS_KEY, rememberedAccountId, withoutProjectAccount } from "./accounts";
import type { AccountSummary } from "./protocol.gen";
import { useStore } from "./store";

const acc = (id: string, over: Partial<AccountSummary> = {}) => ({ id, tool: "claude", label: id, ...over }) as AccountSummary;
const inProject = (projectId: string) => ({ kind: "project", projectId }) as const;
const opened = () => calls.filter((c) => c.method === "terminal.open").map((c) => c.params.account_id);

describe("proje başına hesap", () => {
  beforeEach(() => {
    calls.length = 0;
    useStore.setState({ accounts: [acc("a", { launch_default: true }), acc("b")], settings: {}, terminals: [], selectedAccounts: {} });
  });

  it("seçim proje + araç için hatırlanır; başka proje ve proje dışı açılış etkilenmez", async () => {
    rememberProjectAccount("claude", inProject("Ödev klasörü"), "b");
    await openTerminal("claude", inProject("Ödev klasörü"));
    await openTerminal("claude", inProject("öteki"));
    await openTerminal("claude", { kind: "chief" });
    await openTerminal("codex", inProject("Ödev klasörü"));
    expect(opened()).toEqual(["b", undefined, undefined, undefined]);
  });

  it("açıkça verilen hesap hatırlananı ezer; proje dışı seçim yazılmaz", async () => {
    rememberProjectAccount("claude", inProject("p"), "b");
    await openTerminal("claude", inProject("p"), { accountId: "a" });
    expect(opened()).toEqual(["a"]);
    calls.length = 0;
    rememberProjectAccount("claude", { kind: "chief" }, "b");
    expect(calls).toEqual([]);
  });

  it("hatırlanan hesap silinmişse global varsayılana düşer ve silince kayıt temizlenir", async () => {
    const map = { p: { claude: "yok", codex: "c" } };
    expect(rememberedAccountId(useStore.getState().accounts, "claude", "p", { [PROJECT_ACCOUNTS_KEY]: map })).toBeNull();
    expect(withoutProjectAccount(map, "c")).toEqual({ p: { claude: "yok" } });
    rememberProjectAccount("claude", inProject("p"), "b");
    await removeAccount("b");
    expect(useStore.getState().settings[PROJECT_ACCOUNTS_KEY]).toEqual({});
  });

  it("bozuk ayar değeri yok sayılır", () => {
    for (const bad of [null, 3, "x", [], { p: null }]) {
      expect(rememberedAccountId([acc("a")], "claude", "p", { [PROJECT_ACCOUNTS_KEY]: bad })).toBeNull();
    }
  });
});
