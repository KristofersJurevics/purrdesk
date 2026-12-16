import { describe, expect, it } from "vitest";
import { ARAMA_EN, ARAMA_KINDS, ARAMA_TABS, ARAMA_TR, aramaCopy } from "../metin/arama";
import {
  GLOBAL_SEARCH_LIMIT, GLOBAL_SEARCH_MIN_QUERY, globalResultHint, globalResultTitle, globalSearchQueryOk,
  resultAction, tabCount,
} from "./arama";
import type { SearchGlobalResult } from "./protocol.gen";

const snip = [{ text: "x", hit: true }];

function res(over: Partial<SearchGlobalResult>): SearchGlobalResult {
  return { kind: "turn", id: "turn:s:0", title: "Başlık", snippet: snip, ...over };
}

describe("#14 küresel arama metinleri (TR/EN)", () => {
  it("sekmeler ve tür etiketleri iki dilde tamdır", () => {
    expect(ARAMA_TABS).toEqual(["all", "turn", "session", "template", "file", "project"]);
    expect(ARAMA_KINDS).toHaveLength(5);
    for (const k of ARAMA_KINDS) {
      expect(ARAMA_TR.sekmeler[k]).toBeTruthy();
      expect(ARAMA_EN.sekmeler[k]).toBeTruthy();
      expect(ARAMA_TR.sonucTur[k]).not.toBe(ARAMA_EN.sonucTur[k]);
    }
    expect(aramaCopy("tr").sekmeler.all).toBe("Tümü");
    expect(aramaCopy("en").sekmeler.all).toBe("All");
    expect(aramaCopy("tr").sonuclar).toBe("Sonuçlar");
    expect(aramaCopy("en").sonuclar).toBe("Results");
    expect(aramaCopy("tr").dahaFazla(30, 40)).toContain("30 / 40");
    expect(aramaCopy("en").dahaFazla(30, 40)).toContain("results");
    expect(aramaCopy("en").sablonUygunYok).not.toBe(aramaCopy("tr").sablonUygunYok);
  });

  it("sorgu eşiği 2 anlamlı karakterdir ve varsayılan limit 30'dur", () => {
    expect(GLOBAL_SEARCH_MIN_QUERY).toBe(2);
    expect(GLOBAL_SEARCH_LIMIT).toBe(30);
    expect(globalSearchQueryOk("")).toBe(false);
    expect(globalSearchQueryOk('" *')).toBe(false);
    expect(globalSearchQueryOk("ıs")).toBe(true);
    expect(globalSearchQueryOk("ıa")).toBe(true);
  });
});

describe("#14 sonuç tıklama hedefleri ve ipuçları", () => {
  it("tur/tur-arşiv/dosya/oturum doğru eylemi üretir", () => {
    expect(resultAction(res({ session_id: "s1", seq: 3, origin: "history" }))).toEqual(
      { kind: "history", sessionId: "s1", seq: 3 });
    expect(resultAction(res({ session_id: "a1", seq: 0, origin: "archive" }))).toEqual(
      { kind: "sohbet", sessionId: "a1", idx: 0 });
    expect(resultAction(res({ kind: "session", id: "session:s1", session_id: "s1", origin: "history" }))).toEqual(
      { kind: "history", sessionId: "s1", seq: null });
    expect(resultAction(res({ kind: "file", id: "file:s1:2:a.py", session_id: "s1", seq: 2, origin: "history" }))).toEqual(
      { kind: "history", sessionId: "s1", seq: 2 });
    expect(resultAction(res({ kind: "template", id: "tpl:planla" }))).toEqual(
      { kind: "template", templateId: "planla" });
    expect(resultAction(res({ kind: "project", id: "project:masa", project: "masa" }))).toEqual(
      { kind: "project", projectId: "masa" });
    expect(resultAction(res({ kind: "session", id: "session:yok" }))).toBeNull();
  });

  it("başlık ve ipucu türlere göre dolar", () => {
    expect(globalResultTitle(res({ title: "" }))).toBe("Adsız oturum");
    expect(globalResultTitle(res({ kind: "file", title: "a.py" }))).toBe("a.py");
    const now = new Date(2026, 11, 16, 12, 0).getTime();
    const ts = new Date(2026, 11, 16, 9, 5).getTime();
    expect(globalResultHint(res({ ts }), now)).toBe("09:05");
    expect(globalResultHint(res({ kind: "project", subtitle: "Masa", ts }), now)).toBe("Masa");
    expect(globalResultHint(res({ kind: "file", subtitle: "Oturum", ts }), now)).toBe("Oturum · 09:05");
  });

  it("sekme rozeti sayıları tümü ve tek tür için toplanır", () => {
    expect(tabCount("all", { turn: 2, session: 1, template: 3 })).toBe(6);
    expect(tabCount("template", { turn: 2, template: 3 })).toBe(3);
    expect(tabCount("file", {})).toBe(0);
  });
});
