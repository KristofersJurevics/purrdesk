// 0.5.0 Fırsat #4: birleşik kota + maliyet şeridi (kaynak/kesinlik, TR/EN, LimitPage/LimitPill/BudgetStrip).
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { AccountSummary, AccountUsage, LocalUsage, QuotaState } from "./protocol.gen";
import { useStore } from "./store";
import type { Store } from "./store";
import { buildKotaSeridi, yerelOzet } from "./kotaSeridi";
import { formatKotaPct, formatKotaUsd, kotaCopy, kotaDil, yerelNotText } from "../metin/kota";

vi.mock("../app/connection", () => ({ client: { request: vi.fn(() => Promise.resolve({})) } }));
const { LimitPill } = await import("../components/LimitPill");
const { LimitPage } = await import("../views/panel/LimitPage");
const { KotaSeridi } = await import("../components/KotaSeridi");
const { BudgetStrip } = await import("../views/home/BudgetStrip");

const NOW = 1_800_000_000_000;
const use = (o: Partial<AccountUsage>): AccountUsage => ({ stale: false, measured_at: NOW, ...o });
const acc = (id: string, label: string, usage: AccountUsage | null, def = false): AccountSummary => ({
  id, label, tool: "claude", order: 1, uses_home_config: false, launch_default: def, logged_in: true, email: null, usage,
});
const apiAcc = (id: string, label: string, pct: number | null, cost: number): AccountSummary => ({
  id, label, tool: "api", order: 1, uses_home_config: false, launch_default: false, logged_in: null, email: null, usage: null,
  api: {
    provider: "openai", base_url: null, key_present: true, key_hint: "WXYZ", budget_usd: pct == null ? null : 20,
    month_cost_usd: cost, month_calls: 3, month_input_tokens: 10, month_output_tokens: 5, unpriced_calls: 0,
    budget_state: pct == null ? "none" : pct >= 100 ? "over" : pct >= 80 ? "warn" : "ok",
    budget_pct: pct, paused: false, auto_pause: false, paid_ack: true, calls_total: 3,
    last_ok_at: null, last_error_at: null, last_error: null,
  },
});
const lu = (o: Partial<LocalUsage>): LocalUsage => ({
  provider: "claude", window: "5h", pct: 60, cost_usd: 1.25, tokens_in: 1000, tokens_out: 200,
  certainty: "measured", cost_certainty: "estimated", measured_at: NOW - 1000, ...o,
});
const syncStore = (patch: Partial<Store>) => {
  useStore.setState(patch);
  Object.assign(useStore.getInitialState(), useStore.getState());
};

beforeEach(() => {
  vi.stubGlobal("window", { location: { hash: "#/" }, history: { state: { i: 0 }, pushState: vi.fn(), replaceState: vi.fn(), back: vi.fn() }, addEventListener: vi.fn() });
  vi.stubGlobal("document", { documentElement: { dataset: {} } });
  syncStore({ accounts: [], limit: null, quota: null, selectedAccounts: {}, settings: {}, profiles: [] } as Partial<Store>);
});

describe("buildKotaSeridi: tek model + kaynak/kesinlik", () => {
  it("resmî Claude, yerel kullanım, havuz, Antigravity ve API satırlarını kaynaklarıyla toplar", () => {
    const quota: QuotaState = {
      antigravity_last_error_at: null,
      pool: { pct: 33, label: "Evren", measured_at: NOW, certainty: "measured" },
      antigravity: { status: "no_error_seen", checked_at: NOW, reason: "temiz", last_error_at: null, resets_at: null, last_activity_at: null },
      local_usage: [
        lu({ provider: "claude", window: "5h", pct: 62.5, cost_usd: 1.25 }),
        lu({ provider: "codex", window: "5h", pct: 37.5, cost_usd: null, tokens_in: 500, tokens_out: 100 }),
        lu({ provider: "opencode", window: "7d", pct: null, cost_usd: null }),
      ],
      local_usage_note: "son 30 günde yerel kullanım kaydı yok",
    };
    const accounts = [acc("a", "Ana", use({ five_hour_pct: 41, weekly_pct: 7, five_hour_certainty: "official", weekly_certainty: "official" }), true),
      apiAcc("api1", "Okul", 85, 17)];
    const m = buildKotaSeridi({ accounts, quota, now: NOW, lang: "tr" });
    expect(m.hasAny).toBe(true);
    const byId = Object.fromEntries(m.rows.map((r) => [r.id, r]));
    expect(byId["claude-5h"]).toMatchObject({ certainty: "official", kaynakAnahtar: "official", pctText: "%41" });
    expect(byId["claude-5h"].kaynak).toBe("sağlayıcının kendi alanı");
    expect(byId["yerel-claude-5h"]).toMatchObject({ tur: "kullanim", certainty: "measured", costCertainty: "estimated", costText: "$1,25", kaynakAnahtar: "localUsage" });
    expect(byId["yerel-codex-5h"].costText).toBeNull();
    expect(byId["yerel-opencode-7d"]).toMatchObject({ pct: null, pctText: "bilinmiyor", costText: null });
    expect(byId["havuz"]).toMatchObject({ pct: 33, kaynakAnahtar: "pool" });
    expect(byId["antigravity"]).toMatchObject({ tur: "durum", pctText: "bilinmiyor", certainty: null });
    expect(byId["api-api1"]).toMatchObject({ pct: 85, certainty: "estimated", costText: "$17,00" });
    expect(m.note).toBe("son 30 günde yerel kullanım kaydı yok");
    // hiçbir yerde 0 uydurulmaz
    expect(m.rows.find((r) => r.id === "yerel-opencode-7d")?.pct).toBeNull();
  });

  it("kaynak yoksa not null ve boş model; veri yokken 0 yazılmaz", () => {
    const m = buildKotaSeridi({ accounts: [], quota: { antigravity_last_error_at: null, local_usage: [], local_usage_note: "yerel kullanım kaynağı yok (Claude/Codex/OpenCode dizinleri bulunamadı)" }, now: NOW, lang: "tr" });
    expect(m.hasAny).toBe(false);
    expect(m.rows).toEqual([]);
    expect(m.note).toContain("kaynağı yok");
  });

  it("EN metinleri kaynak/kesinlik ve bilinmeyen maliyeti çevirir", () => {
    const quota: QuotaState = {
      antigravity_last_error_at: null,
      local_usage: [
        lu({ provider: "codex", window: "30d", pct: 12, cost_usd: null, cost_certainty: "estimated" }),
        lu({ provider: "claude", window: "5h", pct: 55, cost_usd: 0.5 }),
      ],
      local_usage_note: "son 30 günde yerel kullanım kaydı yok",
    };
    const m = buildKotaSeridi({ accounts: [], quota, now: NOW, lang: "en" });
    const r = m.rows[0];
    expect(r).toMatchObject({ label: "Codex", pencere: "30 days", pctText: "12%", kaynak: "local usage file", certainty: "measured", costCertainty: "estimated" });
    expect(m.note).toBe("no local usage recorded in the last 30 days");
    syncStore({ quota } as Partial<Store>);
    const html = renderToStaticMarkup(createElement(KotaSeridi, { lang: "en" }));
    expect(html).toContain("local usage file");
    expect(html).toContain("measured");
    expect(html).toContain("estimated");
    expect(html).toContain("cost unknown");
    expect(html).not.toContain("yerel kullanım dosyası");
  });

  it("TR/EN sözlükleri eksiksiz; biçimleyiciler dile duyarlı", () => {
    for (const lang of ["tr", "en"] as const) {
      const c = kotaCopy(lang);
      expect(c.seritBaslik.length).toBeGreaterThan(3);
      expect(c.yerelAciklama.length).toBeGreaterThan(20);
      expect(Object.values(c.kesinlik).every((v) => v.length > 2)).toBe(true);
      expect(Object.keys(c.kaynaklar).sort()).toEqual(["accountFile", "agyLog", "apiCounter", "localUsage", "official", "pool", "vaultFile"].sort());
      expect(Object.values(c.kaynaklar).every((v) => v.length > 2)).toBe(true);
      expect(Object.values(c.pencere).every((v) => v.length > 1)).toBe(true);
      expect(Object.values(c.saglayici).every((v) => v.length > 1)).toBe(true);
    }
    expect(kotaDil("en-US")).toBe("en");
    expect(kotaDil("tr-TR")).toBe("tr");
    expect(formatKotaPct(12.5, "tr")).toBe("%12,5");
    expect(formatKotaPct(12.5, "en")).toBe("12.5%");
    expect(formatKotaUsd(1.5, "tr")).toBe("$1,50");
    expect(formatKotaUsd(1.5, "en")).toBe("$1.50");
    expect(formatKotaUsd(null, "en")).toBeNull();
    expect(yerelNotText("bazı yerel kaynaklar okunamadı: opencode", "en")).toBe("some local sources could not be read: opencode");
    expect(yerelNotText("yerel kullanım kaynağı yok (Claude/Codex/OpenCode dizinleri bulunamadı)", "en")).toContain("no local usage source");
    expect(yerelNotText("özel metin", "tr")).toBe("özel metin");
  });

  it("yerelOzet 5 saatlik maliyeti yalnız tüm fiyatlar biliniyorsa toplar", () => {
    expect(yerelOzet(null)).toBeNull();
    expect(yerelOzet({ antigravity_last_error_at: null, local_usage: [] })).toBeNull();
    const all = yerelOzet({ antigravity_last_error_at: null, local_usage: [
      lu({ provider: "claude", cost_usd: 1.25 }), lu({ provider: "codex", cost_usd: 0.5 }),
    ] }, "tr");
    expect(all).toEqual({ costText: "$1,75", rowCount: 2 });
    const partial = yerelOzet({ antigravity_last_error_at: null, local_usage: [
      lu({ provider: "claude", cost_usd: 1.25 }), lu({ provider: "codex", cost_usd: null }),
    ] }, "tr");
    expect(partial).toEqual({ costText: null, rowCount: 2 });
  });
});

describe("arayüz: LimitPage / LimitPill / BudgetStrip", () => {
  const quotaWithLocal = (): QuotaState => ({
    antigravity_last_error_at: null,
    local_usage: [
      lu({ provider: "claude", window: "5h", pct: 62.5, cost_usd: 1.25 }),
      lu({ provider: "codex", window: "5h", pct: 37.5, cost_usd: null }),
    ],
    local_usage_note: "bazı yerel kaynaklar okunamadı: opencode",
  });

  it("LimitPage birleşik şeridi, kaynak/kesinlik etiketlerini ve notu gösterir", () => {
    syncStore({ quota: quotaWithLocal() } as Partial<Store>);
    const html = renderToStaticMarkup(createElement(LimitPage));
    expect(html).toContain("Birleşik kota ve maliyet");
    expect(html).toContain('data-testid="kota-seridi"');
    expect(html).toContain("yerel kullanım dosyası");
    expect(html).toContain("ölçülen");
    expect(html).toContain("tahmini");
    expect(html).toContain("$1,25");
    expect(html).toContain("maliyet bilinmiyor");
    expect(html).toContain("bazı yerel kaynaklar okunamadı: opencode");
    // mevcut bölümler korunur
    expect(html).toContain("Henüz limit ölçümü yok");
    expect(html).toContain("Antigravity (Gemini)");
  });

  it("LimitPage veri yokken dürüst boş şerit gösterir", () => {
    const html = renderToStaticMarkup(createElement(LimitPage));
    expect(html).toContain('data-testid="kota-seridi"');
    expect(html).toContain('data-empty="true"');
    expect(html).toContain("Kaynak yok");
    expect(html).not.toMatch(/%0[^0-9,]/);
  });

  it("LimitPill yerel maliyet özetini ekler; veri yokken eski nötr boş düğme kalır", () => {
    const empty = renderToStaticMarkup(createElement(LimitPill));
    expect(empty).toContain('data-empty="true"');
    expect(empty).toContain("veri yok");
    syncStore({ quota: quotaWithLocal() } as Partial<Store>);
    const html = renderToStaticMarkup(createElement(LimitPill));
    expect(html).not.toContain('data-empty="true"');
    expect(html).toContain('data-testid="limit-yerel-ozet"');
    // codex fiyatı bilinmiyor: toplam uydurulmaz
    expect(html).toContain("maliyet bilinmiyor");
    syncStore({ quota: { antigravity_last_error_at: null, local_usage: [lu({ provider: "claude", cost_usd: 1.25 })] } } as Partial<Store>);
    const html2 = renderToStaticMarkup(createElement(LimitPill));
    expect(html2).toContain("$1,25");
    expect(html2).toContain("tahmini");
  });

  it("BudgetStrip ana ekranda tek şerit olarak yerel kota/maliyeti gösterir; bütçe uyarısıyla birlikte çalışır", () => {
    expect(renderToStaticMarkup(createElement(BudgetStrip))).toBe("");
    syncStore({ accounts: [apiAcc("api1", "Okul", 85, 17)], quota: quotaWithLocal() } as Partial<Store>);
    const html = renderToStaticMarkup(createElement(BudgetStrip));
    expect(html).toContain('data-testid="butce-satiri"');
    expect(html).toContain('data-testid="home-kota-seridi"');
    expect(html).toContain("Birleşik kota ve maliyet");
    expect(html).toContain("$1,25");
    syncStore({ accounts: [], quota: quotaWithLocal() } as Partial<Store>);
    const onlyLocal = renderToStaticMarkup(createElement(BudgetStrip));
    expect(onlyLocal).not.toContain('data-testid="butce-satiri"');
    expect(onlyLocal).toContain('data-testid="home-kota-seridi"');
  });

  it("store applyQuotaLocal mevcut kota durumunu bozmadan birleştirir", () => {
    syncStore({ quota: { antigravity_last_error_at: 5, pool: null, pool_configured: true } } as Partial<Store>);
    useStore.getState().applyQuotaLocal({ local_usage: [lu({})], local_usage_note: null, scanned_at: NOW });
    const q = useStore.getState().quota;
    expect(q?.antigravity_last_error_at).toBe(5);
    expect(q?.pool_configured).toBe(true);
    expect(q?.local_usage?.length).toBe(1);
  });
});
