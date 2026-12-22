// Yeni worktree formu: dal adı + taban dal. Klasörü daemon seçer; ad burada düzeltilmez, kuralı daemon uygular.
import { useEffect, useRef, useState } from "react";
import { createWorktree, worktreeBranches } from "../app/actions";
import { t } from "../lib/dil";
import type { WorktreeBranches } from "../lib/protocol.gen";
import { createRefusal } from "../lib/worktrees";
import { Button, Dialog } from "./ui";

export function WorktreeCreateDialog({ projectId, onClose, onCreated }: {
  projectId: string; onClose(): void; onCreated(branch: string, worktreeId: string | null): void;
}) {
  const [branch, setBranch] = useState("");
  const [base, setBase] = useState("");
  const [list, setList] = useState<WorktreeBranches | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    worktreeBranches(projectId)
      .then((b) => { if (alive.current) setList(b); })
      .catch((e: Error) => { if (alive.current) setError(e.message || t("Dal listesi alınamadı", "Could not load the branches")); });
    return () => { alive.current = false; };
  }, [projectId]);

  const name = branch.trim();
  const submit = async () => {
    if (!name || busy) return;
    setError("");
    setBusy(true);
    try {
      const res = await createWorktree(projectId, name, base || null);
      if (!alive.current) return;
      if (res.state === "done") onCreated(name, res.worktree_id ?? null);
      else setError(createRefusal(res));
    } catch (e) {
      if (alive.current) setError((e as Error).message || t("Worktree oluşturulamadı.", "Could not create the worktree."));
    } finally {
      if (alive.current) setBusy(false);
    }
  };
  const main = list?.default ?? null;
  return (
    <Dialog open onClose={onClose} title={t("Yeni worktree", "New worktree")}>
      <form className="dialog-root" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
        <div className="dialog-body stack">
          <label className="wtc-field">
            <span>{t("Yeni dalın adı", "New branch name")}</span>
            <input className="input mono" value={branch} maxLength={120} spellCheck={false} autoComplete="off" disabled={busy}
              placeholder={t("ör. ozellik/arama", "e.g. feature/search")} onChange={(e) => setBranch(e.target.value)} />
          </label>
          <label className="wtc-field">
            <span>{t("Şu daldan başla", "Start from")}</span>
            <select className="select" value={base} disabled={busy || !list} onChange={(e) => setBase(e.target.value)}>
              <option value="">{main ? t(`${main} (ana klasörün dalı)`, `${main} (main folder's branch)`) : t("Ana klasörün şu anki commit'i", "The main folder's current commit")}</option>
              {list?.branches.filter((b) => b !== main).map((b) => <option key={b} value={b}>{b}</option>)}
            </select>
          </label>
          <span className="meta faint">{t("Kod klasöründeki .worktrees altında ayrı bir klasör açılır. Ana klasördeki commit'lenmemiş değişiklikler oraya gelmez.", "A separate folder is created under .worktrees in your code folder. Uncommitted changes in the main folder are not copied.")}</span>
          {busy && <span className="meta" role="status">{t("Oluşturuluyor. Büyük depoda bir dakika sürebilir.", "Creating. This can take up to a minute in a large repository.")}</span>}
          {error && <span className="meta error-text" role="alert">{error}</span>}
        </div>
        <div className="dialog-actions">
          <Button variant="ghost" onClick={onClose}>{busy ? t("Kapat, arkada sürsün", "Close, keep running") : t("Vazgeç", "Cancel")}</Button>
          <Button variant="primary" type="submit" disabled={busy || !name}>{t("Oluştur", "Create")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
