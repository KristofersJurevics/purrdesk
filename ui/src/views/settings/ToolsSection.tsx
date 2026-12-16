// Ayarlar > Araçlar: fastsh, Obscura, pmd algısı; fastsh MCP bağla/ayır (önce kuru çalıştırma özeti + onay);
// başsız sayfa okuma izni (varsayılan kapalı). Arayüz süreç başlatmaz: her iş daemon komutudur.
import { useCallback, useEffect, useState } from "react";
import { setSetting } from "../../app/actions";
import { Button } from "../../components/ui";
import { applyFastsh, HEADLESS_READ_KEY, listTools, planExpired, planFastsh } from "../../lib/araclar";
import { openExternalUrl } from "../../lib/daemon";
import type { ExternalToolList, FastshLink, FastshPlan } from "../../lib/protocol.gen";
import { useNow } from "../../lib/useNow";
import { araclarCopy } from "../../metin/araclar";

export function ToolsSection() {
  const t = araclarCopy();
  const now = useNow();
  const [list, setList] = useState<ExternalToolList | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [plan, setPlan] = useState<FastshPlan | null>(null);
  const [output, setOutput] = useState("");

  const run = useCallback(async (fn: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message || t.basarisiz);
    } finally {
      setBusy(false);
    }
  }, [t.basarisiz]);

  const refresh = useCallback(() => run(async () => setList(await listTools())), [run]);
  useEffect(() => {
    let live = true;
    listTools()
      .then((l) => { if (live) setList(l); })
      .catch((e: Error) => { if (live) setError(e.message || t.basarisiz); });
    return () => { live = false; };
  }, [t.basarisiz]);

  const preview = (link: FastshLink, action: FastshPlan["action"]) => void run(async () => {
    setNote("");
    setOutput("");
    setPlan(await planFastsh(link.agent, action));
  });

  const confirm = () => {
    if (!plan) return;
    const id = plan.plan_id;
    setPlan(null);
    void run(async () => {
      const res = await applyFastsh(id);
      setList(res.tools);
      setOutput(res.summary);
      setNote(res.ok ? t.uygulandi : "");
      if (!res.ok) setError(t.basarisiz);
    });
  };

  const toggleRead = (next: boolean) => void run(async () => {
    await setSetting(HEADLESS_READ_KEY, next);
    setList((l) => (l ? { ...l, headless_read_enabled: next } : l));
  });

  const fastsh = list?.tools.find((x) => x.name === "fastsh");
  const fastshReady = fastsh?.state === "kurulu" || fastsh?.state === "eski";

  return (
    <>
      <section className="box" aria-label={t.baslik}>
        <div className="group-head">
          <h2 className="section-label">{t.baslik}</h2>
          <span className="note-spacer" />
          <Button variant="ghost" disabled={busy} onClick={() => void refresh()}>{busy && !list ? t.yukleniyor : t.yenile}</Button>
        </div>
        <p className="meta faint">{t.aciklama}</p>
        {(list?.tools ?? []).map((tool) => (
          <div key={tool.name} className="setting-row" data-testid={`arac-${tool.name}`}>
            <div className="setting-copy">
              <span className="launch-name">{tool.label}</span>
              <span className="meta">
                {t.durum[tool.state]}
                {(tool.state === "kurulu" || tool.state === "eski") && ` · ${t.surum(tool.version ?? null)}`}
                {tool.state === "eski" && tool.min_version && ` · ${t.enAz(tool.min_version)}`}
              </span>
              {tool.path && <span className="meta faint mono">{tool.path}</span>}
            </div>
            {tool.state !== "kurulu" && (
              <Button variant="ghost" onClick={() => void openExternalUrl(tool.url)}>{t.kurulumSayfasi}</Button>
            )}
          </div>
        ))}
        <p className="meta faint">{t.yolAyari}</p>
      </section>

      {fastshReady && (
        <section className="box" aria-label={t.fastshBaslik}>
          <h2 className="section-label">{t.fastshBaslik}</h2>
          <p className="meta">{t.fastshAciklama}</p>
          <p className="meta error-text" role="note">{t.fastshUyari}</p>
          {(list?.fastsh_links ?? []).map((link) => (
            <div key={link.agent} className="setting-row">
              <div className="setting-copy">
                <span className="launch-name">{link.label}</span>
                <span className="meta">{t.bag[link.state]}</span>
              </div>
              <div className="row">
                {link.state !== "bagli" && (
                  <Button disabled={busy || link.state === "ajan_yok"} onClick={() => preview(link, "bagla")}>{t.bagla}</Button>
                )}
                {link.state === "bagli" && (
                  <Button variant="ghost" disabled={busy} onClick={() => preview(link, "ayir")}>{t.ayir}</Button>
                )}
              </div>
            </div>
          ))}
          {plan && (
            <div className="box" role="dialog" aria-label={t.ozetBaslik(plan.agent, plan.action === "bagla")}>
              <strong>{t.ozetBaslik(list?.fastsh_links?.find((l) => l.agent === plan.agent)?.label ?? plan.agent, plan.action === "bagla")}</strong>
              {plan.all_agents && <p className="meta error-text" role="alert">{t.tumAjanlar}</p>}
              <pre className="mono meta">{plan.summary}</pre>
              <div className="row">
                <Button variant="primary" disabled={busy || planExpired(plan, now)} onClick={confirm}>{t.onayla}</Button>
                <Button variant="ghost" onClick={() => setPlan(null)}>{t.vazgec}</Button>
              </div>
            </div>
          )}
          {output && <pre className="mono meta">{output}</pre>}
        </section>
      )}

      <section className="box" aria-label={t.obscuraBaslik}>
        <h2 className="section-label">{t.obscuraBaslik}</h2>
        <div className="setting-row">
          <div className="setting-copy">
            <span className="launch-name">{t.okumaIzni}</span>
            <span className="meta">{t.obscuraAciklama}</span>
          </div>
          <label className="row meta">
            <input
              type="checkbox"
              aria-label={t.okumaIzni}
              checked={!!list?.headless_read_enabled}
              disabled={busy || !list}
              onChange={(e) => toggleRead(e.target.checked)}
            />
            <span>{list?.headless_read_enabled ? t.acik : t.kapali}</span>
          </label>
        </div>
        <p className="meta faint">{t.servisNotu}</p>
      </section>

      <section className="box" aria-label={t.pmdBaslik}>
        <h2 className="section-label">{t.pmdBaslik}</h2>
        <p className="meta">{t.pmdAciklama(!!list?.pmd_style_custom)}</p>
      </section>

      {note && !error && <span className="meta" role="status">{note}</span>}
      {error && <span className="meta error-text" role="alert">{error}</span>}
    </>
  );
}
