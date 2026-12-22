// Sekmedeki dal rozeti: terminalin worktree kimliği → projenin git durumundaki dal. Daemon git durumunu, terminali açık
// projelerde sürekli yoklar; dal terminalde değişse de rozet kendiliğinden güncellenir.
import { useEffect, useRef } from "react";
import { client } from "../app/connection";
import { t } from "./dil";
import type { ProjectDetail, Terminal } from "./protocol.gen";
import { useStore } from "./store";

type Details = Record<string, ProjectDetail>;

/** Worktree'de olmayan ve gizli terminalde rozet yok. Dal bilinmiyorsa tahmin edilmez, yalnız "worktree" yazılır. */
export function branchBadge(term: Terminal | undefined, details: Details): { text: string; title: string } | undefined {
  if (!term?.worktree_id || term.hidden) return undefined;
  const git = term.project_id ? details[term.project_id]?.git : undefined;
  const w = git?.worktrees.find((x) => x.id === term.worktree_id);
  if (!w) return { text: "worktree", title: t(`Worktree: ${term.cwd}`, `Worktree: ${term.cwd}`) };
  const text = w.branch ?? t("ayrık HEAD", "detached HEAD");
  return { text, title: `${text} · ${w.path}` };
}

/** Rozeti gereken ama git durumu elde olmayan projeleri bağlantı başına bir kez ister (sayfa yenilenince olay beklenmez). */
export function useWorktreeDetails(terminals: readonly Terminal[]): Details {
  const details = useStore((s) => s.details);
  const seq = useStore((s) => s.snapshotSeq);
  const asked = useRef(new Set<string>());
  const need = [...new Set(terminals.filter((x) => x.worktree_id && x.project_id && !x.hidden && x.status === "running"
    && !details[x.project_id]?.git).map((x) => x.project_id!))].sort().join("\0");
  useEffect(() => {
    if (!need) return;
    for (const id of need.split("\0")) {
      const key = `${seq}\0${id}`;
      if (asked.current.has(key)) continue;
      asked.current.add(key);
      client.request("project.get", { project_id: id })
        .then((d) => useStore.getState().pushEvent("project.updated", d))
        .catch(() => { /* rozet "worktree" olarak kalır; sonraki bağlantıda yeniden istenir */ });
    }
  }, [need, seq]);
  return details;
}
