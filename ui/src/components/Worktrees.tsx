// P34: proje çalışma alanında "Worktree'ler": dal, değişen sayısı, son commit, birleşme, kilit, içindeki terminal.
// "Sil" yalnız daemon'un silinebilir dediği satırda etkindir; onay diyaloğu var, yeniden denetim daemon'da (asla --force).
// Metinler düz metin düğümü. Eski/uyumsuz daemon'da (worktree.list yok) git durumundaki yalın liste gösterilir.
import { useCallback, useEffect, useRef, useState } from "react";
import { listWorktrees, openTerminal, removeWorktree } from "../app/actions";
import type { GitStatus, WorktreeInfo, WorktreeList } from "../lib/protocol.gen";
import { useStore } from "../lib/store";
import { useNow } from "../lib/useNow";
import { removeHint, wtFlags, wtMeta, wtTitle } from "../lib/worktrees";
import { Button, Dialog } from "./ui";
import { WorktreeCreateDialog } from "./WorktreeCreate";
import { WorktreeDiffDialog } from "./WorktreeDiff";
import { t, t as L } from "../lib/dil";

type Load = { phase: "loading" } | { phase: "failed" } | { phase: "ready"; data: WorktreeList };

function PlainList({ projectId, git }: { projectId: string; git: GitStatus }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const open = async (worktreeId: string) => {
    setError("");
    setBusy(worktreeId);
    try {
      await openTerminal("claude", { kind: "project", projectId }, { stay: true, worktreeId });
    } catch (e) {
      setError((e as Error).message || t("Worktree terminali açılamadı", "Could not open the worktree terminal"));
    } finally {
      setBusy(null);
    }
  };
  if (git.worktrees.length === 0) return null;
  return (
    <div className="stack">
      <span className="section-label">{t("Çalışma ağaçları", "Worktrees")} ({git.worktrees.length})</span>
      <ul className="wt-list">
        {git.worktrees.map((w) => (
          <li key={w.id} className="wt-row">
            <span className="wt-info mono meta" title={`${w.branch ?? t("ayrık", "detached")} · ${w.path}`}>{w.branch ?? t("ayrık", "detached")} · {w.path}</span>
            <button type="button" className="btn" disabled={busy !== null} onClick={() => void open(w.id)}
              aria-label={t(`${w.branch ?? w.id} için terminal aç`, `Open terminal for ${w.branch ?? w.id}`)}>
              {busy === w.id ? t("Açılıyor", "Opening") : t("Aç", "Open")}
            </button>
          </li>
        ))}
      </ul>
      {error && <span className="meta error-text" role="alert">{error}</span>}
    </div>
  );
}

function ConfirmRemove({ w, busy, error, onCancel, onConfirm }: {
  w: WorktreeInfo; busy: boolean; error: string; onCancel(): void; onConfirm(): void;
}) {
  return (
    <Dialog open onClose={busy ? () => undefined : onCancel} title={t("Worktree'yi sil", "Remove worktree")}>
      <div className="dialog-body stack">
        <p style={{ margin: 0 }}>
          {t("Silinecek worktree:", "Worktree to remove:")} <b className="mono">{wtTitle(w)}</b>. {t("Dal ana dala birleşmiş, klasör temiz ve kilitsiz; commit'ler ana dalda kalır.", "The branch is merged into the main branch and the folder is clean and unlocked; the commits stay on the main branch.")}
        </p>
        <span className="meta mono wt-path" title={w.path}>{w.path}</span>
        <span className="meta faint">{t("Önce klasördeki bağlantılar (ör. node_modules) ayrılır, sonra", "Links in the folder (such as node_modules) are detached first, then")} <span className="mono">git worktree remove</span>{t(" ve birleşmiş dal için ", " runs, and for a merged branch ")}
          <span className="mono">git branch -d</span>{t(" çalışır. Zorla silme yok.", ". Nothing is force-deleted.")}</span>
        {error && <span className="meta error-text" role="alert">{error}</span>}
      </div>
      <div className="dialog-actions">
        <Button variant="ghost" disabled={busy} onClick={onCancel}>{t("Vazgeç", "Cancel")}</Button>
        <button type="button" className="btn" data-variant="danger" disabled={busy} onClick={onConfirm}>{busy ? t("Siliniyor", "Removing") : t("Sil", "Remove")}</button>
      </div>
    </Dialog>
  );
}

export function WorktreeSection({ projectId, git }: { projectId: string; git: GitStatus }) {
  const terminals = useStore((s) => s.terminals);
  const titles = new Map(terminals.map((t) => [t.id, t.title]));
  const now = useNow(30_000);
  const [load, setLoad] = useState<Load>({ phase: "loading" });
  const [busyOpen, setBusyOpen] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState<WorktreeInfo | null>(null);
  const [creating, setCreating] = useState(false);
  const [diffOf, setDiffOf] = useState<WorktreeInfo | null>(null);
  const [removing, setRemoving] = useState(false);
  const [removeError, setRemoveError] = useState("");
  const [notice, setNotice] = useState("");
  const seq = useRef(0);

  // Git durumu ya da terminal listesi değişince yeniden okunur (daemon git yoklaması zaten sınırlı).
  const sig = `${git.branch ?? ""}|${git.changed}|${git.worktrees.map((w) => w.id).join(",")}|${terminals.map((t) => `${t.id}${t.status}`).join(",")}`;
  const reload = useCallback(() => {
    const mine = ++seq.current;
    listWorktrees(projectId)
      .then((data) => {
        if (mine !== seq.current) return;
        if (typeof data?.available !== "boolean" || !Array.isArray(data.items)) throw new Error(L("beklenmeyen yanıt", "unexpected response"));
        setLoad({ phase: "ready", data });
      })
      .catch(() => { if (mine === seq.current) setLoad((l) => (l.phase === "ready" ? l : { phase: "failed" })); });
  }, [projectId]);
  useEffect(() => {
    reload(); // sig bilinçli bağımlılık: değişince yeniden oku (proje değişince bileşen key ile sıfırlanır)
  }, [sig, reload]);

  if (load.phase !== "ready") return <PlainList projectId={projectId} git={git} />;
  if (!load.data.available) return null; // git yok / depo değil: bölüm gizli
  const { items, truncated } = load.data;

  const open = async (w: WorktreeInfo) => {
    setError("");
    setBusyOpen(w.id);
    try {
      await openTerminal("claude", { kind: "project", projectId }, { stay: true, worktreeId: w.id });
    } catch (e) {
      setError((e as Error).message || t("Worktree terminali açılamadı", "Could not open the worktree terminal"));
    } finally {
      setBusyOpen(null);
    }
  };
  const doRemove = async () => {
    if (!confirm) return;
    setRemoving(true);
    setRemoveError("");
    try {
      const res = await removeWorktree(projectId, confirm.id);
      setNotice(res.message);
      setConfirm(null);
      reload();
    } catch (e) {
      setRemoveError((e as Error).message || t("Silinemedi", "Could not remove"));
      reload();
    } finally {
      setRemoving(false);
    }
  };

  return (
    <div className="stack wt-section" aria-label={t("Worktree'ler", "Worktrees")} role="group">
      <div className="wt-bar">
        <span className="section-label">{t("Worktree'ler", "Worktrees")} ({items.length}{truncated ? "+" : ""})</span>
        <span className="wt-actions">
          <Button variant="ghost" onClick={reload} aria-label={t("Worktree listesini yenile", "Refresh the worktree list")}>{t("Yenile", "Refresh")}</Button>
          <Button onClick={() => setCreating(true)}>{t("Yeni worktree", "New worktree")}</Button>
        </span>
      </div>
      <ul className="wt-list wt-rich">
        {items.map((w) => {
          const title = wtTitle(w);
          return (
            <li key={w.id} className="wt-item" data-main={w.is_main} data-removable={w.removable}>
              <div className="wt-head">
                <span className="wt-name mono" title={`${title} · ${w.path}`}>{title}</span>
                <span className="wt-actions">
                  <button type="button" className="btn" disabled={busyOpen !== null || w.missing}
                    aria-label={t(`${title} için terminal aç`, `Open terminal for ${title}`)} onClick={() => void open(w)}>
                    {busyOpen === w.id ? t("Açılıyor", "Opening") : t("Aç", "Open")}
                  </button>
                  <button type="button" className="btn" data-variant="ghost" disabled={w.missing || w.prunable}
                    aria-label={t(`${title} değişikliklerini göster`, `Show changes in ${title}`)} onClick={() => setDiffOf(w)}>
                    {t("Değişiklikler", "Changes")}
                  </button>
                  {!w.is_main && (
                    <button type="button" className="btn" data-variant="ghost" disabled={!w.removable}
                      aria-label={t(`${title} worktree'sini sil`, `Delete worktree ${title}`)} title={removeHint(w)}
                      onClick={() => { setRemoveError(""); setConfirm(w); }}>
                      {t("Sil", "Remove")}
                    </button>
                  )}
                </span>
              </div>
              <span className="wt-meta meta">{wtMeta(w, now).join(" · ")}</span>
              <span className="wt-flags">
                {wtFlags(w).map((f) => <span key={f.id} className="wt-flag" data-tone={f.tone}>{f.text}</span>)}
                {w.terminals.map((id) => (
                  <button key={id} type="button" className="wt-flag wt-term" data-tone="info" title={t("Bu terminale git", "Go to this terminal")}
                    onClick={() => useStore.getState().set({ terminalId: id })}>
                    {titles.get(id) ?? id}
                  </button>
                ))}
              </span>
              {!w.is_main && !w.removable && w.blocked_reason && <span className="meta faint wt-why">{w.blocked_reason}</span>}
            </li>
          );
        })}
      </ul>
      {truncated && <span className="meta faint">{t("Liste kesildi: ilk 100 worktree gösteriliyor.", "List cut: showing the first 100 worktrees.")}</span>}
      {notice && <span className="meta wt-notice" role="status">{notice}</span>}
      {error && <span className="meta error-text" role="alert">{error}</span>}
      {creating && (
        <WorktreeCreateDialog projectId={projectId} onClose={() => { setCreating(false); reload(); }}
          onCreated={(branch) => {
            setCreating(false);
            setNotice(t(`${branch} için worktree hazır`, `The worktree for ${branch} is ready`));
            reload();
          }} />
      )}
      {diffOf && <WorktreeDiffDialog projectId={projectId} w={diffOf} onClose={() => setDiffOf(null)} />}
      {confirm && (
        <ConfirmRemove w={confirm} busy={removing} error={removeError}
          onCancel={() => setConfirm(null)} onConfirm={() => void doRemove()} />
      )}
    </div>
  );
}
