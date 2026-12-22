// Sohbet görünümünde yazı kutusunun üstündeki görünür istem kuyruğu.
import { useEffect, useState } from "react";
import { useShallow } from "zustand/react/shallow";
import { ArrowUp, Check, Pencil, Trash2, X } from "lucide-react";
import { Icon } from "../components/ui";
import { t } from "../lib/dil";
import { useStore } from "../lib/store";
import { adoptQueue, removeQueued, resumeQueue, saveQueued, sendQueuedNow, setEditing, usePromptQueue } from "./promptQueue";
import type { HoldReason, QueuedPrompt } from "./promptQueue";
import "./promptQueue.css";

const HOLD: Record<HoldReason, () => string> = {
  error: () => t("Ajan hata verdi", "The agent hit an error"),
  limit: () => t("Hesap limiti doldu", "The account limit was reached"),
  session: () => t("Oturum değişti", "The session changed"),
  terminal: () => t("Terminal değişti", "The terminal changed"),
  ended: () => t("Oturum bitti", "The session ended"),
  stopped: () => t("Tur durduruldu ya da yarıda kaldı", "The turn was interrupted or did not finish"),
  input: () => t("Terminalde gönderilmemiş girdi var", "The terminal has unsent input"),
  enter: () => t("Metin terminalde kaldı, Enter gitmedi; terminali kontrol et", "The text is still in the terminal, Enter was not sent; check the terminal"),
};

function Row({ terminalId, item, editing, canSend, onFail }: {
  terminalId: string; item: QueuedPrompt; editing: boolean; canSend: boolean; onFail(): void;
}) {
  const [text, setText] = useState(item.text);
  // Bölme kapanırsa düzenleme kilidi kalmasın (yoksa kuyruk hiç gitmez).
  useEffect(() => (editing ? () => setEditing(terminalId, null) : undefined), [editing, terminalId]);
  const save = () => saveQueued(terminalId, item.id, text);
  if (editing) {
    return (
      <li className="chat-queue-item">
        <textarea className="input chat-queue-edit" autoFocus rows={2} value={text} aria-label={t("Sıradaki istemi düzenle", "Edit queued prompt")}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.nativeEvent.isComposing) return;
            // Esc burada kalır: sohbet görünümünden çıkmaz.
            if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); setEditing(terminalId, null); }
            else if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); save(); }
          }} />
        <button type="button" className="btn" data-variant="ghost" aria-label={t("Kaydet", "Save")} title={t("Kaydet", "Save")} onClick={save}><Icon as={Check} size={13} /></button>
        <button type="button" className="btn" data-variant="ghost" aria-label={t("Vazgeç", "Cancel")} title={t("Vazgeç", "Cancel")} onClick={() => setEditing(terminalId, null)}><Icon as={X} size={13} /></button>
      </li>
    );
  }
  return (
    <li className="chat-queue-item">
      <span className="chat-queue-text" title={item.text}>{item.text}</span>
      <button type="button" className="btn" data-variant="ghost" disabled={!canSend} aria-label={t("Şimdi gönder", "Send now")} title={t("Şimdi gönder", "Send now")}
        onClick={() => void sendQueuedNow(terminalId, item.id).then((ok) => { if (!ok) onFail(); })}><Icon as={ArrowUp} size={13} /></button>
      <button type="button" className="btn" data-variant="ghost" aria-label={t("Düzenle", "Edit")} title={t("Düzenle", "Edit")}
        onClick={() => { setText(item.text); setEditing(terminalId, item.id); }}><Icon as={Pencil} size={13} /></button>
      <button type="button" className="btn" data-variant="ghost" aria-label={t("Sil", "Delete")} title={t("Sil", "Delete")}
        onClick={() => removeQueued(terminalId, item.id)}><Icon as={Trash2} size={13} /></button>
    </li>
  );
}

export function PromptQueueList({ terminalId, canSend, onFail }: { terminalId: string; canSend: boolean; onFail(): void }) {
  const queue = usePromptQueue((s) => s.queues[terminalId]);
  const all = usePromptQueue((s) => s.queues);
  const alive = useStore(useShallow((s) => s.terminals.map((x) => x.id)));
  const loaded = useStore((s) => s.loaded);
  const orphans = loaded ? Object.keys(all).filter((id) => id !== terminalId && !alive.includes(id)) : [];
  if (!queue && orphans.length === 0) return null;
  return (
    <section className="chat-queue" aria-label={t("İstem kuyruğu", "Prompt queue")}>
      {orphans.map((id) => (
        <div className="chat-queue-head" key={id}>
          <span className="meta">{t(`Kapanan terminalden ${all[id].items.length} istem bekliyor`, `${all[id].items.length} prompt(s) left from a closed terminal`)}</span>
          <button type="button" className="btn" data-variant="ghost" onClick={() => adoptQueue(id, terminalId)}>{t("Buraya taşı", "Move here")}</button>
        </div>
      ))}
      {queue && (
        <>
          <div className="chat-queue-head" role="status">
            <span className="meta">
              {t(`Sırada ${queue.items.length}`, `${queue.items.length} queued`)}
              {" · "}
              {queue.held
                ? t(`Duraklatıldı: ${HOLD[queue.held]()}`, `Paused: ${HOLD[queue.held]()}`)
                : t("ajan turunu bitirince sırayla gönderilir", "sent one by one as the agent finishes a turn")}
            </span>
            {queue.held && (
              <button type="button" className="btn" data-variant="ghost" disabled={!canSend} onClick={() => resumeQueue(terminalId)}>{t("Devam et", "Resume")}</button>
            )}
          </div>
          <ol className="chat-queue-list">
            {queue.items.map((item) => (
              <Row key={item.id} terminalId={terminalId} item={item} editing={queue.editing === item.id} canSend={canSend} onFail={onFail} />
            ))}
          </ol>
          <p className="meta faint chat-queue-foot">{t("Kuyruk yalnız bellekte; uygulama kapanınca silinir.", "The queue is kept in memory only; it is lost when the app closes.")}</p>
        </>
      )}
    </section>
  );
}
