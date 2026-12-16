// 0.5.0 Fırsat #4: birleşik kota + maliyet şeridi. Mevcut resmî Claude / havuz / API sayaçları ile yeni yerel
// kullanım (measured) satırlarını TEK modelde toplar; her satırda kaynak ve kesinlik etiketi taşınır.
// Değer yoksa "bilinmiyor" yazılır; 0 veya maliyet uydurulmaz.
import { useEffect } from "react";
import { client } from "../app/connection";
import { kasaLang } from "../metin/kasa";
import {
  formatKotaPct,
  formatKotaUsd,
  kotaCopy,
  kotaDil,
  yerelNotText,
  type KotaKaynakAnahtari,
  type KotaKesinlik,
} from "../metin/kota";
import { apiAccounts } from "./apiAccounts";
import { limitSummary } from "./limitView";
import type { AccountSummary, Limit, LocalUsage, QuotaState } from "./protocol.gen";
import { useStore } from "./store";

export type KotaSatirTur = "kota" | "kullanim" | "durum";

export interface KotaSatiri {
  id: string;
  tur: KotaSatirTur;
  provider: "claude" | "codex" | "opencode" | "antigravity" | "havuz" | "api";
  label: string;
  pencere: string;
  pct: number | null;
  pctText: string;
  tokensIn: number | null;
  tokensOut: number | null;
  costUsd: number | null;
  costText: string | null;
  costCertainty: KotaKesinlik | null;
  certainty: KotaKesinlik | null;
  kaynak: string;
  kaynakAnahtar: KotaKaynakAnahtari;
  measuredAt: number | null;
}

export interface KotaSeridiModel {
  rows: KotaSatiri[];
  note: string | null;
  hasAny: boolean;
}

export interface KotaSeridiGirdi {
  accounts: readonly AccountSummary[];
  selected?: Record<string, string>;
  limit?: Limit | null;
  quota?: QuotaState | null;
  now: number;
  lang?: string | null;
}

const fmtWin = (w: "5h" | "7d", c: ReturnType<typeof kotaCopy>) => c.pencere[w];

export function buildKotaSeridi(input: KotaSeridiGirdi): KotaSeridiModel {
  const lang = kotaDil(input.lang ?? kasaLang());
  const copy = kotaCopy(lang);
  const { accounts, selected, limit, quota, now } = input;
  const rows: KotaSatiri[] = [];

  // 1) Mevcut Claude resmî/hesap/vault yolu (dokunulmadan aynı limitSummary türetimi)
  const sum = limitSummary(accounts, selected, limit, now);
  if (sum.source !== "none") {
    const main = accounts.find((a) => a.id === sum.mainId);
    const certFor = (win: "5h" | "7d"): KotaKesinlik => {
      if (sum.source === "accounts") {
        const c = win === "5h" ? main?.usage?.five_hour_certainty : main?.usage?.weekly_certainty;
        return c ?? "measured";
      }
      return limit?.certainty ?? "measured";
    };
    const add = (win: "5h" | "7d", pct: number | null) => {
      if (pct == null || !Number.isFinite(pct)) return;
      const certainty = certFor(win);
      const srcKey: KotaKaynakAnahtari = certainty === "official" ? "official" : sum.source === "accounts" ? "accountFile" : "vaultFile";
      rows.push({
        id: `claude-${win}`, tur: "kota", provider: "claude",
        label: `${copy.saglayici.claude}${sum.who ? ` · ${sum.who}` : ""}`,
        pencere: fmtWin(win, copy), pct, pctText: formatKotaPct(pct, lang),
        tokensIn: null, tokensOut: null, costUsd: null, costText: null, costCertainty: null,
        certainty, kaynak: copy.kaynaklar[srcKey], kaynakAnahtar: srcKey, measuredAt: sum.measuredAt,
      });
    };
    add("5h", sum.fivePct);
    add("7d", sum.weekPct);
  }

  // 2) Yerel kullanım/maliyet satırları (Claude/Codex/OpenCode; yalnız token, maliyet, zaman)
  for (const u of quota?.local_usage ?? []) {
    const pct = u.pct ?? null;
    const cost = u.cost_usd ?? null;
    rows.push({
      id: `yerel-${u.provider}-${u.window}`, tur: "kullanim", provider: u.provider,
      label: copy.saglayici[u.provider], pencere: copy.pencere[u.window],
      pct, pctText: pct == null ? copy.bilinmiyor : formatKotaPct(pct, lang),
      tokensIn: u.tokens_in ?? 0, tokensOut: u.tokens_out ?? 0,
      costUsd: cost, costText: formatKotaUsd(cost, lang), costCertainty: u.cost_certainty ?? "estimated",
      certainty: u.certainty ?? "measured", kaynak: copy.kaynaklar.localUsage, kaynakAnahtar: "localUsage",
      measuredAt: u.measured_at ?? null,
    });
  }

  // 3) Ücretsiz API havuzu (mevcut yol)
  if (quota?.pool) {
    const cert = quota.pool.certainty ?? "measured";
    rows.push({
      id: "havuz", tur: "kota", provider: "havuz",
      label: `${copy.saglayici.havuz}${quota.pool.label ? ` · ${quota.pool.label}` : ""}`,
      pencere: "", pct: quota.pool.pct, pctText: formatKotaPct(quota.pool.pct, lang),
      tokensIn: null, tokensOut: null, costUsd: null, costText: null, costCertainty: null,
      certainty: cert, kaynak: copy.kaynaklar.pool, kaynakAnahtar: "pool",
      measuredAt: quota.pool.measured_at ?? null,
    });
  }

  // 4) Antigravity (yüzde yok; dürüst "bilinmiyor")
  if (quota?.antigravity) {
    rows.push({
      id: "antigravity", tur: "durum", provider: "antigravity", label: copy.saglayici.antigravity,
      pencere: "", pct: null, pctText: copy.bilinmiyor,
      tokensIn: null, tokensOut: null, costUsd: null, costText: null, costCertainty: null,
      certainty: null, kaynak: copy.kaynaklar.agyLog, kaynakAnahtar: "agyLog",
      measuredAt: quota.antigravity.checked_at ?? null,
    });
  }

  // 5) API anahtarı sayaçları (aylık bütçe yüzdesi + harcama)
  for (const a of apiAccounts(accounts)) {
    const pct = a.api.budget_pct ?? null;
    const cost = a.api.month_cost_usd ?? null;
    rows.push({
      id: `api-${a.id}`, tur: "kota", provider: "api", label: `${a.label} · ${copy.saglayici.api}`,
      pencere: copy.apiHarcama, pct, pctText: pct == null ? copy.bilinmiyor : formatKotaPct(pct, lang),
      tokensIn: a.api.month_input_tokens ?? null, tokensOut: a.api.month_output_tokens ?? null,
      costUsd: cost, costText: formatKotaUsd(cost, lang), costCertainty: "estimated",
      certainty: pct == null ? null : "estimated", kaynak: copy.kaynaklar.apiCounter, kaynakAnahtar: "apiCounter",
      measuredAt: a.api.last_ok_at ?? null,
    });
  }

  return { rows, note: yerelNotText(quota?.local_usage_note, lang), hasAny: rows.length > 0 };
}

/** Üst çubuk özeti: 5 saatlik pencerede bilinen yerel maliyet toplamı (eksik fiyat varsa null = bilinmiyor). */
export function yerelOzet(quota: QuotaState | null | undefined, lang: string | null | undefined = kasaLang()):
  { costText: string | null; rowCount: number } | null {
  const rows = (quota?.local_usage ?? []).filter((r): r is LocalUsage => r.window === "5h");
  if (rows.length === 0) return null;
  if (rows.some((r) => r.cost_usd == null)) return { costText: null, rowCount: rows.length };
  const total = rows.reduce((sum, r) => sum + (r.cost_usd ?? 0), 0);
  return { costText: formatKotaUsd(total, kotaDil(lang)), rowCount: rows.length };
}

/** Limit sayfası/ana ekran açıldığında yerel kullanımı bir kez tazeler; hata sessizce yutulur (eski daemon uyumu). */
export function useYerelKullanim(etkin = true): void {
  useEffect(() => {
    if (!etkin) return;
    let cancelled = false;
    client.request("quota.local", { refresh: true })
      .then((res) => { if (!cancelled) useStore.getState().applyQuotaLocal(res); })
      .catch(() => undefined);
    return () => { cancelled = true; };
  }, [etkin]);
}
