// Üretim CSP kapısı (`npm run build` sonunda koşar). Tauri, HTML'deki her satır içi <style>/<script> için CSP'ye nonce ya da
// hash ekler; style-src'te nonce varken tarayıcı 'unsafe-inline'ı yok sayar ve xterm'in çalışma zamanında eklediği stiller
// engellenir (WebGL'siz terminal okunmaz olur). Bu yüzden derlenen index.html'de satır içi stil/betik bulunmaz.
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

/** @param {string} html @param {{ csp?: unknown, dangerousDisableAssetCspModification?: unknown }} security @returns {string[]} */
export function cspSorunlari(html, security) {
  const out = [];
  const body = html.replace(/<!--[\s\S]*?-->/g, "");
  if (/<style[\s>]/i.test(body)) out.push("index.html: satır içi <style> var (Tauri style-src'e nonce ekler)");
  for (const [, attrs] of body.matchAll(/<script\b([^>]*)>/gi)) if (!/\ssrc\s*=/i.test(attrs)) out.push("index.html: satır içi <script> var");
  if (/<[^>]+\s(?:on\w+)\s*=/i.test(body)) out.push("index.html: satır içi olay işleyicisi var");
  if (/\s(?:src|href)\s*=\s*["']?(?:https?:)?\/\//i.test(body)) out.push("index.html: uzak kaynak var");
  const csp = typeof security.csp === "string" ? security.csp : "";
  const dir = Object.fromEntries(csp.split(";").map((d) => d.trim().split(/\s+/)).filter((p) => p[0]).map(([k, ...v]) => [k, v]));
  if ((dir["script-src"] ?? []).join(" ") !== "'self'") out.push("CSP: script-src yalnız 'self' olmalı");
  const style = (dir["style-src"] ?? []).join(" ");
  if (style !== "'self' 'unsafe-inline'") out.push(`CSP: style-src "'self' 'unsafe-inline'" olmalı (xterm), bulunan: ${style || "yok"}`);
  if (security.dangerousDisableAssetCspModification) out.push("CSP: dangerousDisableAssetCspModification kapalı kalmalı");
  return out;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const conf = JSON.parse(readFileSync(new URL("../../shell/src-tauri/tauri.conf.json", import.meta.url), "utf8"));
  const sorunlar = cspSorunlari(readFileSync(new URL("../dist/index.html", import.meta.url), "utf8"), conf.app.security);
  if (sorunlar.length) {
    console.error(`CSP kapısı:\n- ${sorunlar.join("\n- ")}`);
    process.exit(1);
  }
  console.log("CSP kapısı: temiz");
}
