// Kurulum akışı: ilerleme olayı kaybolsa ya da bağlantı kopasa bile bekleme kilitlenmez.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SetupStatus } from "../lib/protocol.gen";
import { useStore } from "../lib/store";
import type { Store } from "../lib/store";

let requestImpl: (method: string, params: Record<string, unknown>) => Promise<unknown> = () => Promise.resolve({});
vi.mock("./connection", () => ({
  client: { request: vi.fn((method: string, params: Record<string, unknown>) => requestImpl(method, params)) },
}));

const { installSetupTargets, SETUP_INSTALL_TIMEOUT_MS } = await import("./actions/setupActions");

const status: SetupStatus = {
  tools: [{ target: "claude", state: "yok", version: null, path: null, note: null, manual_url: "https://example.test" }],
  busy: null,
  last: [],
};

const syncStore = (patch: Partial<Store>) => {
  useStore.setState(patch);
  Object.assign(useStore.getInitialState(), useStore.getState());
};

const flush = async () => {
  for (let i = 0; i < 6; i++) await Promise.resolve();
};

beforeEach(() => {
  syncStore({ conn: "online", setup: status, setupOpen: true });
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  requestImpl = () => Promise.resolve({});
});

describe("installSetupTargets kilitlenme koruması", () => {
  it("ilerleme olayı hiç gelmezken bağlantı koparsa bekleme biter, busy temizlenir ve hata yazılır", async () => {
    requestImpl = (method) => {
      if (method === "setup.install") return Promise.resolve({ ...status, busy: "claude", last: [{ target: "claude", phase: "hazirlaniyor", message: null }] });
      if (method === "setup.status") return Promise.resolve(status);
      return Promise.resolve({});
    };

    const p = installSetupTargets(["claude"]);
    await flush();
    // Daemon yanıtı geldi ama bitiş olayı hiç gelmedi; bu sırada bağlantı kopsun.
    useStore.getState().setConn("offline");
    await p;

    const st = useStore.getState().setup;
    expect(st?.busy).toBeNull();
    expect(st?.last?.find((x) => x.target === "claude")?.phase).toBe("hata");
  });

  it("ilerleme olayı gelmezse zaman aşımı bekleme biter ve hata yazılır", async () => {
    vi.useFakeTimers();
    requestImpl = (method) => {
      if (method === "setup.install") return Promise.resolve({ ...status, busy: "claude", last: [{ target: "claude", phase: "hazirlaniyor", message: null }] });
      if (method === "setup.status") return Promise.resolve(status);
      return Promise.resolve({});
    };

    const p = installSetupTargets(["claude"]);
    await flush();
    await vi.advanceTimersByTimeAsync(SETUP_INSTALL_TIMEOUT_MS + 1);
    await p;

    const st = useStore.getState().setup;
    expect(st?.busy).toBeNull();
    expect(st?.last?.find((x) => x.target === "claude")?.phase).toBe("hata");
  });
});
