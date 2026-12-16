// Notlar > "PDF olarak dışa aktar" (pmd). Klasör tam yol olarak yazılır (arayüzün dosya iletişim izni yok); daemon
// vault içini reddeder, aynı anda ikinci dışa aktarmayı "meşgul" diye geri çevirir.
import { useState } from "react";
import { Button, Input } from "../../components/ui";
import { exportNotesPdf, findTool, isAbsoluteDir, listTools, toolUsable } from "../../lib/araclar";
import { araclarCopy } from "../../metin/araclar";

export function PdfExport({ onlyOpen }: { onlyOpen: boolean }) {
  const t = araclarCopy();
  const [open, setOpen] = useState(false);
  const [dir, setDir] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  const start = async () => {
    setOpen(true);
    setError("");
    setNote("");
    try {
      const list = await listTools();
      if (!toolUsable(findTool(list, "pmd"))) setError(t.pdfAracYok);
      setDir((cur) => cur || list.export_dir || ""); // yanıt gelene dek yazılan değer ezilmez
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const submit = async () => {
    setBusy(true);
    setError("");
    setNote("");
    try {
      const res = await exportNotesPdf(dir, onlyOpen);
      setNote(t.pdfTamam(res.count, res.path) + (res.style === "yerlesik" ? ` ${t.pdfYerlesikUyari}` : ""));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (!open) {
    return <Button variant="ghost" onClick={() => void start()}>{t.pdfDugme}</Button>;
  }
  return (
    <form className="row" aria-label={t.pdfDugme} onSubmit={(e) => { e.preventDefault(); void submit(); }}>
      <Input aria-label={t.pdfKlasor} title={t.pdfKlasorIpucu} placeholder={t.pdfKlasor} value={dir}
        disabled={busy} onChange={(e) => setDir(e.target.value)} />
      <Button type="submit" variant="primary" disabled={busy || !isAbsoluteDir(dir)}>{t.pdfAktar}</Button>
      <Button variant="ghost" disabled={busy} onClick={() => setOpen(false)}>{t.vazgec}</Button>
      <span className="meta faint">{t.pdfKapsam(onlyOpen)}</span>
      {note && !error && <span className="meta" role="status">{note}</span>}
      {error && <span className="meta error-text" role="alert">{error}</span>}
    </form>
  );
}
