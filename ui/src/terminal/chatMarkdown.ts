// Sohbet görünümü için küçük, güvenli Markdown okuyucu: başlık, madde ve sıra listesi, paragraf; satır içinde
// `kod` ve **kalın**. HTML hiçbir zaman yorumlanmaz: çıktı yalnız düz metin parçalarıdır, React bunları kaçışlar.
export type Inline = { kind: "text" | "code" | "bold"; value: string };
export type Block =
  | { kind: "h"; level: 1 | 2 | 3; text: string }
  | { kind: "ul"; items: string[] }
  | { kind: "ol"; items: string[]; start: number }
  | { kind: "quote"; text: string }
  | { kind: "p"; text: string };

const BULLET = /^\s{0,3}[-*•]\s+(.*)$/;
const ORDERED = /^\s{0,3}(\d{1,3})[.)]\s+(.*)$/;
const HEADING = /^\s{0,3}(#{1,3})\s+(.*?)\s*#*\s*$/;
const QUOTE = /^\s{0,3}>\s?(.*)$/;

/** Metni blok listesine ayırır (kod çitleri önceden ayrılmış olmalı). */
export function parseBlocks(text: string): Block[] {
  const out: Block[] = [];
  let para: string[] = [];
  const flush = () => {
    if (para.length) out.push({ kind: "p", text: para.join("\n").trim() });
    para = [];
  };
  for (const raw of text.replace(/\r\n?/g, "\n").split("\n")) {
    const line = raw.replace(/\s+$/, "");
    if (!line.trim()) { flush(); continue; }
    const h = HEADING.exec(line);
    if (h) { flush(); out.push({ kind: "h", level: h[1].length as 1 | 2 | 3, text: h[2] }); continue; }
    const b = BULLET.exec(line);
    if (b) {
      flush();
      const last = out[out.length - 1];
      if (last?.kind === "ul") last.items.push(b[1]); else out.push({ kind: "ul", items: [b[1]] });
      continue;
    }
    const o = ORDERED.exec(line);
    if (o) {
      flush();
      const last = out[out.length - 1];
      if (last?.kind === "ol") last.items.push(o[2]); else out.push({ kind: "ol", items: [o[2]], start: Number(o[1]) || 1 });
      continue;
    }
    const q = QUOTE.exec(line);
    if (q) {
      flush();
      const last = out[out.length - 1];
      if (last?.kind === "quote") last.text += `\n${q[1]}`; else out.push({ kind: "quote", text: q[1] });
      continue;
    }
    // Liste maddesinin girintili devam satırı son maddeye eklenir.
    const last = out[out.length - 1];
    if (!para.length && /^\s{2,}\S/.test(line) && (last?.kind === "ul" || last?.kind === "ol")) {
      last.items[last.items.length - 1] += ` ${line.trim()}`;
      continue;
    }
    para.push(line);
  }
  flush();
  return out;
}

/** Satır içi `kod` ve **kalın** parçaları; eşleşmeyen işaretler düz metin kalır. */
export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  const re = /`([^`\n]+)`|\*\*([^*\n]+)\*\*/g;
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push({ kind: "text", value: text.slice(last, m.index) });
    out.push(m[1] !== undefined ? { kind: "code", value: m[1] } : { kind: "bold", value: m[2] });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ kind: "text", value: text.slice(last) });
  return out;
}
