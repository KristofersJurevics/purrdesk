// 0.5.0 Ayarlar > Tanılama: özet kartları, olay listesi (süzgeç/arama/sayfalama/detay), yavaş işlemler tablosu,
// sırları ayıklanmış tanılama paketi dışa aktarma ve onaylı temizleme.
import { useCallback, useEffect, useRef, useState } from "react";
import { diagClear, diagExport, diagQuery, diagStats } from "../../app/actions/diagActions";
import { insideTauri, openLogs } from "../../lib/daemon";
import type { DiagEvent, DiagQueryParams, DiagQueryResult, DiagStats } from "../../lib/protocol.gen";
import { TR_TANILAMA, tanilamaCopy } from "../../metin/tanilama";
import type { TanilamaCopy } from "../../metin/tanilama";
import { t as L, uiLocale } from "../../lib/dil";
import { formatPct } from "../../lib/format";

export interface TanilamaFiltresi {
  source: "events" | "shell";
  level: "" | "DEBUG" | "INFO" | "WARNING" | "ERROR";
  category: string;
  query: string;
  errorsOnly: boolean;
  slowOnly: boolean;
}

export const BOS_FILTRE: TanilamaFiltresi = {
  source: "events", level: "", category: "", query: "", errorsOnly: false, slowOnly: false,
};

export const SAYFA_BOYUTU = 50;

/** Form süzgecini protokol `diag.query` parametrelerine çevirir (boş alanlar gönderilmez). */
export function filtreParamlari(f: TanilamaFiltresi, offset = 0, limit = SAYFA_BOYUTU): Partial<DiagQueryParams> {
  const out: Partial<DiagQueryParams> = {
    source: f.source, offset, limit,
    slow_only: f.source === "shell" ? false : f.slowOnly, errors_only: f.errorsOnly,
  };
  if (f.level) out.level = f.level;
  const cat = f.category.trim();
  if (cat) out.category = cat.slice(0, 64);
  const q = f.query.trim();
  if (q) out.query = q.slice(0, 200);
  return out;
}

export function formatBayt(n: number): string {
  const v = Math.max(0, Number.isFinite(n) ? n : 0);
  const loc = uiLocale();
  const num = (x: number, digits: number) => x.toLocaleString(loc, { minimumFractionDigits: digits, maximumFractionDigits: digits });
  if (v < 1024) return `${Math.round(v)} B`;
  if (v < 1024 * 1024) return `${num(v / 1024, 1)} KB`;
  if (v < 1024 * 1024 * 1024) return `${num(v / (1024 * 1024), 1)} MB`;
  return `${num(v / (1024 * 1024 * 1024), 2)} GB`;
}

export function formatSure(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || !Number.isFinite(ms)) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  const s = ms / 1000;
  if (s < 60) return `${s.toLocaleString(uiLocale(), { minimumFractionDigits: 1, maximumFractionDigits: 1 })} ${L("sn", "s")}`;
  const dk = Math.floor(s / 60);
  const kalan = Math.round(s % 60);
  if (dk < 60) return `${dk} ${L("dk", "min")} ${kalan} ${L("sn", "s")}`;
  return `${Math.floor(dk / 60)} ${L("sa", "h")} ${dk % 60} ${L("dk", "min")}`;
}

export function formatZaman(ts: number): string {
  if (!Number.isFinite(ts) || ts <= 0) return "—";
  return new Intl.DateTimeFormat(uiLocale(), {
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
  }).format(new Date(ts));
}

export interface OzetKarti {
  id: string;
  etiket: string;
  deger: string;
}

/** Özet kartları (saf; SSR testinde de kullanılır). */
export function ozetKartlari(st: DiagStats | null, copy: ReturnType<typeof tanilamaCopy>): OzetKarti[] {
  if (!st) return [];
  return [
    { id: "acilis", etiket: copy.acilis, deger: formatSure(st.startup_ms ?? 0) },
    { id: "bellek", etiket: copy.bellek, deger: `${(st.memory_mb ?? 0).toLocaleString(uiLocale(), { minimumFractionDigits: 1, maximumFractionDigits: 1 })} MB` },
    { id: "cpu", etiket: copy.cpu, deger: formatPct(Number((st.cpu_pct ?? 0).toFixed(1))) },
    { id: "db", etiket: copy.dbBoyutu, deger: formatBayt(st.db_bytes ?? 0) },
    { id: "log", etiket: copy.gunlukBoyutu, deger: formatBayt(st.logs_bytes ?? 0) },
    { id: "toplam", etiket: copy.toplamOlay, deger: String(st.total ?? 0) },
    { id: "hata", etiket: copy.hata, deger: String(st.errors ?? 0) },
    { id: "uyari", etiket: copy.uyari, deger: String(st.warnings ?? 0) },
    { id: "istemci", etiket: copy.bagliIstek, deger: String(st.ws_clients ?? 0) },
    { id: "sure", etiket: copy.calismaSuresi, deger: formatSure(st.uptime_ms ?? 0) },
  ];
}

export function duzeyEtiketi(level: string, copy: TanilamaCopy = TR_TANILAMA): string {
  if (level === "ERROR") return copy.seviyeEtiketleri.ERROR;
  if (level === "WARNING") return copy.seviyeEtiketleri.WARNING;
  if (level === "DEBUG") return copy.seviyeEtiketleri.DEBUG;
  return copy.seviyeEtiketleri.INFO;
}

export function detayMetni(ev: DiagEvent): string {
  try {
    return JSON.stringify({ ...ev.detail, error_class: ev.error_class ?? undefined }, null, 2);
  } catch {
    return String(ev.detail);
  }
}

export function DiagnosticsSection({ lang }: { lang?: "tr" | "en" }) {
  const copy = tanilamaCopy(lang);
  const [stats, setStats] = useState<DiagStats | null>(null);
  const [filtre, setFiltre] = useState<TanilamaFiltresi>(BOS_FILTRE);
  const [sonFiltre, setSonFiltre] = useState<TanilamaFiltresi>(BOS_FILTRE);
  const [offset, setOffset] = useState(0);
  const [sonuc, setSonuc] = useState<DiagQueryResult | null>(null);
  const [acik, setAcik] = useState<number | null>(null);
  const [yukleniyor, setYukleniyor] = useState(false);
  const [hata, setHata] = useState("");
  const [mesaj, setMesaj] = useState("");
  const [canli, setCanli] = useState(false);
  const [disaAktariliyor, setDisaAktariliyor] = useState(false);
  const [temizleOnay, setTemizleOnay] = useState(false);
  const [temizleniyor, setTemizleniyor] = useState(false);
  const [logHata, setLogHata] = useState("");
  const istekNo = useRef(0);
  const tauri = insideTauri();

  const yukle = useCallback(async (f: TanilamaFiltresi, off: number, sessiz = false) => {
    const no = ++istekNo.current;
    if (!sessiz) setYukleniyor(true);
    try {
      const [st, q] = await Promise.all([
        diagStats(),
        diagQuery(filtreParamlari(f, off)),
      ]);
      if (no !== istekNo.current) return;
      setStats(st);
      setSonuc(q);
      setHata("");
    } catch {
      if (no === istekNo.current) setHata(copy.hataYukleme);
    } finally {
      if (no === istekNo.current) setYukleniyor(false);
    }
  }, [copy]);

  useEffect(() => {
    // İlk yükleme efekt gövdesinde eşzamanlı setState tetiklemesin (zamanlayıcıda başlar).
    const t = setTimeout(() => { void yukle(BOS_FILTRE, 0); }, 0);
    return () => clearTimeout(t);
  }, [yukle]);

  useEffect(() => {
    if (!canli) return;
    const t = setInterval(() => { void yukle(sonFiltre, offset, true); }, 5000);
    return () => clearInterval(t);
  }, [canli, sonFiltre, offset, yukle]);

  const uygula = () => {
    setSonFiltre(filtre);
    setOffset(0);
    setAcik(null);
    setMesaj("");
    void yukle(filtre, 0);
  };

  const sayfaDegistir = (yeni: number) => {
    const hedef = Math.max(0, yeni);
    setOffset(hedef);
    setAcik(null);
    void yukle(sonFiltre, hedef);
  };

  const paketDisaAktar = async () => {
    setDisaAktariliyor(true);
    setMesaj("");
    setHata("");
    try {
      const res = await diagExport();
      setMesaj(copy.disaAktarildi(res.path, formatBayt(res.bytes)));
    } catch {
      setHata(copy.hataIslem);
    } finally {
      setDisaAktariliyor(false);
    }
  };

  const temizle = async () => {
    setTemizleniyor(true);
    setMesaj("");
    setHata("");
    try {
      const res = await diagClear();
      setMesaj(copy.temizlendi(res.deleted));
      setTemizleOnay(false);
      setAcik(null);
      setOffset(0);
      await yukle(sonFiltre, 0);
    } catch {
      setHata(copy.hataIslem);
    } finally {
      setTemizleniyor(false);
    }
  };

  const gunlukKlasoru = async () => {
    setLogHata("");
    try {
      const ok = await openLogs();
      if (!ok) setLogHata(copy.hataIslem);
    } catch {
      setLogHata(copy.hataIslem);
    }
  };

  const kartlar = ozetKartlari(stats, copy);
  const toplam = sonuc?.total ?? 0;
  const gosterilenBas = toplam === 0 ? 0 : offset + 1;
  const yavasOlaylar = stats?.slow ?? [];
  const komutlar = stats?.commands ?? [];
  const dosyalar = stats?.files ?? [];

  return (
    <section className="box diag-box" aria-label={copy.baslik}>
      <div className="diag-head">
        <div>
          <h2 className="section-label">{copy.baslik}</h2>
          <p className="meta">{copy.aciklama}</p>
        </div>
        <div className="row diag-actions">
          <button type="button" className="btn" onClick={() => { setSonFiltre(filtre); setOffset(0); void yukle(filtre, 0); }}>
            {copy.yenile}
          </button>
          <button type="button" className="btn" disabled={!tauri} onClick={() => void gunlukKlasoru()} title={copy.gunlukKlasoruAciklamasi}>
            {copy.gunlukKlasoruAc}
          </button>
        </div>
      </div>
      {logHata && <span className="meta error-text" role="alert">{logHata}</span>}
      {hata && <span className="meta error-text" role="alert">{hata}</span>}
      {mesaj && <span className="meta diag-ok" role="status" aria-live="polite">{mesaj}</span>}

      <div className="diag-cards" aria-label={copy.ozetBaslik}>
        {kartlar.length === 0 && <span className="meta">{copy.yukleniyor}</span>}
        {kartlar.map((k) => (
          <div key={k.id} className="diag-card" data-card={k.id}>
            <span className="diag-card-label">{k.etiket}</span>
            <span className="diag-card-value mono">{k.deger}</span>
          </div>
        ))}
      </div>

      <div className="diag-paket setting-row">
        <div className="setting-copy">
          <span className="launch-name">{copy.paketBaslik}</span>
          <span className="meta">{copy.paketAciklama}</span>
        </div>
        <div className="row">
          <button type="button" className="btn" data-variant="primary" disabled={disaAktariliyor} onClick={() => void paketDisaAktar()}>
            {disaAktariliyor ? copy.disaAktariliyor : copy.disaAktar}
          </button>
          {!temizleOnay ? (
            <button type="button" className="btn" data-variant="ghost" onClick={() => setTemizleOnay(true)}>
              {copy.temizle}
            </button>
          ) : (
            <span className="row diag-onay" role="group" aria-label={copy.temizleOnay}>
              <span className="meta">{copy.temizleOnay}</span>
              <button type="button" className="btn" data-variant="ghost" disabled={temizleniyor} onClick={() => setTemizleOnay(false)}>
                {copy.temizleVazgec}
              </button>
              <button type="button" className="btn" data-variant="danger" disabled={temizleniyor} onClick={() => void temizle()}>
                {copy.temizleEvet}
              </button>
            </span>
          )}
        </div>
      </div>

      <h3 className="section-label">{copy.olaylarBaslik}</h3>
      <form className="diag-filters" onSubmit={(e) => { e.preventDefault(); uygula(); }} role="search" aria-label={copy.olaylarBaslik}>
        <label className="diag-field">
          <span className="meta">{copy.seviye}</span>
          <select className="select" aria-label={copy.seviye} value={filtre.level}
            onChange={(e) => setFiltre((f) => ({ ...f, level: e.target.value as TanilamaFiltresi["level"] }))}>
            <option value="">{copy.tumSeviyeler}</option>
            <option value="ERROR">ERROR</option>
            <option value="WARNING">WARNING</option>
            <option value="INFO">INFO</option>
            <option value="DEBUG">DEBUG</option>
          </select>
        </label>
        <label className="diag-field">
          <span className="meta">{copy.kategori}</span>
          <input className="input" type="text" maxLength={64} placeholder={copy.kategoriYer} value={filtre.category}
            aria-label={copy.kategori} onChange={(e) => setFiltre((f) => ({ ...f, category: e.target.value }))} />
        </label>
        <label className="diag-field diag-field-wide">
          <span className="meta">{copy.aramaEtiketi}</span>
          <input className="input" type="search" maxLength={200} placeholder={copy.aramaYeri} value={filtre.query}
            aria-label={copy.aramaEtiketi} onChange={(e) => setFiltre((f) => ({ ...f, query: e.target.value }))} />
        </label>
        <label className="diag-check">
          <input type="checkbox" checked={filtre.source === "shell"}
            onChange={(e) => setFiltre((f) => {
              const kaynak = e.target.checked ? "shell" : "events";
              return { ...f, source: kaynak, slowOnly: kaynak === "shell" ? false : f.slowOnly };
            })} />
          <span>{copy.kaynakKabuk}</span>
        </label>
        <label className="diag-check">
          <input type="checkbox" checked={filtre.errorsOnly}
            onChange={(e) => setFiltre((f) => ({ ...f, errorsOnly: e.target.checked }))} />
          <span>{copy.yalnizHatalar}</span>
        </label>
        <label className="diag-check">
          <input type="checkbox" checked={filtre.slowOnly} disabled={filtre.source === "shell"}
            onChange={(e) => setFiltre((f) => ({ ...f, slowOnly: e.target.checked }))} />
          <span>{copy.yalnizYavas}</span>
        </label>
        <label className="diag-check">
          <input type="checkbox" checked={canli} onChange={(e) => setCanli(e.target.checked)} />
          <span>{copy.canli}</span>
        </label>
        <div className="row diag-filter-buttons">
          <button type="submit" className="btn" data-variant="default" disabled={yukleniyor}>{copy.uygula}</button>
        </div>
      </form>

      <div className="diag-pager">
        <button type="button" className="btn" disabled={offset <= 0 || yukleniyor} onClick={() => sayfaDegistir(Math.max(0, offset - SAYFA_BOYUTU))}>
          {copy.onceki}
        </button>
        <span className="meta mono" aria-live="polite">{copy.sayfa(gosterilenBas, toplam)}</span>
        <button type="button" className="btn" disabled={!sonuc?.has_more || yukleniyor} onClick={() => sayfaDegistir(offset + SAYFA_BOYUTU)}>
          {copy.sonraki}
        </button>
      </div>

      {sonuc && sonuc.items.length === 0 && <p className="meta diag-empty">{copy.bos}</p>}
      {sonuc && sonuc.items.length > 0 && (
        <div className="diag-table-wrap">
          <table className="diag-table">
            <caption className="sr-only">{copy.olaylarBaslik}</caption>
            <thead>
              <tr>
                <th scope="col">{copy.sutunZaman}</th>
                <th scope="col">{copy.sutunSeviye}</th>
                <th scope="col">{copy.sutunKaynak}</th>
                <th scope="col">{copy.sutunSure}</th>
                <th scope="col">{copy.sutunMesaj}</th>
              </tr>
            </thead>
            <tbody>
              {sonuc.items.map((ev) => {
                const acikMi = acik === ev.id;
                return (
                  <tr key={`${ev.category}-${ev.name}-${ev.id}-${ev.ts}`} data-level={ev.level} className="diag-row">
                    <td className="mono diag-nowrap">{formatZaman(ev.ts)}</td>
                    <td>
                      <span className="diag-level" data-level={ev.level}>{duzeyEtiketi(ev.level, copy)}</span>
                    </td>
                    <td className="diag-source">
                      <span className="mono">{ev.category}</span>
                      <span> / {ev.name}</span>
                    </td>
                    <td className="mono diag-nowrap">{formatSure(ev.duration_ms)}</td>
                    <td className="diag-msg">
                      <button type="button" className="diag-detail-toggle" aria-expanded={acikMi}
                        onClick={() => setAcik(acikMi ? null : ev.id)}>
                        {acikMi ? copy.detayKapat : copy.detayAc}
                      </button>
                      {!ev.ok && <span className="diag-fail" aria-label={copy.hata}>{ev.error_class || copy.hata}</span>}
                      {ev.ok && ev.error_class && <span className="diag-slow">{ev.error_class}</span>}
                      <span className="diag-msg-text">{ev.message || "—"}</span>
                      {acikMi && (
                        <pre className="diag-detail" aria-label={copy.detayAc}>{`${ev.message}\n${detayMetni(ev)}`}</pre>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <h3 className="section-label">{copy.yavasBaslik}</h3>
      {yavasOlaylar.length > 0 && (
        <ul className="diag-slow-list">
          {yavasOlaylar.slice(0, 5).map((ev) => (
            <li key={`slow-${ev.id}`}>
              <span className="mono">{ev.name}</span>
              <span className="meta">{formatSure(ev.duration_ms)}</span>
            </li>
          ))}
        </ul>
      )}
      {!stats || komutlar.length === 0 ? (
        <p className="meta">{copy.komutYok}</p>
      ) : (
        <div className="diag-table-wrap">
          <table className="diag-table">
            <caption className="sr-only">{copy.yavasBaslik}</caption>
            <thead>
              <tr>
                <th scope="col">{copy.komutAdi}</th>
                <th scope="col">{copy.adet}</th>
                <th scope="col">{copy.hataSayisi}</th>
                <th scope="col">{copy.p95}</th>
                <th scope="col">{copy.maks}</th>
              </tr>
            </thead>
            <tbody>
              {komutlar.slice(0, 20).map((c) => (
                <tr key={c.name}>
                  <td className="mono">{c.name}</td>
                  <td className="mono">{c.count}</td>
                  <td className="mono">{c.errors}</td>
                  <td className="mono">{formatSure(c.p95_ms)}</td>
                  <td className="mono">{formatSure(c.max_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {stats && yavasOlaylar.length === 0 && <p className="meta">{copy.yavasYok}</p>}
      {dosyalar.length > 0 && (
        <div className="diag-files" aria-label={copy.gunlukBoyutu}>
          <span className="meta">{copy.gunlukBoyutu}:</span>
          {dosyalar.slice(0, 12).map((f) => (
            <span key={f.name} className="diag-file meta mono">{f.name} · {formatBayt(f.bytes)}</span>
          ))}
        </div>
      )}
    </section>
  );
}
