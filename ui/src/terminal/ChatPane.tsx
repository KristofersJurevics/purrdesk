// Deneysel sohbet görünümü: terminalin üstüne açılan katman. Terminal (xterm) altta canlı kalır; bu katman yalnız
// ajanın oturum dökümünü baloncuk olarak gösterir ve yazılan istemi terminale gönderir. İzin istekleri terminalde
// yanıtlanır (onay arayüzü TUI'nin kendisinde).
import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowUp, Check, ChevronRight, Copy, SquareTerminal, Wrench } from "lucide-react";
import { client } from "../app/connection";
import { Icon } from "../components/ui";
import { splitCodeBlocks } from "../lib/sohbet";
import { useStore } from "../lib/store";
import { t } from "../lib/dil";
import type { SohbetMessage } from "../lib/protocol.gen";
import { agentForTerminal, archiveIdFor, composerState, mergeByIdx, toChatItems } from "./chatView";
import type { ChatItem } from "./chatView";
import { sendPromptToTerminal } from "./termPool";
import { parseBlocks, parseInline } from "./chatMarkdown";

const PAGE = 200;
const POLL_MS = 3500;
const INGEST_MS = 3000;

function Rich({ text }: { text: string }) {
  return (
    <>
      {parseInline(text).map((p, i) => p.kind === "code"
        ? <code key={i} className="chat-inline-code">{p.value}</code>
        : p.kind === "bold" ? <strong key={i}>{p.value}</strong> : <span key={i}>{p.value}</span>)}
    </>
  );
}

function CodeBlock({ lang, value }: { lang: string; value: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void navigator.clipboard?.writeText(value).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
    }).catch(() => undefined);
  };
  return (
    <div className="chat-code">
      <div className="chat-code-head">
        <span className="mono">{lang || t("kod", "code")}</span>
        <button type="button" className="chat-code-copy" onClick={copy} aria-label={t("Kodu kopyala", "Copy code")}>
          <Icon as={copied ? Check : Copy} size={13} />{copied ? t("Kopyalandı", "Copied") : t("Kopyala", "Copy")}
        </button>
      </div>
      <pre><code>{value}</code></pre>
    </div>
  );
}

function Text({ text }: { text: string }) {
  const blocks = useMemo(() => splitCodeBlocks(text), [text]);
  return (
    <>
      {blocks.map((b, i) => b.kind === "code"
        ? <CodeBlock key={i} lang={b.lang} value={b.value} />
        : parseBlocks(b.value).map((blk, j) => {
          const k = `${i}-${j}`;
          if (blk.kind === "h") return <p key={k} className="chat-h" data-level={blk.level}><Rich text={blk.text} /></p>;
          if (blk.kind === "ul") return <ul key={k} className="chat-list-ul">{blk.items.map((it, n) => <li key={n}><Rich text={it} /></li>)}</ul>;
          if (blk.kind === "ol") return <ol key={k} className="chat-list-ol" start={blk.start}>{blk.items.map((it, n) => <li key={n}><Rich text={it} /></li>)}</ol>;
          if (blk.kind === "quote") return <blockquote key={k} className="chat-quote"><Rich text={blk.text} /></blockquote>;
          return <p key={k} className="chat-text"><Rich text={blk.text} /></p>;
        }))}
    </>
  );
}

function Tools({ item }: { item: Extract<ChatItem, { kind: "tools" }> }) {
  const [open, setOpen] = useState(false);
  const names = [...new Set(item.calls.map((c) => c.name))].slice(0, 3).join(", ");
  return (
    <div className="chat-tools" data-open={open || undefined}>
      <button type="button" className="chat-tools-head" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        <Icon as={Wrench} size={13} />
        <span>{t(`${item.calls.length} araç adımı`, `${item.calls.length} tool step${item.calls.length === 1 ? "" : "s"}`)}</span>
        <span className="meta faint chat-tools-names">{names}</span>
        <span className="chat-tools-chev"><Icon as={ChevronRight} size={13} /></span>
      </button>
      {open && (
        <ol className="chat-tools-list">
          {item.calls.map((c, i) => (
            <li key={i}><b className="mono">{c.name}</b> <span className="meta mono">{c.summary}</span>
              {c.output ? <pre className="chat-tool-out">{c.output}</pre> : null}</li>
          ))}
        </ol>
      )}
    </div>
  );
}

export function ChatPane({ terminalId, onShowTerminal }: { terminalId: string; onShowTerminal: () => void }) {
  const agents = useStore((s) => s.agents);
  const isPrivate = useStore((s) => s.terminals.find((x) => x.id === terminalId)?.hidden === true);
  // Döküm sohbet arşivinden gelir; arşiv kapalıysa hiç dolmaz.
  const archiveOff = useStore((s) => s.settings["sohbet_arsiv_acik"] === false);
  const agent = useMemo(() => agentForTerminal(agents, terminalId), [agents, terminalId]);
  // Antigravity ve OpenCode dökümü sohbet arşivinde mesaj olarak yok: bu ajanlarda görünüm açıkça desteklenmediğini söyler.
  const otherProvider = useMemo(() => (agent ? null : agents.find((a) => a.terminal_id === terminalId)?.provider ?? null), [agent, agents, terminalId]);
  // Gizli oturumlar sohbet arşivine yazılmaz; döküm hiç gelmeyeceği için hiç sorgulanmaz.
  const sid = agent && !isPrivate && !archiveOff ? archiveIdFor(agent) : null;
  const [messages, setMessages] = useState<SohbetMessage[]>([]);
  const [loadedFor, setLoadedFor] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [note, setNote] = useState("");
  const listRef = useRef<HTMLDivElement>(null);
  const atBottom = useRef(true);
  const nextOffset = useRef(0);
  const sidRef = useRef<string | null>(null);
  const lastIngest = useRef(0);
  const stamp = agent?.updated_at ?? 0;

  useEffect(() => {
    if (!sid) return;
    let alive = true;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let fresh = false;
    if (sidRef.current !== sid) { sidRef.current = sid; nextOffset.current = 0; fresh = true; }
    const tick = async () => {
      try {
        // Arşiv taraması tüm dökümleri gezer: ajan durumu sık değişse de en çok INGEST_MS'de bir istenir.
        if (Date.now() - lastIngest.current >= INGEST_MS) {
          lastIngest.current = Date.now();
          const r = await client.request("sohbet.ingest", { full: false }).catch(() => null);
          // Tarama arka planda başlar; yeni satırlar arşive düşsün diye kısa bekle (yoksa bir tur geç görünür).
          if (r?.started && alive) await new Promise((res) => setTimeout(res, 900));
        }
        let d = await client.request("sohbet.get", { id: sid, offset: nextOffset.current, limit: PAGE });
        // İlk açılışta uzun oturumun son sayfası gösterilir (baştan 200 mesaj değil).
        if (fresh && d.total > PAGE) d = await client.request("sohbet.get", { id: sid, offset: d.total - PAGE, limit: PAGE });
        if (!alive) return;
        nextOffset.current = Math.max(nextOffset.current, d.total);
        const first = fresh;
        fresh = false;
        setMessages((prev) => (first ? d.messages : mergeByIdx(prev, d.messages)));
        setLoadedFor(sid);
        setNote("");
      } catch {
        if (alive) setNote(t("Oturum dökümü henüz arşivde yok; ajan ilk yanıtı yazınca görünür.", "The session transcript is not in the archive yet; it shows up after the agent's first reply."));
      }
      if (alive && document.visibilityState !== "hidden") timer = setTimeout(tick, POLL_MS);
      else if (alive) timer = setTimeout(tick, POLL_MS * 4);
    };
    void tick();
    return () => { alive = false; if (timer) clearTimeout(timer); };
    // stamp: ajan durumu değişince hemen yeniden çek
  }, [sid, stamp]); // eslint-disable-line react-hooks/exhaustive-deps

  const items = useMemo(() => (loadedFor === sid ? toChatItems(messages) : []), [messages, loadedFor, sid]);

  useEffect(() => {
    const el = listRef.current;
    if (el && atBottom.current) el.scrollTop = el.scrollHeight;
  }, [items.length]);

  const state = composerState(agent);
  const send = () => {
    if (state === "permission" || state === "none" || state === "ended") return;
    if (sendPromptToTerminal(terminalId, draft)) { setDraft(""); atBottom.current = true; }
    else setNote(t("Terminal bağlı değil; istem gönderilemedi.", "The terminal is not connected; the prompt was not sent."));
  };

  return (
    <section className="chat-pane" aria-label={t("Sohbet görünümü (deneysel)", "Chat view (experimental)")}
      onKeyDown={(e) => { if (e.key === "Escape" && !e.nativeEvent.isComposing) { e.preventDefault(); onShowTerminal(); } }}>
      <header className="chat-pane-head">
        <span className="chat-badge">{t("Deneysel", "Experimental")}</span>
        <span className="meta faint">{agent ? `${agent.provider} · ${agent.session_id.slice(0, 8)}` : t("Ajan yok", "No agent")}</span>
        <span className="chat-pane-spacer" />
        <button type="button" className="btn" data-variant="ghost" onClick={onShowTerminal}>
          <Icon as={SquareTerminal} size={14} />{t("Terminale dön", "Back to terminal")}
        </button>
      </header>
      <div className="chat-list" ref={listRef} role="log" aria-live="polite"
        onScroll={(e) => { const el = e.currentTarget; atBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40; }}>
        {isPrivate && <p className="chat-empty meta">{t("Gizli oturum: döküm arşive yazılmadığı için sohbet görünümü kullanılamaz. Terminalde devam et.", "Private session: the transcript is not archived, so the chat view is not available. Keep working in the terminal.")}</p>}
        {!isPrivate && archiveOff && <p className="chat-empty meta">{t("Sohbet arşivi kapalı, bu yüzden döküm gösterilemiyor. Sohbet Geçmişi ayarlarından açabilirsin.", "The chat archive is off, so the transcript cannot be shown. You can turn it on in Chat history settings.")}</p>}
        {!isPrivate && !archiveOff && !agent && otherProvider && <p className="chat-empty meta">{t(`Sohbet görünümü şimdilik yalnız Claude ve Codex oturumlarında çalışır; bu terminalde ${otherProvider} var. Terminalde devam et.`, `The chat view only works with Claude and Codex sessions for now; this terminal runs ${otherProvider}. Keep working in the terminal.`)}</p>}
        {!isPrivate && !archiveOff && !agent && !otherProvider && <p className="chat-empty meta">{t("Sohbet görünümü bu terminalde çalışan bir Claude ya da Codex oturumu bulunca açılır.", "The chat view opens once a Claude or Codex session runs in this terminal.")}</p>}
        {!isPrivate && !archiveOff && agent && items.length === 0 && <p className="chat-empty meta">{note || t("Döküm yükleniyor…", "Loading transcript…")}</p>}
        {items.map((it) => it.kind === "tools"
          ? <Tools key={`t${it.idx}`} item={it} />
          : (
            <div key={it.idx} className="chat-msg" data-role={it.kind}>
              <div className="chat-bubble">
                {it.kind === "assistant" && agent && <span className="chat-who">{agent.provider === "codex" ? "Codex" : "Claude"}</span>}
                <Text text={it.text} />
              </div>
            </div>
          ))}
        {state === "busy" && items.length > 0 && <div className="chat-typing" aria-label={t("Ajan çalışıyor", "Agent is working")}><i /><i /><i /></div>}
      </div>
      {state === "permission" && (
        <div className="chat-perm" role="status">
          <span>{t("Ajan izin bekliyor. Onayı terminalde ver.", "The agent is waiting for permission. Answer it in the terminal.")}</span>
          <button type="button" className="btn" onClick={onShowTerminal}>{t("Terminale geç", "Go to terminal")}</button>
        </div>
      )}
      {state === "ended" && <p className="meta faint chat-note" role="status">{t("Oturum bitti; terminal kabuğa dönmüş olabilir, bu yüzden buradan istem gönderilmez.", "The session has ended; the terminal may be back at the shell, so prompts are not sent from here.")}</p>}
      {note && items.length > 0 && <p className="meta faint chat-note">{note}</p>}
      <form className="chat-composer" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <textarea className="chat-input" rows={1} value={draft} disabled={!agent || state === "ended"} autoFocus
          placeholder={agent ? t("Ajana yaz… (Enter gönderir, Shift+Enter yeni satır)", "Message the agent… (Enter sends, Shift+Enter new line)") : ""}
          aria-label={t("İstem", "Prompt")}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} />
        <button type="submit" className="chat-send" aria-label={t("Gönder", "Send")} disabled={!draft.trim() || state === "permission" || state === "ended" || !agent}>
          <Icon as={ArrowUp} size={16} />
        </button>
      </form>
    </section>
  );
}
