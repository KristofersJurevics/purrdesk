// "Hızlı not (Vault inbox)": vault'taki inbox.md dosyasına tek satır ekler (inbox.append, plan K20).
import { useState } from "react";
import { client } from "../app/connection";
import { useStore } from "../lib/store";
import { Button, Dialog, Input } from "./ui";

export function NoteDialog() {
  const open = useStore((s) => s.noteOpen);
  const close = () => useStore.getState().set({ noteOpen: false });
  return (
    <Dialog open={open} onClose={close} title="Hızlı not (Vault inbox)">
      <NoteForm onDone={close} />
    </Dialog>
  );
}

function NoteForm({ onDone }: { onDone(): void }) {
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    try {
      await client.request("inbox.append", { text: text.trim() });
      onDone();
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit}>
      <div className="dialog-body stack">
        <span className="meta faint">
          Vault inbox dosyasına tek satır ekler.
        </span>
        <Input aria-label="Not metni" placeholder="Vault inbox için tek satır not" value={text} onChange={(e) => setText(e.target.value)} />
        {error && <span className="meta error-text" role="alert">Kaydedilemedi: {error}</span>}
      </div>
      <div className="dialog-actions">
        <Button variant="ghost" onClick={onDone}>Vazgeç</Button>
        <Button variant="primary" type="submit" disabled={busy || !text.trim()}>Kaydet</Button>
      </div>
    </form>
  );
}
