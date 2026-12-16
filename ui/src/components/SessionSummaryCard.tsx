// 0.6.0 #13: "Oturum Özeti / Devir Kartı" — oturum detayında ve geçmiş kartında ortak görünüm.
// "Devir Kopyala" Markdown'ı panoya yazar; "Özeti Yenile" session.summarize çağırıp özeti tazeler.
import { useState } from "react";
import { client } from "../app/connection";
import { copyText } from "../lib/buildInfo";
import { oneLine, summaryMarkdown } from "../lib/ozet";
import type { SessionSummary } from "../lib/protocol.gen";
import { type GecmisLang, gecmisCopy } from "../metin/gecmis";

function SummaryList({ title, items, minus }: { title: string; items: string[]; minus: boolean }) {
  const clean = items.map(oneLine).filter(Boolean);
  return (
    <div className="hist-summary-block">
      <span className="meta faint hist-summary-label">{title}</span>
      {clean.length === 0
        ? <span className="meta faint">—</span>
        : (
          <ul className={`hist-summary-list${minus ? " mono" : ""}`}>
            {clean.map((x, i) => <li key={`${i}-${x}`}>{x}</li>)}
          </ul>
        )}
    </div>
  );
}

export function SessionSummaryCard({ sid, summary, onChanged, compact = false, lang }: {
  sid: string;
  summary?: SessionSummary | null;
  onChanged?: (next: SessionSummary) => void;
  compact?: boolean;
  lang?: GecmisLang;
}) {
  const copy = gecmisCopy(lang);
  // "Özeti Yenile" sonucu yerel olarak öne alınır; prop güncellenince yeniden effect'siz akar.
  const [refreshed, setRefreshed] = useState<SessionSummary | null>(null);
  const current = refreshed ?? summary ?? null;
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");

  const refresh = async () => {
    setBusy(true);
    setError("");
    try {
      const res = await client.request("session.summarize", { id: sid });
      const next = res && res.summary;
      if (!next) throw new Error(copy.ozetHata);
      setRefreshed(next);
      onChanged?.(next);
    } catch (e) {
      setError((e as Error).message || copy.ozetHata);
    } finally {
      setBusy(false);
    }
  };

  const copyHandoff = async () => {
    if (!current) return;
    const ok = await copyText(summaryMarkdown(current, lang));
    setCopied(ok);
  };

  return (
    <section className={`hist-summary${compact ? " hist-summary-compact" : ""}`} aria-label={copy.ozetBaslik}>
      <div className="row hist-summary-head">
        <h3 className="section-label">{copy.ozetBaslik}</h3>
        <div className="row hist-summary-actions">
          <button type="button" className="btn" data-variant="ghost" disabled={!current || busy}
            onClick={() => void copyHandoff()}>
            {copied ? copy.kopyalandi : copy.devirKopyala}
          </button>
          <button type="button" className="btn" data-variant="ghost" disabled={busy} aria-busy={busy}
            onClick={() => void refresh()}>
            {copy.ozetYenile}
          </button>
        </div>
      </div>
      {error && <p className="meta error-text" role="alert">{error}</p>}
      {!current
        ? <p className="meta faint">{copy.ozetHazirlaniyor}</p>
        : (
          <div className="hist-summary-body">
            <p className="hist-summary-goal">
              <span className="meta faint">{copy.hedef}: </span>{oneLine(current.goal) || "—"}
            </p>
            <SummaryList title={copy.yapilanlar} items={current.done} minus={false} />
            <SummaryList title={copy.dokunulanDosyalar} items={current.files} minus />
            <p className="hist-summary-meta">
              <span className="meta faint">{copy.acikKarar}: </span>{oneLine(current.open_decision) || "—"}
            </p>
            <p className="hist-summary-meta">
              <span className="meta faint">{copy.sonrakiAdim}: </span>{oneLine(current.next_step) || "—"}
            </p>
          </div>
        )}
    </section>
  );
}
