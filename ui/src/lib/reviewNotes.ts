// Diff okurken ajana yazılan notlar. Worktree başına yalnız bellekte durur; pencere kapanıp açılınca kaybolmaz.
import type { DiffRow } from "./diff";
import { t } from "./dil";

export interface NoteTarget { path: string; line: number | null; removed: boolean; code: string }
export interface ReviewNote extends NoteTarget { id: number; text: string }

export const MAX_NOTES = 50;
const CODE_MAX = 160;
const byFolder = new Map<string, ReviewNote[]>();
let nextId = 1;

export function readNotes(folder: string): ReviewNote[] {
  return byFolder.get(folder) ?? [];
}
export function writeNotes(folder: string, notes: ReviewNote[]): void {
  if (notes.length > 0) byFolder.set(folder, notes); else byFolder.delete(folder);
}
export function makeNote(target: NoteTarget, text: string): ReviewNote {
  return { ...target, id: nextId++, text: text.trim() };
}

/** Diff satırından not hedefi; parça başlığı ve bilgi satırına not yazılmaz. */
export function lineTarget(path: string, row: DiffRow | undefined): NoteTarget | null {
  if (!row || row.kind === "hunk" || row.kind === "note") return null;
  const removed = row.kind === "del";
  return { path, line: removed ? row.oldNo : row.newNo, removed, code: row.text.trim().slice(0, CODE_MAX) };
}

export function targetLabel(n: NoteTarget): string {
  if (n.line === null) return n.path;
  return n.removed ? t(`${n.path}:${n.line} (silinen satır)`, `${n.path}:${n.line} (removed line)`) : `${n.path}:${n.line}`;
}

/** Ajana gidecek istem: her not dosya:satır, satırın kendisi ve kullanıcının sözüyle. */
export function reviewPrompt(notes: readonly ReviewNote[]): string {
  const rows = notes.map((n) => `- ${targetLabel(n)}${n.code ? ` «${n.code}»` : ""}: ${n.text.replace(/\s*\n\s*/g, " ")}`);
  return [t("Değişikliklerini inceledim. Şu notlara göre düzelt:", "I reviewed your changes. Please fix these:"), ...rows].join("\n");
}
