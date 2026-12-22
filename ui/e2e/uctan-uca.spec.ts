// Uçtan uca: gerçek daemon, gerçek git deposu, gerçek PTY ve sahte bir ajan (sahte_ajan.py). Tek kullanıcı yolculuğu:
// worktree aç → ajanla çalış → commit → ana daldan al → birleştir → sil; ayrıca bitmiş terminali sürdürme ve sohbet görünümü.
import { spawn, spawnSync } from "node:child_process";
import type { ChildProcess } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { DAEMON_RUN, skipFirstSetup } from "./daemonRun";
import { freePort } from "./freePort";

const pyCandidates = [process.env.MASA_PYTHON ?? "", resolve("../.venv/Scripts/python.exe"), resolve("../../../../.venv/Scripts/python.exe")];
const PYTHON = pyCandidates.find((p) => p && existsSync(p)) ?? "python";
const BRANCH = "ozellik/arama";

let proc: ChildProcess | null = null;
let root = "";
let repo = "";
let info: { port: number; token: string } = { port: 0, token: "" };
const problems: string[] = [];

const git = (cwd: string, ...args: string[]) => {
  const r = spawnSync("git", ["-c", "user.name=Sınama", "-c", "user.email=sinama@ornek.invalid", "-C", cwd, ...args], { encoding: "utf8" });
  if (r.status !== 0) throw new Error(`git ${args.join(" ")}: ${r.stderr}`);
  return r.stdout.trim();
};
const worktree = () => {
  const m = /worktree (.+)\r?\n(?:HEAD .+\r?\n)?branch refs\/heads\/ozellik\/arama/.exec(git(repo, "worktree", "list", "--porcelain"));
  return m ? m[1] : "";
};
const screenText = (page: Page) => page.evaluate(() => {
  const id = document.querySelector<HTMLElement>(".xterm-box:not([hidden])")?.dataset.term;
  const reg = (window as unknown as { __masaTerms?: Map<string, { buffer: { active: { length: number; getLine(i: number): { translateToString(trim: boolean): string } | undefined } } }> }).__masaTerms;
  const b = id ? reg?.get(id)?.buffer.active : undefined;
  return b ? Array.from({ length: b.length }, (_, i) => b.getLine(i)?.translateToString(true) ?? "").join("\n").trim() : "";
});
const focusTerm = (page: Page) => page.locator(".xterm-box:not([hidden]) .xterm-host").click({ position: { x: 40, y: 40 } });

async function start(): Promise<void> {
  const port = await freePort();
  const json = join(root, "data", "runtime", "daemon.json");
  rmSync(json, { force: true });
  proc = spawn(PYTHON, [...DAEMON_RUN, "--root", root, "--port", String(port)], {
    cwd: resolve("../daemon/src"), stdio: "ignore",
    env: { ...process.env, USERPROFILE: join(root, "ev"), HOME: join(root, "ev"), CODEX_HOME: join(root, "ev", ".codex"), SINAMA_DAEMON_JSON: json },
  });
  const deadline = Date.now() + 30_000;
  while (!existsSync(json)) {
    if (proc.exitCode !== null) throw new Error(`daemon çıktı (kod ${proc.exitCode})`);
    if (Date.now() > deadline) throw new Error("daemon hazır olmadı");
    await new Promise((r) => setTimeout(r, 100));
  }
  info = JSON.parse(readFileSync(json, "utf8"));
}
const stop = () => { if (proc?.pid) spawnSync("taskkill", ["/F", "/T", "/PID", String(proc.pid)]); };

test.use({ viewport: { width: 1440, height: 900 } });
test.describe.configure({ mode: "serial" });

test.beforeAll(async () => {
  root = mkdtempSync(join(tmpdir(), "purrdesk-uctan-"));
  repo = join(root, "code", "alfa");
  const card = join(root, "vault", "projeler", "Alfa");
  for (const d of [repo, card, join(root, "ev"), join(root, "vault", "00-ozet")]) mkdirSync(d, { recursive: true });
  writeFileSync(join(root, "vault", "AGENTS.md"), "# AGENTS.md\n");
  writeFileSync(join(root, "vault", "inbox.md"), "# Inbox\n");
  writeFileSync(join(card, "Alfa.md"), `---\ntype: proje\ndurum: aktif\nid: alfa\nklasör: ${repo}\nsensitivity: E0\n---\n# Alfa\n`);
  writeFileSync(join(root, "ev", ".gitconfig"), "[user]\n\tname = Sınama\n\temail = sinama@ornek.invalid\n[core]\n\tautocrlf = false\n");
  git(repo, "init", "-q", "-b", "main");
  writeFileSync(join(repo, "okuma.txt"), "bir\niki\nüç\n");
  git(repo, "add", ".");
  git(repo, "commit", "-qm", "ilk");
  const arg = (s: string) => JSON.stringify(s);
  const agent = `command = ${arg(PYTHON)}\nargs = [${arg(resolve("e2e/sahte_ajan.py"))}]\n`;
  writeFileSync(join(root, "masa.toml"), '[paths]\nvault_root = "vault"\ncode_root = "code"\ndata_dir = "data"\n'
    + `[profiles.pwsh]\ncommand = "pwsh"\nargs = ["-NoLogo", "-NoProfile"]\n[profiles.claude]\n${agent}[profiles.claude-surdur]\n${agent}`);
  await start();
});
test.afterAll(() => {
  stop();
  try { rmSync(root, { recursive: true, force: true }); } catch { /* daemon dosyayı bırakınca silinir */ }
});
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error") problems.push(`console: ${m.text()}`); });
  await skipFirstSetup(page);
});
test.afterEach(async ({ page }, testInfo) => {
  if (testInfo.status !== testInfo.expectedStatus) {
    console.log("EKRAN:", (await page.locator("body").innerText().catch(() => "?")).slice(0, 3000));
    console.log("TERMİNAL:", (await screenText(page).catch(() => "?")).slice(-1500));
  }
  if (problems.length) console.log("SORUNLAR:", problems.splice(0).join("\n"));
});
const open = (page: Page, hash: string) => page.goto(`/?port=${info.port}&token=${info.token}${hash}`);
const inWorktree = (page: Page) => page.getByRole("button", { name: `${BRANCH} değişikliklerini göster` });

test("worktree açılır, ajan orada çalışır, Shift+Enter yeni satırdır", async ({ page }) => {
  test.setTimeout(120_000);
  await open(page, "#/proje/alfa");
  await page.getByRole("button", { name: "Yeni worktree" }).click();
  await page.getByLabel("Yeni dalın adı").fill(BRANCH);
  await page.getByRole("dialog").getByRole("button", { name: "Oluştur" }).click();
  const tools = page.getByRole("group", { name: `${BRANCH} içinde açılacak araç` });
  await tools.getByRole("button", { name: /Claude/ }).first().click({ timeout: 60_000 });
  await expect.poll(() => screenText(page), { timeout: 30_000 }).toContain("HAZIR");
  expect(existsSync(join(worktree(), "okuma.txt"))).toBe(true);
  await focusTerm(page);
  await page.keyboard.type("birinci satır");
  await page.keyboard.press("Shift+Enter");
  await expect.poll(() => screenText(page)).toContain("YENISATIR");
  await page.keyboard.type("ğüşiöç");
  await page.keyboard.press("Enter");
  await expect.poll(() => screenText(page), { timeout: 15_000 }).toContain("YANIT 'birinci sat\\u0131r\\n\\u011f\\xfc\\u015fi\\xf6\\xe7'");
});

test("terminalden değişiklikler: diff, commit, ana daldan alma, birleştirme, silme", async ({ page }) => {
  test.setTimeout(180_000);
  const wt = worktree();
  writeFileSync(join(wt, "okuma.txt"), "bir\nIKI\nüç\n");
  writeFileSync(join(wt, "yeni dosya ğ.txt"), "yeni\n");
  await open(page, "#/terminaller");
  await expect.poll(() => screenText(page), { timeout: 30_000 }).toContain("HAZIR");
  await page.getByRole("button", { name: "Değişiklikler", exact: true }).click();
  const dlg = page.getByRole("dialog");
  await expect(dlg.getByRole("option")).toHaveCount(2);
  await dlg.getByRole("option", { name: /okuma\.txt/ }).click();
  await expect(dlg.locator('.wtd-line[data-kind="add"]')).toContainText("IKI");
  await dlg.getByLabel("Commit mesajı").fill("Arama: iki büyük yazıldı");
  await dlg.getByRole("button", { name: "2 dosyayı commit'le" }).click();
  await expect(dlg.getByText(`2 dosya ${BRANCH} dalına commit'lendi`)).toBeVisible({ timeout: 30_000 });
  expect(git(wt, "log", "-1", "--format=%s")).toBe("Arama: iki büyük yazıldı");
  expect(git(wt, "status", "--porcelain")).toBe("");

  // Ana dal ilerler: yenilikler tek düğmeyle worktree'ye gelir.
  writeFileSync(join(repo, "ana.txt"), "ana\n");
  git(repo, "add", ".");
  git(repo, "commit", "-qm", "ana daldaki iş");
  await dlg.getByRole("button", { name: "Yenile", exact: true }).click();
  await dlg.getByRole("button", { name: "main dalındaki yenilikleri al" }).click({ timeout: 30_000 });
  await dlg.getByRole("button", { name: "Al", exact: true }).click();
  await expect(dlg.getByText("main dalından 1 commit bu dala alındı.")).toBeVisible({ timeout: 30_000 });
  expect(existsSync(join(wt, "ana.txt"))).toBe(true);

  await dlg.getByRole("button", { name: "main dalına birleştir" }).click({ timeout: 30_000 });
  await dlg.getByRole("button", { name: "Birleştir", exact: true }).click();
  await expect(dlg.getByText(/commit main dalına birleştirildi/)).toBeVisible({ timeout: 30_000 });
  expect(readFileSync(join(repo, "okuma.txt"), "utf8")).toContain("IKI");
  expect(git(repo, "status", "--porcelain")).toBe("");
});

test("ajan çıkınca oturum aynı bölmede sürer; ajansız worktree listeden silinir", async ({ page }) => {
  test.setTimeout(180_000);
  await open(page, "#/terminaller");
  await expect.poll(() => screenText(page), { timeout: 30_000 }).toContain("HAZIR");
  const sid = /HAZIR ([0-9a-f-]{36})/.exec(await screenText(page))![1];
  await focusTerm(page);
  await page.keyboard.type("/exit");
  await page.keyboard.press("Enter");
  const strip = page.locator(".xterm-box:not([hidden]) .term-note");
  await expect(strip).toContainText("Süreç çıktı", { timeout: 15_000 });
  await strip.getByRole("button", { name: "Oturumu sürdür" }).click();
  await expect.poll(() => screenText(page), { timeout: 30_000 }).toContain(`SURDU ${sid}`);
  await expect(page.getByRole("tablist", { name: "Açık terminaller" }).getByRole("tab")).toHaveCount(1);
  await expect(page.locator(".term-path")).toContainText("arama"); // kendi worktree'sinde sürer
  await focusTerm(page);
  await page.keyboard.type("/exit");
  await page.keyboard.press("Enter");
  await expect(strip).toContainText("Süreç çıktı", { timeout: 15_000 });
  await page.keyboard.press("Control+Shift+W");
  await open(page, "#/proje/alfa");
  await expect(inWorktree(page)).toBeVisible({ timeout: 30_000 });
  const wt = worktree();
  await page.getByRole("button", { name: `${BRANCH} worktree'sini sil` }).click({ timeout: 30_000 });
  await page.getByRole("dialog").getByRole("button", { name: "Sil", exact: true }).click();
  await expect(inWorktree(page)).toHaveCount(0, { timeout: 30_000 });
  expect(existsSync(wt)).toBe(false);
});

test("sohbet görünümü: istem gider, yanıt baloncuk olur, meşgulken yazılan sıraya girer; daemon yeniden başlayınca oturum geri gelir", async ({ page }) => {
  test.setTimeout(240_000);
  await open(page, "#/proje/alfa");
  await page.getByRole("button", { name: "main için terminal aç" }).click({ timeout: 30_000 });
  await page.getByRole("group", { name: "main içinde açılacak araç" }).getByRole("button", { name: /Claude/ }).first().click();
  await expect.poll(() => screenText(page), { timeout: 30_000 }).toContain("HAZIR");
  const sid = /HAZIR ([0-9a-f-]{36})/.exec(await screenText(page))![1];
  await page.evaluate(() => { location.hash = "#/ayarlar/genel"; });
  await page.getByRole("switch", { name: /Sohbet görünümü/ }).or(page.getByRole("checkbox", { name: /Sohbet görünümü/ })).first().click();
  await page.evaluate(() => { location.hash = "#/terminaller"; });
  await expect.poll(() => screenText(page), { timeout: 30_000 }).toContain("HAZIR");
  await page.keyboard.press("Control+Shift+M");
  const chat = page.locator(".chat-pane");
  const box = chat.getByRole("combobox", { name: "İstem" });
  await box.fill("yavas ilk istem\nikinci satır");
  await box.press("Enter");
  await expect(box).toHaveValue("");
  await expect(chat.getByText("Yanıt: yavas ilk istem")).toHaveCount(0);
  await box.fill("sıradaki istem");
  await box.press("Enter");
  await expect(chat.getByText("Yanıt: yavas ilk istem")).toBeVisible({ timeout: 30_000 });
  await expect(chat.getByText("Yanıt: sıradaki istem")).toBeVisible({ timeout: 40_000 });
  const lines = readFileSync(join(root, "ev", ".claude", "projects", realpathSync.native(repo).replace(/[^A-Za-z0-9]/g, "-"), `${sid}.jsonl`), "utf8").trim().split("\n");
  expect(lines.map((l) => JSON.parse(l)).filter((r) => r.type === "user").map((r) => r.message.content)).toEqual(["yavas ilk istem\nikinci satır", "sıradaki istem"]);

  stop();
  await start();
  await open(page, "#/terminaller");
  const card = page.getByRole("button", { name: /geri yükle/ });
  await card.first().click({ timeout: 30_000 });
  await expect.poll(() => screenText(page), { timeout: 30_000 }).toContain(`SURDU ${sid}`);
});
