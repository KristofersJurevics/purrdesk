import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { ActivityItem, Agent } from "../../lib/protocol.gen";
import { applyEvent, emptyServerData, useStore } from "../../lib/store";
import { HomeStrips, STRIP_LIVE_LIMIT } from "./HomeStrips";

const act = (id: string): ActivityItem => ({
  id, ts: 1, kind: "tool.start", session_id: "s1", terminal_id: "t1", project_id: null, detail: {},
});

const agent = (i: number): Agent => ({
  session_id: `s${i}`, provider: "claude", state: "running", attention: false, confidence: "certain",
  terminal_id: null, project_id: null, subagents: 0, error_tool: null, started_at: 1, updated_at: 2,
} as unknown as Agent);

describe("ana ekran etkinlik yenileme koruması", () => {
  it("aynı kimlikli activity.appended olayı yeni dizi üretmez", () => {
    const item = act("a1");
    const s0 = { ...emptyServerData(), activity: [item] };
    expect(applyEvent(s0, "activity.appended", item)).toBe(s0);
    const s1 = applyEvent(s0, "activity.appended", act("a2"));
    expect(s1).not.toBe(s0);
    expect(s1.activity.map((x) => x.id)).toEqual(["a2", "a1"]);
  });

  it("canlı ajan şeridi görünür satır sayısını sınırlar", () => {
    const count = STRIP_LIVE_LIMIT + 5;
    useStore.setState({
      agents: Array.from({ length: count }, (_, i) => agent(i)),
      attention: [], terminals: [], projects: [], settings: {}, accounts: [],
    });
    Object.assign(useStore.getInitialState(), useStore.getState());
    const html = renderToStaticMarkup(createElement(HomeStrips));
    expect((html.match(/role="listitem" class="agent-row/g) ?? []).length).toBe(STRIP_LIVE_LIMIT);
    expect(html).toContain("5 ajan daha gösterilmiyor");
  });
});
