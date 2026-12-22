// Alanı eksik kartların sayısı Projeler sayfasında görünür; eksik yoksa not çizilmez.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { applyEvent, applySnapshot, emptyServerData } from "../../lib/store";
import type { SkippedCards, Snapshot } from "../../lib/protocol.gen";

vi.mock("../../app/connection", () => ({ client: { request: vi.fn(() => Promise.resolve({})) } }));

const { SkippedCardsNote } = await import("./Projects");
const html = (cards: SkippedCards | null) => renderToStaticMarkup(createElement(SkippedCardsNote, { cards }));

describe("listeye giremeyen kartlar", () => {
  it("toplamı ve yalnız sıfırdan büyük eksikleri yazar", () => {
    const out = html({ frontmatter: 0, sensitivity: 2, type: 1, id: 0 });
    expect(out).toContain("3 proje kartı listede değil");
    expect(out).toContain("2 × sensitivity satırı yok ya da E0-E3 değil");
    expect(out).toContain("1 × type: proje satırı yok");
    expect(out).not.toContain("id satırı yok");
  });

  it("eksik yoksa hiçbir şey çizilmez", () => {
    expect(html(null)).toBe("");
    expect(html({ frontmatter: 0, sensitivity: 0, type: 0, id: 0 })).toBe("");
  });

  it("anlık görüntüden ve olaydan gelir, düzelince kalkar", () => {
    const snap = { projects: [], terminals: [], agents: [], tasks: [], attention: [], settings: {}, skipped_cards: { id: 1 } } as unknown as Snapshot;
    const s = applySnapshot(emptyServerData(), snap);
    expect(s.skippedCards).toEqual({ id: 1 });
    expect(applyEvent(s, "projects.changed", { projects: [] }).skippedCards).toBeNull();
  });
});
