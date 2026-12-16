// 0.6.0 #13: oturum özeti / devir kartı yardımcıları (saf işlevler).
import type { SessionSummary } from "./protocol.gen";
import { gecmisCopy, type GecmisLang } from "../metin/gecmis";
import { kasaLang } from "../metin/kasa";

/** Çok satırlı değeri tek satıra indirir (Markdown madde taşması olmasın). */
export function oneLine(value: string | null | undefined): string {
  return (value ?? "").replace(/\s+/g, " ").trim();
}

/** "Devir Kopyala": panoya yazılacak Markdown devir kartı (TR/EN başlıklarla). */
export function summaryMarkdown(s: SessionSummary, lang: GecmisLang = kasaLang()): string {
  const c = gecmisCopy(lang);
  const done = s.done.map(oneLine).filter(Boolean);
  const files = s.files.map(oneLine).filter(Boolean);
  const lines = [
    `# ${c.ozetBaslik}`,
    "",
    `**${c.hedef}:** ${oneLine(s.goal) || "-"}`,
    "",
    `## ${c.yapilanlar}`,
    ...(done.length ? done.map((x) => `- ${x}`) : ["- -"]),
    "",
    `## ${c.dokunulanDosyalar}`,
    ...(files.length ? files.map((x) => `- ${x}`) : ["- -"]),
    "",
    `**${c.acikKarar}:** ${oneLine(s.open_decision) || "-"}`,
    `**${c.sonrakiAdim}:** ${oneLine(s.next_step) || "-"}`,
  ];
  return lines.join("\n") + "\n";
}
