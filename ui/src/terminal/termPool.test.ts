// @vitest-environment jsdom
// Terminal havuzu: terminal store'dan silinince soket/örnek bırakılır ve sohbet verisi temizlenir.
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Terminal } from "../lib/protocol.gen";
import { useStore } from "../lib/store";
import { openChatPanes, readDraft, rememberPrompt, saveDraft } from "./chatView";

interface FakeSocket {
  id: string;
  writes: string[];
  writeResult: boolean;
  disposed: boolean;
  handlers: { onState?: (s: string, d?: string) => void };
}

const sockets: FakeSocket[] = [];

vi.mock("@xterm/xterm", () => ({
  Terminal: class {
    cols = 80;
    rows = 24;
    options: Record<string, unknown> = {};
    unicode = { activeVersion: "" };
    buffer = { active: { viewportY: 0, baseY: 0 } };
    loadAddon() {}
    open() {}
    refresh() {}
    dispose() {}
    onData() {}
    onBinary() {}
    onResize() {}
    attachCustomKeyEventHandler() {}
    reset() {}
    write(_d: string, cb?: () => void) { cb?.(); }
    scrollToBottom() {}
    scrollToLine() {}
  },
}));
vi.mock("@xterm/addon-fit", () => ({ FitAddon: class { proposeDimensions() { return null; } fit() {} } }));
vi.mock("@xterm/addon-unicode11", () => ({ Unicode11Addon: class {} }));
vi.mock("@xterm/addon-web-links", () => ({ WebLinksAddon: class {} }));
vi.mock("@xterm/addon-webgl", () => ({ WebglAddon: class { dispose() {} } }));
vi.mock("../app/actions", () => ({ openBrowserUrl: vi.fn(async () => true) }));
vi.mock("./termSocket", () => ({
  TermSocket: class implements FakeSocket {
    writes: string[] = [];
    writeResult = true;
    disposed = false;
    constructor(public id: string, _getInfo: unknown, public handlers: FakeSocket["handlers"], _size: unknown) {
      sockets.push(this);
    }
    start() {}
    dispose() { this.disposed = true; }
    reattach() {}
    resize() {}
    write(text: string) { this.writes.push(text); return this.writeResult; }
    writeBinary() {}
  },
}));

const { acquireTermInstance, disposeTermInstance, pruneTermPool, releaseTermInstance, sendPromptToTerminal } = await import("./termPool");

const term = (id: string): Terminal => ({
  id, launch_id: "l", project_id: null, profile: "pwsh", title: id, cwd: "C:/x",
  status: "running", started_at: 0, last_activity_at: 0,
});

beforeEach(() => {
  sockets.length = 0;
  useStore.setState({ terminals: [] });
  document.body.innerHTML = "";
});

describe("termPool temizliği", () => {
  it("park edilmiş örnek budanınca eski soket kapatılır, yeniden alınca yeni soket açılır", () => {
    const host = document.createElement("div");
    document.body.appendChild(host);
    acquireTermInstance("t1", host, false);
    expect(sockets).toHaveLength(1);
    releaseTermInstance("t1", host);
    pruneTermPool(new Set());
    expect(sockets[0].disposed).toBe(true);
    acquireTermInstance("t1", host, false);
    expect(sockets).toHaveLength(2);
    expect(sockets[1].disposed).toBe(false);
    disposeTermInstance("t1");
  });

  it("terminal store'dan silinince örnek bırakılır ve taslak/istem/sohbet bölmesi temizlenir", () => {
    const host = document.createElement("div");
    document.body.appendChild(host);
    useStore.setState({ terminals: [term("t9")] });
    acquireTermInstance("t9", host, false);
    saveDraft("t9", "yarım istem");
    rememberPrompt("t9", "gönderilen istem");
    openChatPanes.add("t9");

    useStore.setState({ terminals: [] });

    expect(sockets[0].disposed).toBe(true);
    expect(readDraft("t9")).toBe("");
    expect(openChatPanes.has("t9")).toBe(false);
  });

  it("sohbet istemi gövdeyi ve Enter'ı tek yazmada gönderir; yazılamazsa false döner", () => {
    const host = document.createElement("div");
    document.body.appendChild(host);
    const inst = acquireTermInstance("t2", host, false);
    inst.state = "online";
    expect(sendPromptToTerminal("t2", "merhaba")).toBe(true);
    expect(sockets[0].writes).toEqual(["merhaba\r"]);
    expect(sendPromptToTerminal("t2", "satır 1\nsatır 2")).toBe(true);
    expect(sockets[0].writes.at(-1)).toBe("\x1b[200~satır 1\nsatır 2\x1b[201~\r");
    sockets[0].writeResult = false;
    expect(sendPromptToTerminal("t2", "kopuk")).toBe(false);
    disposeTermInstance("t2");
  });
});
