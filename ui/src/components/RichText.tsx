// v4: ajan mesajları için ortak biçimli metin (sohbet görünümü ve Sohbet Geçmişi). Kod çitleri dil başlığı ve
// Kopyala düğmesiyle; geri kalanı küçük güvenli Markdown okuyucusundan (terminal/chatMarkdown) geçer. HTML yorumlanmaz.
import { memo, useMemo, useState } from "react";
import { Check, Copy } from "lucide-react";
import { Icon } from "./ui";
import { splitCodeBlocks } from "../lib/sohbet";
import { copyText } from "../lib/buildInfo";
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
  const [copied, setCopied] = useState<"" | "ok" | "fail">("");
  const name = label ?? t("kod", "code");
  // Clipboard API reddederse (odak/izin) gizli textarea yedeği denenir; ikisi de olmazsa kullanıcıya söylenir.
  const copy = () => {
    void copyText(value).then((ok) => {
      setCopied(ok ? "ok" : "fail");
      setTimeout(() => setCopied(""), 1400);
    });
  };
  return (
    <div className="chat-code">
      <div className="chat-code-head">
        <span className="mono">{lang || name}</span>
        <button type="button" className="chat-code-copy" onClick={copy} aria-label={t("Kodu kopyala", "Copy code")}>
          <Icon as={copied === "ok" ? Check : Copy} size={13} />{copied === "ok" ? t("Kopyalandı", "Copied") : copied === "fail" ? t("Kopyalanamadı", "Copy failed") : t("Kopyala", "Copy")}
        </button>
      </div>
      <pre aria-label={lang ? `${name}: ${lang}` : name}><code>{value}</code></pre>
    </div>
  );
}

export const RichText = memo(function RichText({ text, codeLabel }: { text: string; codeLabel?: string }) {
  const blocks = useMemo(() => splitCodeBlocks(text).map((b) => (
    b.kind === "code" ? b : { ...b, parsed: parseBlocks(b.value) }
  )), [text]);
  return (
    <>
      {blocks.map((b, i) => b.kind === "code"
        ? <CodeBlock key={i} lang={b.lang} value={b.value} label={codeLabel} />
        : b.parsed.map((blk, j) => {
          const k = `${i}-${j}`;
          if (blk.kind === "h") return <p key={k} className="chat-h" data-level={blk.level}><Rich text={blk.text} /></p>;
          if (blk.kind === "ul") return <ul key={k} className="chat-list-ul">{blk.items.map((it, n) => <li key={n}><Rich text={it} /></li>)}</ul>;
          if (blk.kind === "ol") return <ol key={k} className="chat-list-ol" start={blk.start}>{blk.items.map((it, n) => <li key={n}><Rich text={it} /></li>)}</ol>;
          if (blk.kind === "quote") return <blockquote key={k} className="chat-quote"><Rich text={blk.text} /></blockquote>;
          return <p key={k} className="chat-text"><Rich text={blk.text} /></p>;
        }))}
    </>
  );
});
