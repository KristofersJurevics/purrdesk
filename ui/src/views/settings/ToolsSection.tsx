// Ayarlar > Araçlar: fastsh, Obscura, pmd algısı; fastsh MCP bağla/ayır (önce kuru çalıştırma özeti + onay);
// Masa MCP köprüsü (ajan başına bağla/plan+onay/ayır); başsız sayfa okuma izni (varsayılan kapalı).
// Arayüz süreç başlatmaz: her iş daemon komutudur.
import { useCallback, useEffect, useState } from "react";
import { setSetting } from "../../app/actions";
import { Button } from "../../components/ui";
import {
  applyFastsh, applyMcp, HEADLESS_READ_KEY, listTools, mcpAyrilabilir, mcpBaglanabilir, mcpDurum, planExpired,
  planFastsh, planMcp,
} from "../../lib/araclar";
import { openExternalUrl } from "../../lib/daemon";
import type {
  ExternalToolList, FastshLink, FastshPlan, McpDurum, McpHedef, McpPlan,
} from "../../lib/protocol.gen";
import { useNow } from "../../lib/useNow";
import { araclarCopy } from "../../metin/araclar";
import { ExternalMcpSection } from "./ExternalMcpSection";

export function ToolsSection() {
  const t = araclarCopy();
  const now = useNow();
  const [list, setList] = useState<ExternalToolList | null>(null);
  const [mcp, setMcp] = useState<McpDurum | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [plan, setPlan] = useState<FastshPlan | null>(null);
  const [mcpPlan, setMcpPlan] = useState<McpPlan | null>(null);
  const [output, setOutput] = useState("");
  const [mcpOutput, setMcpOutput] = useState("");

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

  // listTools ve mcpDurum birbirinden bağımsız yüklenir: biri hata verse de diğer bölüm çalışır.
  const refresh = useCallback(() => run(async () => {
    const [toolRes, mcpRes] = await Promise.allSettled([listTools(), mcpDurum()]);
    if (toolRes.status === "fulfilled") setList(toolRes.value);
    if (mcpRes.status === "fulfilled") setMcp(mcpRes.value);
    setMcpPlan(null); // eski önizleme yenilemeden sonra geçersiz olabilir
    const hata = [toolRes, mcpRes].find((r) => r.status === "rejected") as PromiseRejectedResult | undefined;
    if (hata) throw hata.reason instanceof Error ? hata.reason : new Error(t.basarisiz);
  }), [run, t.basarisiz]);
  useEffect(() => {
    let live = true;
    Promise.allSettled([listTools(), mcpDurum()]).then(([toolRes, mcpRes]) => {
      if (!live) return;
      if (toolRes.status === "fulfilled") setList(toolRes.value);
      if (mcpRes.status === "fulfilled") setMcp(mcpRes.value);
      const hata = [toolRes, mcpRes].find((r) => r.status === "rejected") as PromiseRejectedResult | undefined;
      if (hata) setError((hata.reason as Error)?.message || t.basarisiz);
    });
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

  const previewMcp = (hedef: McpHedef, action: McpPlan["action"]) => void run(async () => {
    setNote("");
    setMcpOutput("");
    setMcpPlan(await planMcp(hedef.id, action));
  });

  const confirmMcp = () => {
    if (!mcpPlan) return;
    const id = mcpPlan.plan_id;
    setMcpPlan(null);
    void run(async () => {
      const res = await applyMcp(id);
      setMcp(res.durum);
      setMcpOutput(res.summary);
      setNote(res.ok ? t.mcpUygulandi : "");
      if (!res.ok) setError(t.mcpBasarisiz);
    });
  };

  // Ayır da aynı plan + onay akışından geçer (previewMcp hedef, "ayir"); confirmMcp plan kimliğini uygular.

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

      <section className="box" aria-label={t.mcpBaslik} data-testid="mcp-bolumu">
        <div className="group-head">
          <h2 className="section-label">{t.mcpBaslik}</h2>
        </div>
        <p className="meta">{t.mcpAciklama}</p>
        {(mcp?.hedefler ?? []).map((hedef) => (
          <div key={hedef.id} className="setting-row" data-testid={`mcp-${hedef.id}`}>
            <div className="setting-copy">
              <span className="launch-name">
                {hedef.etiket}
                {hedef.deneysel && <span className="meta faint"> · {t.mcpDeneysel}</span>}
              </span>
              <span className="meta">
                {t.mcpDurum[hedef.durum]}
                {hedef.neden && ` · ${hedef.neden}`}
              </span>
              <span className="meta faint mono">{hedef.yol}</span>
            </div>
            <div className="row">
              {mcpBaglanabilir(hedef) && (
                <Button disabled={busy} onClick={() => previewMcp(hedef, "bagla")}>
                  {hedef.durum === "bayat" ? t.mcpGuncelle : t.bagla}
                </Button>
              )}
              {mcpAyrilabilir(hedef) && (
                <Button variant="ghost" disabled={busy} onClick={() => previewMcp(hedef, "ayir")}>{t.ayir}</Button>
              )}
            </div>
          </div>
        ))}
        {mcp && mcp.hedefler.length === 0 && <p className="meta faint">{t.mcpBos}</p>}
        {mcpPlan && (
          <div className="box" role="region" aria-label={t.mcpOzetBaslik(mcpPlan.etiket, mcpPlan.action === "bagla")}>
            <strong>{t.mcpOzetBaslik(mcpPlan.etiket, mcpPlan.action === "bagla")}</strong>
            {mcpPlan.deneysel && <p className="meta faint">{t.mcpDeneyselNot}</p>}
            <pre className="mono meta">{mcpPlan.summary}</pre>
            <div className="row">
              <Button variant="primary" disabled={busy || planExpired(mcpPlan, now)} onClick={confirmMcp}>{t.onayla}</Button>
              <Button variant="ghost" onClick={() => setMcpPlan(null)}>{t.vazgec}</Button>
            </div>
          </div>
        )}
        {mcpOutput && <pre className="mono meta">{mcpOutput}</pre>}
        <p className="meta faint">{t.mcpNot}</p>
      </section>

      <ExternalMcpSection />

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
