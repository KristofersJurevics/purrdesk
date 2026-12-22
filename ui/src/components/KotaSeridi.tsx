// 0.5.0 Fırsat #4: birleşik kota + maliyet şeridi. Aynı türetim LimitPage, LimitPill ve BudgetStrip'te kullanılır.
// v5: sağlayıcı başına tek blok; kutu içinde kutu ve hap yok, kesinlik sessiz metin, kaynak blok sonunda bir kez.
import type { ReactNode } from "react";
import { formatKotaTokens, kotaCopy, kotaDil, type KotaCopy, type KotaLang } from "../metin/kota";
import { buildKotaSeridi, type KotaSatiri } from "../lib/kotaSeridi";
import { uiLang } from "../lib/dil";
import { useStore } from "../lib/store";
import { useNow } from "../lib/useNow";

type Saglayici = KotaSatiri["provider"];
/** Sayfanın bir sağlayıcı bloğuna eklediği ayrıntı. `satirsiz`: şerit satırları yerine yalnız bu içerik. */
export interface KotaEk { baslik?: string; not?: string; icerik: ReactNode; satirsiz?: boolean }
interface Grup { id: string; provider: Saglayici; baslik: string; satirlar: KotaSatiri[]; ek?: KotaEk }

const SIRA: readonly Saglayici[] = ["claude", "codex", "opencode", "antigravity", "havuz", "api"];

function grupla(rows: readonly KotaSatiri[], ek: Partial<Record<Saglayici, KotaEk>>, copy: KotaCopy): Grup[] {
  const out: Grup[] = [];
  for (const p of SIRA) {
    const e = ek[p];
    const own = e?.satirsiz ? [] : rows.filter((r) => r.provider === p);
    if (p === "api" && !e) { // her anahtar ayrı hesap: kendi satırında kalır
      for (const r of own) out.push({ id: r.id, provider: p, baslik: r.label, satirlar: [r] });
    } else if (own.length > 0 || e) {
      out.push({ id: p, provider: p, baslik: e?.baslik ?? own[0]?.label ?? copy.saglayici[p], satirlar: own, ek: e });
    }
  }
  return out;
}

/** Bloğun kaynakları, yinelenmeden. Sayfa kendi kaynak açıklamasını eklediyse kota satırlarınınki tekrar yazılmaz. */
const kaynaklar = (g: Grup): string[] => [...new Set(g.satirlar.filter((r) => !g.ek || r.tur === "kullanim").map((r) => r.kaynak))];

function Cubuk({ pct }: { pct: number }) {
  const v = Math.max(0, Math.min(100, pct));
  return (
    <span className="kota-cubuk" data-level={v >= 90 ? "high" : v >= 70 ? "mid" : "low"} aria-hidden="true">
      <i style={{ transform: `scaleX(${v / 100})` }} />
    </span>
  );
}

function Kesinlik({ ad, title }: { ad: string; title?: string }) {
  return <span className="quota-cert" data-certainty={ad} title={title}>{ad}</span>;
}

function Satir({ r, copy, lang, son }: { r: KotaSatiri; copy: KotaCopy; lang: KotaLang; son?: string }) {
  const kullanim = r.tur === "kullanim";
  return (
    <div className="kota-serit-satir" data-testid={`kota-satir-${r.id}`} data-provider={r.provider}
      data-kaynak={r.kaynakAnahtar} data-kesinlik={r.certainty ?? "none"} data-tur={r.tur}>
      <span className="meta kota-pencere">{r.pencere}</span>
      <span className="kota-deger">
        {r.pct != null
          ? <b className="mono">{r.pctText}</b>
          : <b className="quota-unknown">{r.pctText}</b>}
      </span>
      {!kullanim && r.pct != null ? <Cubuk pct={r.pct} /> : null}
      <span className="meta faint kota-ayrinti">
        {kullanim && r.pct != null && <span>{copy.tokenPayi}</span>}
        {kullanim && (
          <span className="mono" title={copy.tokenEtiket}>
            {formatKotaTokens(r.tokensIn ?? 0, lang)} / {formatKotaTokens(r.tokensOut ?? 0, lang)}
          </span>
        )}
        {r.certainty && <Kesinlik ad={copy.kesinlik[r.certainty]} title={`${copy.kaynak}: ${r.kaynak}`} />}
        {kullanim && (r.costText != null
          ? <span title={copy.maliyet}><span className="kota-maliyet">{r.costText}</span> <Kesinlik ad={copy.kesinlik[r.costCertainty ?? "estimated"]} /></span>
          : <span className="quota-unknown">{copy.maliyetBilinmiyor}</span>)}
        {son && <span>{son}</span>}
      </span>
    </div>
  );
}

export function KotaSeridi({ lang: langProp, bosGoster = false, ek = {}, sonlar = {} }: {
  lang?: string | null; bosGoster?: boolean; ek?: Partial<Record<Saglayici, KotaEk>>;
  /** Satır kimliğine göre sona eklenen kısa bilgi (ör. sıfırlanma saati). */
  sonlar?: Record<string, string | undefined>;
}) {
  const accounts = useStore((s) => s.accounts);
  const selected = useStore((s) => s.selectedAccounts);
  const limit = useStore((s) => s.limit);
  const quota = useStore((s) => s.quota);
  const now = useNow();
  const lang = kotaDil(langProp ?? uiLang());
  const copy = kotaCopy(lang);
  const model = buildKotaSeridi({ accounts, selected, limit, quota, now, lang });
  const gruplar = grupla(model.rows, ek, copy);
  if (!model.hasAny && !bosGoster) return null;
  return (
    <div className="kota-serit-wrap" data-sayfa={bosGoster || undefined}>
      {!model.hasAny && <span className="meta faint" role="status">{copy.yerelBos}. {model.note ?? copy.kaynakYok}</span>}
      <div className="kota-serit" data-testid="kota-seridi" data-empty={!model.hasAny || undefined} role="list" aria-label={copy.seritAria}>
        {gruplar.map((g) => (
          <div key={g.id} role="listitem" className="kota-grup" data-provider={g.provider}>
            <div className="kota-grup-bas">
              {bosGoster ? <h2 className="kota-serit-provider">{g.baslik}</h2> : <span className="kota-serit-provider">{g.baslik}</span>}
              {g.ek?.not && <span className="meta faint">{g.ek.not}</span>}
            </div>
            <div className="kota-grup-govde">
              {g.satirlar.map((r) => <Satir key={r.id} r={r} copy={copy} lang={lang} son={sonlar[r.id]} />)}
              {kaynaklar(g).length > 0 && (
                <span className="meta faint kota-serit-kaynak">{copy.kaynak}: {kaynaklar(g).join(" · ")}</span>
              )}
              {g.ek?.icerik}
            </div>
          </div>
        ))}
      </div>
      {model.hasAny && model.note && <span className="meta faint kota-serit-not" data-testid="kota-yerel-not">{copy.yerelNot}: {model.note}</span>}
    </div>
  );
}
