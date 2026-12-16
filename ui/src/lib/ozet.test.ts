// 0.6.0 #13: oturum özeti / devir kartı yardımcıları ve bileşeni.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { SessionSummaryCard } from "../components/SessionSummaryCard";
import { GECMIS_EN, GECMIS_TR } from "../metin/gecmis";
import type { SessionSummary } from "./protocol.gen";
import { oneLine, summaryMarkdown } from "./ozet";

const SUMMARY: SessionSummary = {
  session_id: "11111111-2222-3333-4444-555555555555",
  goal: "Islak zemin testini yaz",
  done: ["Test eklendi.", "Araçlar: Edit×1, Read×1"],
  files: ["daemon/a.py", "daemon/b.py"],
  open_decision: "Hangi ortam?",
  next_step: "Testleri çalıştır",
  turn_count: 2,
  generated_at: 1794384000000,
};

describe("oturum özeti metinleri (TR/EN)", () => {
  it("devir kartı başlıkları ve eylemleri iki dilde ayrıdır", () => {
    expect(GECMIS_TR.ozetBaslik).toBe("Oturum Özeti / Devir Kartı");
    expect(GECMIS_EN.ozetBaslik).toBe("Session Summary / Handoff Card");
    expect(GECMIS_TR.devirKopyala).toBe("Devir Kopyala");
    expect(GECMIS_TR.ozetYenile).toBe("Özeti Yenile");
    expect(GECMIS_EN.devirKopyala).not.toBe(GECMIS_TR.devirKopyala);
    expect(GECMIS_EN.ozetYenile).not.toBe(GECMIS_TR.ozetYenile);
    expect(GECMIS_TR.hedef).toBe("Hedef");
    expect(GECMIS_EN.hedef).toBe("Goal");
  });

  it("Devir Kopyala Markdown'ı tüm bölümleri ve satır temizliğini taşır", () => {
    const tr = summaryMarkdown({ ...SUMMARY, goal: "  iki\nsatır  " }, "tr");
    expect(tr).toContain("# Oturum Özeti / Devir Kartı");
    expect(tr).toContain("**Hedef:** iki satır");
    expect(tr).toContain("## Yapılanlar");
    expect(tr).toContain("- Test eklendi.");
    expect(tr).toContain("## Dokunulan Dosyalar");
    expect(tr).toContain("- daemon/b.py");
    expect(tr).toContain("**Açık Karar:** Hangi ortam?");
    expect(tr).toContain("**Sonraki Adım:** Testleri çalıştır");
    expect(tr.endsWith("\n")).toBe(true);

    const en = summaryMarkdown({ ...SUMMARY, done: [], files: [] }, "en");
    expect(en).toContain("# Session Summary / Handoff Card");
    expect(en).toContain("**Goal:** Islak zemin testini yaz");
    expect(en).toContain("## Done\n- -");
    expect(en).toContain("## Files Touched\n- -");
    expect(oneLine(" a \n b ")).toBe("a b");
  });
});

describe("SessionSummaryCard görünümü", () => {
  it("başlık, alanlar ve iki eylem düğmesini TR/EN basar", () => {
    const tr = renderToStaticMarkup(createElement(SessionSummaryCard, { sid: SUMMARY.session_id, summary: SUMMARY, lang: "tr" }));
    expect(tr).toContain("Oturum Özeti / Devir Kartı");
    expect(tr).toContain("Devir Kopyala");
    expect(tr).toContain("Özeti Yenile");
    expect(tr).toContain("Hedef:");
    expect(tr).toContain("Islak zemin testini yaz");
    expect(tr).toContain("Yapılanlar");
    expect(tr).toContain("Dokunulan Dosyalar");
    expect(tr).toContain("Açık Karar");
    expect(tr).toContain("Sonraki Adım");
    expect(tr).toContain("Testleri çalıştır");

    const en = renderToStaticMarkup(createElement(SessionSummaryCard, { sid: SUMMARY.session_id, summary: null, lang: "en" }));
    expect(en).toContain("Session Summary / Handoff Card");
    expect(en).toContain("Copy Handoff");
    expect(en).toContain("Refresh Summary");
    expect(en).toContain("Preparing summary…");
  });
});
