// Terminal durum çubuğunda "Değişiklikler": terminalin çalıştığı klasörün (worktree ya da ana klasör) diff penceresini açar.
import { useState } from "react";
import { listWorktrees } from "../app/actions";
import { t } from "../lib/dil";
import type { Terminal, WorktreeInfo } from "../lib/protocol.gen";
import { useStore } from "../lib/store";
import { Button } from "./ui";
import { WorktreeDiffDialog } from "./WorktreeDiff";

/** Terminalin klasörü: kayıtlı worktree, yoksa daemon'un terminali içinde gösterdiği satır, o da yoksa ana klasör. */
export function folderOf(term: Pick<Terminal, "id" | "worktree_id">, items: readonly WorktreeInfo[]): WorktreeInfo | undefined {
  if (term.worktree_id) return items.find((w) => w.id === term.worktree_id);
  return items.find((w) => w.terminals.includes(term.id)) ?? items.find((w) => w.is_main);
}

export function TerminalChanges({ term }: { term: Terminal }) {
  const pid = term.project_id;
  const hasGit = useStore((s) => Boolean(pid && s.details[pid]?.git));
  const [open, setOpen] = useState<{ term: string; w: WorktreeInfo } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ term: string; text: string } | null>(null);
  if (!pid || term.hidden || !(term.worktree_id || hasGit)) return null;
  const show = async () => {
    setBusy(true);
    setError(null);
    try {
      const w = folderOf(term, (await listWorktrees(pid)).items);
      if (w && !w.missing) setOpen({ term: term.id, w });
      else setError({ term: term.id, text: t("Klasör artık yok", "The folder is gone") });
    } catch (e) {
      setError({ term: term.id, text: (e as Error).message || t("Değişiklikler okunamadı", "Could not read the changes") });
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <Button variant="ghost" disabled={busy} onClick={() => void show()} title={t("Bu klasördeki dosya değişikliklerini gör", "See the file changes in this folder")}>
        {t("Değişiklikler", "Changes")}
      </Button>
      {error?.term === term.id && <span className="error-text" role="alert">{error.text}</span>}
      {open?.term === term.id && <WorktreeDiffDialog projectId={pid} w={open.w} terminalId={term.id} onClose={() => setOpen(null)} />}
    </>
  );
}
