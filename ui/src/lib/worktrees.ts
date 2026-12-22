// P34: worktree satırı metinleri ve şablon süzgeci. Saf işlevler; HTML üretmez (metinler düz metin düğümü olarak basılır).
import { ago } from "./format";
import { t } from "./dil";
import type { LaunchTemplate, WorktreeInfo } from "./protocol.gen";
import type { LaunchTarget } from "./store";

/** Satır başlığı: dal adı ya da ayrık HEAD (kısa commit ile). */
export function wtTitle(w: WorktreeInfo): string {
  if (w.branch) return w.branch;
  return w.commit ? t(`ayrık HEAD (${w.commit.hash})`, `detached HEAD (${w.commit.hash})`) : t("ayrık HEAD", "detached HEAD");
}

/** İkinci satır parçaları: değişen sayısı, son commit, zaman. */
export function wtMeta(w: WorktreeInfo, now: number): string[] {
  if (w.missing) return [t("klasör diskte yok", "folder missing on disk")];
  const parts: string[] = [];
  parts.push(w.changed == null ? t("durum okunamadı", "status unreadable") : w.changed === 0 ? t("temiz", "clean") : t(`${w.changed} değişen`, `${w.changed} changed`));
  if (w.commit) {
    const subject = w.commit.subject.length > 48 ? `${w.commit.subject.slice(0, 47)}…` : w.commit.subject;
    parts.push(`${w.commit.hash} ${subject}`, t(`${ago(w.commit.ts, now)} önce`, `${ago(w.commit.ts, now)} ago`));
  }
  return parts;
}

export interface WtFlag { id: string; text: string; tone: "ok" | "warn" | "info" }

/** Rozetler: ana klasör, kilit, birleşme, içindeki terminal. */
export function wtFlags(w: WorktreeInfo): WtFlag[] {
  const out: WtFlag[] = [];
  if (w.is_main) out.push({ id: "main", text: t("ana klasör", "main folder"), tone: "info" });
  if (w.locked) out.push({ id: "locked", text: t("kilitli", "locked"), tone: "warn" });
  if (w.prunable) out.push({ id: "prunable", text: t("eksik", "missing"), tone: "warn" });
  if (!w.is_main && w.merged === true) out.push({ id: "merged", text: t("birleşmiş", "merged"), tone: "ok" });
  if (!w.is_main && w.merged === false) out.push({ id: "unmerged", text: t("birleşmemiş", "unmerged"), tone: "warn" });
  if (w.terminals.length > 0) out.push({ id: "term", text: `terminal ${w.terminals.length}`, tone: "info" });
  return out;
}

/** Sil düğmesinin ipucu. */
export function removeHint(w: WorktreeInfo): string {
  return w.removable ? t("Birleşmiş, temiz, kilitsiz: silinebilir", "Merged, clean, unlocked: can be deleted") : (w.blocked_reason ?? t("Silinemez", "Can't be deleted"));
}

/** Anahtar: bu değişince liste yeniden okunur (git durumu, terminal listesi). */
export function refreshKey(gitSig: string, terminalSig: string): string {
  return `${gitSig}#${terminalSig}`;
}

/** Hedefe uyan şablonlar: proje hedefinde "project", şef hedefinde "chief". */
export function templatesFor(items: readonly LaunchTemplate[], target: LaunchTarget): LaunchTemplate[] {
  const want = target.kind === "project" ? "project" : "chief";
  return items.filter((t) => t.where === want);
}

/** Dosya durum harfinin (M A D T U ?) açıklaması. */
export function fileStatusText(status: string): string {
  switch (status) {
    case "M": return t("değişti", "modified");
    case "A": return t("eklendi", "added");
    case "D": return t("silindi", "deleted");
    case "T": return t("türü değişti", "type changed");
    case "U": return t("çakışma", "conflict");
    case "?": return t("izlenmiyor", "untracked");
    default: return status;
  }
}
