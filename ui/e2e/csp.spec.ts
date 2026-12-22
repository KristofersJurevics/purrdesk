// Üretim paketi gerçek CSP ile: tauri.localhost kökeninden, Tauri'nin yaptığı gibi satır içi <style>'a nonce ekleyerek sunulur.
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { extname, join, resolve } from "node:path";
import { expect, test } from "@playwright/test";
import { MOCK_PORT, MOCK_TOKEN } from "../playwright.config";

const ORIGIN = "http://tauri.localhost";
const TYPES: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png" };
let dist = "";

// Sayfa page.route ile sunulduğu için tarayıcı onu "yerel ağ" saymaz ve 127.0.0.1 soketini izne bağlar; uygulamada bu yok.
test.use({ launchOptions: { args: ["--disable-features=LocalNetworkAccessChecks,LocalNetworkAccessChecksWebSockets"] } });

test.beforeAll(() => {
  test.setTimeout(180_000);
  dist = mkdtempSync(join(tmpdir(), "masa-csp-"));
  const r = spawnSync(process.execPath, [resolve("node_modules/vite/bin/vite.js"), "build", "--outDir", dist, "--emptyOutDir", "--logLevel", "error"], { encoding: "utf8" });
  expect(r.status, r.stderr).toBe(0);
});
test.afterAll(() => { if (dist) rmSync(dist, { recursive: true, force: true }); });

test("üretim paketinde CSP ihlali yok; WebGL kaybolunca terminal okunur kalır", async ({ page }) => {
  const conf = JSON.parse(readFileSync(resolve("../shell/src-tauri/tauri.conf.json"), "utf8")) as { app: { security: { csp: string } } };
  await page.route(`${ORIGIN}/**`, async (route) => {
    const path = new URL(route.request().url()).pathname;
    const file = join(dist, path === "/" ? "index.html" : path);
    if (!existsSync(file)) return route.fulfill({ status: 404 });
    let body: Buffer | string = readFileSync(file);
    let csp = conf.app.security.csp;
    if (extname(file) === ".html" && String(body).includes("<style")) {
      body = String(body).replaceAll("<style", '<style nonce="123"');
      csp = csp.replace("style-src", "style-src 'nonce-123'");
    }
    return route.fulfill({ body, headers: { "content-type": TYPES[extname(file)] ?? "application/octet-stream", "content-security-policy": csp } });
  });
  await page.addInitScript(() => {
    for (const k of ["masa.ilk_acilis_goruldu", "masa.tur_goruldu"]) localStorage.setItem(k, "1");
    localStorage.setItem("masa.tanisma_durum", "reddedildi");
    const w = window as unknown as { __csp: string[] };
    w.__csp = [];
    document.addEventListener("securitypolicyviolation", (e) => w.__csp.push(`${e.violatedDirective} ${e.blockedURI} ${e.sourceFile}`));
  });
  await page.goto(`${ORIGIN}/?port=${MOCK_PORT}&token=${MOCK_TOKEN}#/terminaller`);
  const xterm = page.locator(".xterm-box:not([hidden]) .xterm");
  await expect(xterm).toBeVisible();
  await expect(xterm.locator("canvas").first()).toBeAttached();
  await xterm.evaluate((el) => {
    for (const c of el.querySelectorAll("canvas")) c.getContext("webgl2")?.getExtension("WEBGL_lose_context")?.loseContext();
  });
  const rows = xterm.locator(".xterm-rows");
  await expect(rows).toContainText("Türkçe: çğıöşü ÇĞİÖŞÜ", { timeout: 15_000 });
  const look = await rows.evaluate((el) => {
    const mono = getComputedStyle(document.documentElement).getPropertyValue("--font-mono").trim();
    const cs = getComputedStyle(el);
    const probe = document.createElement("span");
    probe.style.fontFamily = mono;
    document.body.append(probe);
    const want = getComputedStyle(probe).fontFamily;
    probe.remove();
    const colors = new Set([...el.querySelectorAll("span")].map((s) => getComputedStyle(s).color));
    return { font: cs.fontFamily, want, space: getComputedStyle(el.querySelector("span")!).whiteSpace, colors: colors.size };
  });
  expect(look.font).toBe(look.want);
  expect(look.space).toBe("pre");
  expect(look.colors).toBeGreaterThan(1);
  expect(await page.evaluate(() => (window as unknown as { __csp: string[] }).__csp)).toEqual([]);
  await page.screenshot({ path: `${process.env.MASA_SHOTS ?? "e2e/__screenshots__"}/csp-webgl-kaybi.png` });
});
