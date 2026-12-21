// v4: ajan mesajları için ortak biçimli metin (sohbet görünümü ve Sohbet Geçmişi). Kod çitleri dil başlığı ve
// Kopyala düğmesiyle; geri kalanı küçük güvenli Markdown okuyucusundan (terminal/chatMarkdown) geçer. HTML yorumlanmaz.
import { useMemo, useState } from "react";
import { Check, Copy } from "lucide-react";
import { Icon } from "./ui";
import { splitCodeBlocks } from "../lib/sohbet";
import { t } from "../lib/dil";
import { parseBlocks, parseInline } from "../terminal/chatMarkdown";

function Rich({ text }: { text: string }) {
  return (
    <>
      {parseInline(text).map((p, i) => p.kind === "code"
        ? <code key={i} className="chat-inline-code">{p.value}</code>
        : p.kind === "bold" ? <strong key={i}>{p.value}</strong> : <span key={i}>{p.value}</span>)}
    </>
  );
}

export function CodeBlock({ lang, value, label }: { lang: string; value: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  const name = label ?? t("kod", "code");
  const copy = () => {
    void navigator.clipboard?.writeText(value).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
    }).catch(() => undefined);
  };
  return (
    <div className="chat-code">
      <div className="chat-code-head">
        <span className="mono">{lang || name}</span>
        <button type="button" className="chat-code-copy" onClick={copy} aria-label={t("Kodu kopyala", "Copy code")}>
          <Icon as={copied ? Check : Copy} size={13} />{copied ? t("Kopyalandı", "Copied") : t("Kopyala", "Copy")}
        </button>
      </div>
      <pre aria-label={lang ? `${name}: ${lang}` : name}><code>{value}</code></pre>
    </div>
  );
}

export function RichText({ text, codeLabel }: { text: string; codeLabel?: string }) {
  const blocks = useMemo(() => splitCodeBlocks(text), [text]);
  return (
    <>
      {blocks.map((b, i) => b.kind === "code"
        ? <CodeBlock key={i} lang={b.lang} value={b.value} label={codeLabel} />
        : parseBlocks(b.value).map((blk, j) => {
          const k = `${i}-${j}`;
          if (blk.kind === "h") return <p key={k} className="chat-h" data-level={blk.level}><Rich text={blk.text} /></p>;
          if (blk.kind === "ul") return <ul key={k} className="chat-list-ul">{blk.items.map((it, n) => <li key={n}><Rich text={it} /></li>)}</ul>;
          if (blk.kind === "ol") return <ol key={k} className="chat-list-ol" start={blk.start}>{blk.items.map((it, n) => <li key={n}><Rich text={it} /></li>)}</ol>;
          if (blk.kind === "quote") return <blockquote key={k} className="chat-quote"><Rich text={blk.text} /></blockquote>;
          return <p key={k} className="chat-text"><Rich text={blk.text} /></p>;
        }))}
    </>
  );
}
