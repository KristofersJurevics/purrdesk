// 0.6.0 #11: Ayarlar > Araçlar > Dış MCP sunucuları (kayıt defteri yönetimi).
// Arayüz süreç başlatmaz/dosya okumaz: ekle/sil/test/keşfet ve allowlist güncellemesi daemon komutlarıdır.
import { useCallback, useEffect, useState } from "react";
import { Button, Input } from "../../components/ui";
import {
  addExternalMcp, listExternalMcp, parseArgsText, parseListText, removeExternalMcp, testExternalMcp,
  toolsExternalMcp,
} from "../../lib/araclar";
import type {
  McpExternalAddParams, McpExternalServer, McpExternalTestResult, McpExternalToolsResult,
} from "../../lib/protocol.gen";
import { araclarCopy } from "../../metin/araclar";
import { daemonText } from "../../metin/daemon";

function serverParams(s: McpExternalServer, allowed: string[] = s.allowed_tools ?? []): McpExternalAddParams {
  return {
    name: s.name, transport: s.transport, command: s.command ?? "", args: s.args ?? [], url: s.url ?? "",
    enabled: s.enabled ?? true, allowed_tools: allowed, env_keys: s.env_keys ?? [],
  };
}

export function ExternalMcpSection() {
  const t = araclarCopy();
  const [servers, setServers] = useState<McpExternalServer[]>([]);
  const [tools, setTools] = useState<Record<string, McpExternalToolsResult>>({});
  const [tests, setTests] = useState<Record<string, McpExternalTestResult>>({});
  const [name, setName] = useState("");
  const [transport, setTransport] = useState<"stdio" | "sse">("stdio");
  const [command, setCommand] = useState("");
  const [argsText, setArgsText] = useState("");
  const [url, setUrl] = useState("");
  const [enabled, setEnabled] = useState(true);
  const [envText, setEnvText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [confirmId, setConfirmId] = useState<string | null>(null);

  const run = useCallback(async (fn: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message || t.disMcpHata);
    } finally {
      setBusy(false);
    }
  }, [t.disMcpHata]);

  const refresh = useCallback(() => run(async () => {
    const res = await listExternalMcp();
    setServers(res.servers);
  }), [run]);

  useEffect(() => {
    let live = true;
    listExternalMcp().then(
      (res) => { if (live) setServers(res.servers); },
      () => { /* ilk yüklemede bağlantı yoksa sessiz kal; kullanıcı yenileyebilir */ },
    );
    return () => { live = false; };
  }, []);

  const submit = () => void run(async () => {
    setNote("");
    const mevcut = servers.find((s) => s.name.toLocaleLowerCase() === name.trim().toLocaleLowerCase());
    const params: McpExternalAddParams = {
      name: name.trim(), transport, command: transport === "stdio" ? command.trim() : "",
      args: transport === "stdio" ? parseArgsText(argsText) : [], url: transport === "sse" ? url.trim() : "",
      enabled, allowed_tools: mevcut?.allowed_tools ?? [], env_keys: parseListText(envText),
    };
    const res = await addExternalMcp(params);
    setServers(res.servers);
    setName(""); setCommand(""); setArgsText(""); setUrl(""); setEnvText(""); setEnabled(true);
    setNote(t.disMcpKaydedildi);
  });

  const discover = (s: McpExternalServer) => void run(async () => {
    const res = await toolsExternalMcp(s.id);
    setTools((m) => ({ ...m, [s.id]: res }));
  });

  const test = (s: McpExternalServer) => void run(async () => {
    const res = await testExternalMcp(s.id);
    setTests((m) => ({ ...m, [s.id]: res }));
  });

  const toggleTool = (s: McpExternalServer, toolName: string, checked: boolean) => void run(async () => {
    const cur = new Set(s.allowed_tools ?? []);
    if (checked) cur.add(toolName); else cur.delete(toolName);
    const allowed = Array.from(cur);
    const res = await addExternalMcp(serverParams(s, allowed));
    setServers(res.servers);
    setTools((m) => {
      const tr = m[s.id];
      if (!tr) return m;
      return { ...m, [s.id]: { ...tr, tools: tr.tools.map((x) => ({ ...x, allowed: allowed.includes(x.name) })) } };
    });
    setNote(t.disMcpKaydedildi);
  });

  const remove = (s: McpExternalServer) => void run(async () => {
    const res = await removeExternalMcp(s.id);
    setServers(res.servers);
    setConfirmId(null);
    setTools((m) => { const n = { ...m }; delete n[s.id]; return n; });
    setTests((m) => { const n = { ...m }; delete n[s.id]; return n; });
    setNote(t.disMcpSilindi);
  });

  return (
    <section className="box" aria-label={t.disMcpBaslik} data-testid="dis-mcp-bolumu">
      <div className="group-head">
        <h2 className="section-label">{t.disMcpBaslik}</h2>
        <span className="note-spacer" />
        <Button variant="ghost" disabled={busy} onClick={() => void refresh()}>{t.disMcpYenile}</Button>
      </div>
      <p className="meta">{t.disMcpAciklama}</p>
      <p className="meta faint">{t.disMcpNot}</p>

      {(servers ?? []).map((s) => {
        const arac = tools[s.id];
        const testRes = tests[s.id];
        return (
          <div key={s.id} className="setting-row" data-testid={`dis-mcp-${s.id}`}>
            <div className="setting-copy">
              <span className="launch-name">
                {s.name}
                {!(s.enabled ?? true) && <span className="meta faint"> · {t.disMcpPasif}</span>}
              </span>
              <span className="meta mono">{s.transport === "sse" ? s.url : [s.command, ...(s.args ?? [])].join(" ")}</span>
              <span className="meta faint">{(s.allowed_tools ?? []).join(", ") || "—"}</span>
              {testRes && (
                <span className="meta" data-testid={`dis-mcp-test-${s.id}`}>
                  {t.disMcpTestSonuc(t.disMcpTestDurum[testRes.status], testRes.duration_ms ?? 0)}
                  {testRes.message && ` · ${daemonText(testRes.message)}`}
                </span>
              )}
            </div>
            <div className="row">
              <Button disabled={busy} onClick={() => test(s)}>{t.disMcpTest}</Button>
              <Button variant="ghost" disabled={busy} onClick={() => discover(s)}>{t.disMcpAracKes}</Button>
              {confirmId !== s.id && (
                <Button variant="ghost" disabled={busy} onClick={() => setConfirmId(s.id)}>{t.disMcpSil}</Button>
              )}
            </div>
            {confirmId === s.id && (
              <div className="row" role="group" aria-label={`${s.name} ${t.disMcpSilOnay}`}>
                <span className="meta">{t.disMcpSilOnay}</span>
                <Button variant="ghost" disabled={busy} onClick={() => setConfirmId(null)}>{t.disMcpVazgec}</Button>
                <Button disabled={busy} onClick={() => remove(s)}>{t.disMcpEvetSil}</Button>
              </div>
            )}
            {arac && (
              <div className="box" aria-label={t.disMcpAraclarBaslik(s.name)} data-testid={`dis-mcp-tools-${s.id}`}>
                <strong>{t.disMcpAraclarBaslik(s.name)}</strong>
                {arac.truncated && <p className="meta faint">{t.disMcpKesildi}</p>}
                {arac.tools.length === 0 && <p className="meta faint">{t.disMcpAracYok}</p>}
                {arac.tools.map((tool) => (
                  <label key={tool.name} className="row meta">
                    <input
                      type="checkbox"
                      aria-label={tool.name}
                      checked={!!tool.allowed}
                      disabled={busy || !(s.enabled ?? true)}
                      onChange={(e) => toggleTool(s, tool.name, e.target.checked)}
                    />
                    <span className="launch-name">{tool.name}</span>
                    {tool.description && <span className="faint">{tool.description}</span>}
                  </label>
                ))}
              </div>
            )}
          </div>
        );
      })}
      {servers.length === 0 && <p className="meta faint" data-testid="dis-mcp-bos">{t.disMcpBos}</p>}

      <form
        className="box"
        aria-label={t.disMcpFormBaslik}
        onSubmit={(e) => { e.preventDefault(); if (name.trim()) submit(); }}
      >
        <strong>{t.disMcpFormBaslik}</strong>
        <div className="row">
          <Input aria-label={t.disMcpAd} placeholder={t.disMcpAd} value={name} maxLength={64}
            disabled={busy} onChange={(e) => setName(e.target.value)} />
          <select className="select" aria-label={t.disMcpTasima} value={transport} disabled={busy}
            onChange={(e) => setTransport(e.target.value === "sse" ? "sse" : "stdio")}>
            <option value="stdio">stdio</option>
            <option value="sse">sse</option>
          </select>
          {transport === "stdio" ? (
            <Input aria-label={t.disMcpKomut} placeholder={t.disMcpKomut} value={command} maxLength={260}
              disabled={busy} onChange={(e) => setCommand(e.target.value)} />
          ) : (
            <Input aria-label={t.disMcpUrl} placeholder={t.disMcpUrl} value={url} maxLength={1024}
              disabled={busy} onChange={(e) => setUrl(e.target.value)} />
          )}
        </div>
        {transport === "stdio" && (
          <textarea
            className="input mono"
            aria-label={t.disMcpArgumanlar}
            placeholder={t.disMcpArgumanIpucu}
            value={argsText}
            disabled={busy}
            rows={2}
            onChange={(e) => setArgsText(e.target.value)}
          />
        )}
        <div className="row">
          <Input aria-label={t.disMcpEnv} placeholder={t.disMcpEnvIpucu} value={envText} maxLength={512}
            disabled={busy} onChange={(e) => setEnvText(e.target.value)} />
          <label className="row meta">
            <input type="checkbox" aria-label={t.disMcpEtkin} checked={enabled} disabled={busy}
              onChange={(e) => setEnabled(e.target.checked)} />
            <span>{t.disMcpEtkin}</span>
          </label>
          <Button variant="default" type="submit" disabled={busy || !name.trim()}>{t.disMcpEkle}</Button>
        </div>
      </form>

      {note && <span className="meta" data-testid="dis-mcp-not">{note}</span>}
      {error && <span className="meta error-text" data-testid="dis-mcp-hata">{error}</span>}
    </section>
  );
}
