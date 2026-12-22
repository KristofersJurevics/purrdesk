// @vitest-environment jsdom
import { createElement } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const sent: string[] = [];
vi.mock("./termPool", () => ({
  pinTermInstance: () => undefined,
  sendPromptToTerminal: async (_tid: string, text: string) => { sent.push(text); return "sent"; },
  interruptTerminal: () => true,
}));
vi.mock("../app/connection", () => ({ client: { request: vi.fn(async () => { throw new Error("yok"); }) } }));

import type { Agent, Terminal } from "../lib/protocol.gen";
import { useStore } from "../lib/store";
import { ChatPane } from "./ChatPane";
import { resetPromptQueue, usePromptQueue } from "./promptQueue";

const agent: Agent = {
  session_id: "s1", provider: "claude", state: "running", turns_done: 0, attention: false, confidence: "certain",
  subagents: 0, terminal_id: "t1", started_at: 1, updated_at: 1,
};

describe("sohbet görünümünde kuyruk", () => {
  afterEach(() => { cleanup(); resetPromptQueue(); });

  it("ajan meşgulken Enter terminale yazmaz, görünür kuyruğa alır; düzenlenir ve silinir", () => {
    useStore.setState({ loaded: true, agents: [agent], terminals: [{ id: "t1", status: "running" } as Terminal], settings: {} });
    render(createElement(ChatPane, { terminalId: "t1", onShowTerminal: () => undefined }));
    const box = screen.getByRole("combobox") as HTMLTextAreaElement;
    fireEvent.change(box, { target: { value: "sonra testleri koş" } });
    fireEvent.keyDown(box, { key: "Enter" });
    expect(sent).toEqual([]);
    expect(box.value).toBe("");
    expect(screen.getByText("sonra testleri koş")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /^(Düzenle|Edit)$/ }));
    const edit = screen.getByRole("textbox", { name: /Sıradaki istemi düzenle|Edit queued prompt/ });
    fireEvent.change(edit, { target: { value: "yalnız birim testleri" } });
    fireEvent.keyDown(edit, { key: "Enter" });
    expect(usePromptQueue.getState().queues.t1.items.map((x) => x.text)).toEqual(["yalnız birim testleri"]);

    fireEvent.click(screen.getByRole("button", { name: /^(Sil|Delete)$/ }));
    expect(usePromptQueue.getState().queues.t1).toBeUndefined();
    expect(sent).toEqual([]);
  });
});
