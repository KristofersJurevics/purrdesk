import { describe, expect, it } from "vitest";
import { readDraft, saveDraft, slashSuggestions } from "./chatView";

describe("sohbet görünümü yazma yardımcıları", () => {
  it("taslak terminal başına saklanır, boş taslak silinir", () => {
    saveDraft("t1", "yarım istem");
    saveDraft("t2", "başka");
    expect(readDraft("t1")).toBe("yarım istem");
    expect(readDraft("t2")).toBe("başka");
    saveDraft("t1", "");
    expect(readDraft("t1")).toBe("");
  });

  it("/ önerileri ajana göre, yalnız boşluksuz komut taslağında", () => {
    expect(slashSuggestions("claude", "/co").map((c) => c.cmd)).toEqual(["/compact", "/context", "/cost"]);
    expect(slashSuggestions("codex", "/n").map((c) => c.cmd)).toEqual(["/new"]);
    expect(slashSuggestions("claude", "/compact")).toEqual([]);
    expect(slashSuggestions("claude", "/compact şimdi")).toEqual([]);
    expect(slashSuggestions("claude", "merhaba")).toEqual([]);
    expect(slashSuggestions("claude", "/").length).toBeLessThanOrEqual(6);
    expect(slashSuggestions("claude", "/ex")).toEqual([]);
  });
});
