// Üretim CSP'si xterm'in çalışma zamanı stillerine izin vermeli: satır içi <style> Tauri'ye nonce ekletir ve izni düşürür.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
// @ts-expect-error tip bildirimi olmayan derleme betiği
import { cspSorunlari } from "../../scripts/csp-kapisi.mjs";

const read = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");
const conf = JSON.parse(read("../../../shell/src-tauri/tauri.conf.json")) as { app: { security: { csp: string } } };
const CSP = "script-src 'self'; style-src 'self' 'unsafe-inline'";
const check = (html: string, sec: object = { csp: CSP }) => cspSorunlari(html, sec) as string[];

describe("üretim CSP kapısı", () => {
  it("depodaki index.html ve tauri.conf.json temiz", () => {
    expect(check(read("../../index.html"), conf.app.security)).toEqual([]);
  });
  it("ilk boyama zemini ayrı stil dosyasında ve tema betiğinden sonra, uygulamadan önce", () => {
    const html = read("../../index.html");
    const [tema, stil, uygulama] = ["/tema.js", "/acilis.css", "/src/main.tsx"].map((x) => html.indexOf(x));
    expect(tema).toBeGreaterThan(0);
    expect(stil).toBeGreaterThan(tema);
    expect(uygulama).toBeGreaterThan(stil);
    const css = read("../../public/acilis.css");
    expect(css).toContain("#070707");
    expect(css).toContain("#f5f5f5");
  });
  it.each([
    ["satır içi stil", "<style>a{}</style>"], ["satır içi betik", "<script>1</script>"],
    ["olay işleyicisi", '<body onload="x()">'], ["uzak kaynak", '<script src="https://ornek.com/a.js"></script>'],
  ])("%s yakalanır", (_ad, html) => { expect(check(html)).toHaveLength(1); });
  it.each([
    "script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'", "script-src 'self'; style-src 'self'",
    "script-src 'self'; style-src 'self' 'unsafe-inline' 'nonce-1'",
  ])("gevşek ya da xterm'i bozan CSP yakalanır: %s", (csp) => { expect(check("", { csp })).toHaveLength(1); });
  it("Tauri'nin varlık CSP koruması kapatılamaz", () => {
    expect(check("", { csp: CSP, dangerousDisableAssetCspModification: ["style-src"] })).toHaveLength(1);
  });
});
