// Diff penceresindeki inceleme notları: satıra ya da dosyaya not yazılır, hepsi tek istem olarak o klasördeki ajana gider.
import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { t } from "../lib/dil";
import { copyText } from "../lib/buildInfo";
import type { Agent, Terminal, WorktreeInfo } from "../lib/protocol.gen";
import { MAX_NOTES, makeNote, reviewPrompt, targetLabel } from "../lib/reviewNotes";
import type { NoteTarget, ReviewNote } from "../lib/reviewNotes";
import { useStore } from "../lib/store";
import { agentForTerminal, chatViewEnabled, composerState } from "../terminal/chatView";
import { enqueuePrompt, noteDirectSend } from "../terminal/promptQueue";
import { sendPromptToTerminal } from "../terminal/termPool";
import { Button, Icon } from "./ui";

/** Notların gideceği ajan: pencere bir terminalden açıldıysa oradaki ajan (`prefer`); yoksa bu klasörde açık, oturumu
 *  süren terminallerden en son hareket eden. */
export function agentIn(w: Pick<WorktreeInfo, "id" | "is_main" | "terminals">, terminals: readonly Terminal[], agents: readonly Agent[], prefer?: string): Agent | null {
  let best: Agent | null = null;
  for (const term of terminals) {
    if (term.status !== "running" || !(w.terminals.includes(term.id) || (!w.is_main && term.worktree_id === w.id))) continue;
    const a = agentForTerminal(agents, term.id);
    if (a && composerState(a) !== "ended" && term.id === prefer) return a;
    if (a && composerState(a) !== "ended" && (!best || a.updated_at > best.updated_at)) best = a;
  }
  return best;
}

export function ReviewNotes({ w, terminalId, target, notes, onTarget, onNotes }: {
  w: WorktreeInfo; terminalId?: string; target: NoteTarget | null; notes: ReviewNote[]; onTarget(t: NoteTarget | null): void; onNotes(n: ReviewNote[]): void;
}) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<{ text: string; bad: boolean } | null>(null);
  const terminals = useStore((s) => s.terminals);
  const agents = useStore((s) => s.agents);
  const chatOn = useStore((s) => chatViewEnabled(s.settings));
  const agent = agentIn(w, terminals, agents, terminalId);
  const say = (msg: string, bad = false) => setStatus({ text: msg, bad });
  const add = (e: React.FormEvent) => {
    e.preventDefault();
    if (!target || !text.trim()) return;
    if (notes.length >= MAX_NOTES) { say(t(`En çok ${MAX_NOTES} not. Önce bunları gönder.`, `At most ${MAX_NOTES} notes. Send these first.`), true); return; }
    onNotes([...notes, makeNote(target, text)]);
    setText("");
    setStatus(null);
    onTarget(null);
  };
  const send = async () => {
    const id = agent?.terminal_id;
    if (!agent || !id) return;
    const prompt = reviewPrompt(notes);
    const state = composerState(agent);
    if (state !== "ready") {
      // Kuyruk yalnız sohbet görünümünde görünür: kapalıysa görünmeyen bir yere istem bırakılmaz.
      if (chatOn && enqueuePrompt(id, prompt)) { onNotes([]); say(t("Ajan çalışıyor; notlar sıraya alındı.", "The agent is working; the notes are queued.")); }
      else say(t("Ajan şu an çalışıyor ya da onay bekliyor. Bitince gönder ya da kopyala.", "The agent is working or waiting for approval. Send when it is done, or copy."), true);
      return;
    }
    setBusy(true);
    const result = await sendPromptToTerminal(id, prompt);
    setBusy(false);
    if (result === "sent") { noteDirectSend(id); onNotes([]); say(t("Notlar ajana gönderildi.", "The notes were sent to the agent.")); }
    else if (result === "failed") say(t("Terminale ulaşılamadı. Terminali bir kez aç ya da notları kopyala.", "Could not reach the terminal. Open it once, or copy the notes."), true);
    else say(t("Terminalde Enter bekleyen bir metin var; terminali kontrol et.", "There is text waiting for Enter in the terminal; check it."), true);
  };
  // Başka satıra tıklanınca yazılan metin kalır, odak kutuya döner.
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => { if (target) input.current?.focus(); }, [target]);
  if (!target && notes.length === 0 && !status) return null;
  return (
    <div className="wtd-act wtd-notes" role="group" aria-label={t("İnceleme notları", "Review notes")}>
      {target && (
        <form className="wtd-note-form" onSubmit={add}>
          <span className="meta mono" title={target.code || undefined}>{targetLabel(target)}</span>
          <input ref={input} className="input" value={text} maxLength={1000} autoComplete="off" aria-label={t("Ajana not", "Note to the agent")}
            placeholder={t("Ajana not: ne değişsin?", "Note to the agent: what should change?")}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); onTarget(null); } }} />
          <Button type="submit" disabled={!text.trim()}>{t("Not ekle", "Add note")}</Button>
          <Button variant="ghost" onClick={() => onTarget(null)}>{t("Vazgeç", "Cancel")}</Button>
        </form>
      )}
      {notes.length > 0 && (
        <>
          <ul className="wtd-note-list">
            {notes.map((n) => (
              <li key={n.id}>
                <span className="meta mono">{targetLabel(n)}</span><span>{n.text}</span>
                <button type="button" className="btn" data-variant="ghost" aria-label={t(`${targetLabel(n)} notunu sil`, `Delete the note on ${targetLabel(n)}`)}
                  onClick={() => onNotes(notes.filter((x) => x.id !== n.id))}><Icon as={X} size={13} /></button>
              </li>
            ))}
          </ul>
          {agent && <Button variant="primary" disabled={busy} onClick={() => void send()}>{t(`${notes.length} notu ajana gönder`, notes.length === 1 ? "Send 1 note to the agent" : `Send ${notes.length} notes to the agent`)}</Button>}
          <Button variant={agent ? "ghost" : "default"} onClick={() => void copyText(reviewPrompt(notes)).then((ok) => say(ok ? t("Notlar kopyalandı.", "Notes copied.") : t("Panoya kopyalanamadı.", "Could not copy to the clipboard."), !ok))}>{t("Notları kopyala", "Copy notes")}</Button>
          {!agent && <span className="meta faint">{t("Bu klasörde açık ajan yok.", "No agent is open in this folder.")}</span>}
        </>
      )}
      {status && <span className={status.bad ? "meta error-text" : "meta"} role={status.bad ? "alert" : "status"}>{status.text}</span>}
    </div>
  );
}
