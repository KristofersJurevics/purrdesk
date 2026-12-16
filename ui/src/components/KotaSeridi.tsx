// 0.5.0 Fırsat #4: birleşik kota + maliyet şeridi bileşeni. Aynı türetim LimitPage, LimitPill ve BudgetStrip'te kullanılır.
import { formatKotaTokens, kotaCopy, kotaDil } from "../metin/kota";
import { buildKotaSeridi } from "../lib/kotaSeridi";
import { useStore } from "../lib/store";
import { useNow } from "../lib/useNow";

export function KotaSeridi({ lang: langProp, bosGoster = false }: { lang?: string | null; bosGoster?: boolean }) {
  const accounts = useStore((s) => s.accounts);
  const selected = useStore((s) => s.selectedAccounts);
  const limit = useStore((s) => s.limit);
  const quota = useStore((s) => s.quota);
  const now = useNow();
  const lang = kotaDil(langProp);
  const copy = kotaCopy(lang);
  const model = buildKotaSeridi({ accounts, selected, limit, quota, now, lang });
  if (!model.hasAny) {
    if (!bosGoster) return null;
    return (
      <div className="kota-serit kota-serit-bos" data-testid="kota-seridi" data-empty="true" role="status">
        <span className="meta faint">{copy.yerelBos}. {model.note ?? copy.kaynakYok}</span>
      </div>
    );
  }
  return (
    <div className="kota-serit-wrap">
      <div className="kota-serit" data-testid="kota-seridi" role="list" aria-label={copy.seritAria}>
        {model.rows.map((r) => (
          <div key={r.id} role="listitem" className="kota-serit-satir" data-testid={`kota-satir-${r.id}`}
            data-provider={r.provider} data-kaynak={r.kaynakAnahtar} data-kesinlik={r.certainty ?? "none"}
            data-tur={r.tur}>
            <span className="kota-serit-ust">
              <span className="kota-serit-provider">{r.label}</span>
              {r.pencere && <span className="meta faint">{r.pencere}</span>}
            </span>
            <span className="kota-serit-deger">
              {r.pct != null
                ? <b className="mono" title={r.tur === "kullanim" ? copy.tokenPayi : undefined}>{r.pctText}</b>
                : <b className="quota-unknown">{r.pctText}</b>}
              {r.certainty && (
                <span className="quota-cert" data-certainty={copy.kesinlik[r.certainty]}
                  title={`${copy.kaynak}: ${r.kaynak}`}>
                  {copy.kesinlik[r.certainty]}
                </span>
              )}
              {r.tur === "kullanim" && r.costText != null && (
                <span className="kota-serit-maliyet" title={copy.maliyet}>
                  · {r.costText}
                  <span className="quota-cert" data-certainty={copy.kesinlik[r.costCertainty ?? "estimated"]}>
                    {copy.kesinlik[r.costCertainty ?? "estimated"]}
                  </span>
                </span>
              )}
              {r.tur === "kullanim" && r.costText == null && (
                <span className="quota-unknown kota-serit-maliyet"> · {copy.maliyetBilinmiyor}</span>
              )}
            </span>
            <span className="meta faint kota-serit-kaynak">{copy.kaynak}: {r.kaynak}</span>
            {r.tur === "kullanim" && (
              <span className="meta faint kota-serit-token" title={copy.tokenEtiket}>
                {formatKotaTokens(r.tokensIn ?? 0, lang)} / {formatKotaTokens(r.tokensOut ?? 0, lang)}
              </span>
            )}
          </div>
        ))}
      </div>
      {model.note && <span className="meta faint kota-serit-not" data-testid="kota-yerel-not">{copy.yerelNot}: {model.note}</span>}
    </div>
  );
}
