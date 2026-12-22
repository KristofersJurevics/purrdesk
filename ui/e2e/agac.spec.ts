// Worktree değişiklik görüntüleyicisi: gerçek tarayıcıda yerleşim, klavye ve metnin HTML sayılmaması.
import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { MOCK_PORT, MOCK_TOKEN } from "../playwright.config";

const SHOTS = process.env.MASA_SHOTS ?? "e2e/__screenshots__";
const shot = async (page: Page, name: string) => {
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${SHOTS}/${name}.png` });
};
const now = Date.now();
const wt = (id: string, over: Record<string, unknown> = {}) => ({
  id, path: `C:\\code\\masa\\.claude\\worktrees\\${id}`, branch: `özellik/${id}`, detached: false, is_main: false,
  missing: false, prunable: false, locked: false, lock_reason: null, changed: 3,
  commit: { hash: "abc1234", subject: "Uzun bir commit başlığı burada", ts: now - 3_600_000 }, merged: false, terminals: [],
  removable: false, blocked_reason: "Değişiklik var (3)", ...over,
});
const items = [wt("main", { path: "C:\\code\\masa", branch: "master", is_main: true, changed: 0 }), wt("oturum-yenileme")];
const files = [
  { path: "daemon/src/masa_daemon/çok/uzun/bir/klasör/oturum_yenileme.py", status: "M", additions: 12, deletions: 4, binary: false },
  { path: "resim.png", status: "A", additions: null, deletions: null, binary: true },
  ...Array.from({ length: 60 }, (_, i) => ({ path: `src/dosya${i}.ts`, status: "?", additions: null, deletions: null, binary: false })),
];
const diff = "@@ -10,3 +10,4 @@ def yenile():\n     a = 1\n-    return eski\n+    # <b>kalın değil</b>\n+    return yeni\n     b = 2\n"
  + "@@ -90,40 +91,40 @@\n" + Array.from({ length: 40 }, (_, i) => `     satir_${i} = "${"x".repeat(i * 4)}"\n`).join("");

const term = (id: string, over: Record<string, unknown> = {}) => ({
  id, launch_id: `l-${id}`, project_id: "masa", profile: "claude", title: "Claude · Masa", cwd: "C:\\code\\masa", status: "running",
  started_at: now, last_activity_at: now, account_id: null, account_label: null, worktree_id: null, limit_reached: false, ...over,
});

async function mock(page: Page, terminals: unknown[] = [], list: unknown[] = items) {
  await page.routeWebSocket(/\/ws\/control$/, (ws) => {
    ws.onMessage((raw) => {
      const req = JSON.parse(String(raw));
      const reply = (data: unknown) => ws.send(JSON.stringify({ v: 1, id: req.id, ok: true, data }));
      switch (req.cmd) {
        case "hello": return reply({ protocol_version: 1, daemon_version: "0.7.0" });
        case "snapshot": return reply({
          projects: [{ id: "masa", name: "Masa", folder: "C:\\code\\masa", workers: [] }], terminals, agents: [], attention: [],
          limit: null, settings: {}, accounts: [], tasks: [], profiles: [{ name: "claude", label: "Claude Code", first_prompt: true }],
        });
        case "project.get": return reply({ project: { id: "masa", name: "Masa", workers: [] }, handoff: {}, decisions: [],
          git: { branch: "master", detached: false, ahead: 0, behind: 0, changed: 0, worktrees: [{ id: "oturum-yenileme", path: "C:\\wt", branch: "özellik/oturum-yenileme-uzun-dal" }] } });
        case "worktree.branches": return reply({ project_id: "masa", branches: ["master", "gelistirme"], default: "master" });
        case "worktree.list": return reply({ project_id: "masa", available: true, items: list, truncated: false });
        case "worktree.prune": return reply({ removed: 1, kept: [{ worktree_id: "eski-2", branch: "eski-2", reason: "unreachable" }] });
        case "worktree.overview": return reply({ project_id: "masa", available: true, base_branch: "master", items: [{ info: items[1], ahead: 2, behind: 1 }] });
        case "worktree.files": return reply({ project_id: "masa", worktree_id: req.data.worktree_id, scope: req.data.scope, files, truncated: false });
        case "worktree.diff": return reply({ path: req.data.path, scope: req.data.scope, diff, truncated: false, binary: req.data.path.endsWith(".png") });
        default: return reply({ items: [] });
      }
    });
  });
}

for (const [w, h] of [[1440, 900], [960, 640]] as const) {
  test(`değişiklikler ${w}x${h}: taşma yok, klavye ve kopya`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await mock(page);
    await page.goto(`/?port=${MOCK_PORT}&token=${MOCK_TOKEN}#/proje/masa`);
    const changes = page.getByRole("button", { name: "özellik/oturum-yenileme değişikliklerini göster" });
    await expect(changes).toBeVisible();
    await shot(page, `agac-liste-${w}`);
    await changes.click();
    const dlg = page.getByRole("dialog");
    await expect(dlg.getByText("# <b>kalın değil</b>")).toBeVisible();
    await expect(dlg.locator("b")).toHaveCount(0);
    await expect(dlg.getByText("master dalına göre 2 önde, 1 geride")).toBeVisible();
    await shot(page, `agac-diff-${w}`);
    const box = (await dlg.boundingBox())!;
    expect(box.x).toBeGreaterThanOrEqual(0);
    expect(box.y + box.height).toBeLessThanOrEqual(h);
    const pane = (await dlg.getByRole("region").boundingBox())!;
    expect(pane.y + pane.height).toBeLessThanOrEqual(box.y + box.height + 1);
    await dlg.getByRole("option").first().focus();
    await page.keyboard.press("ArrowDown");
    await expect(dlg.getByText("İkili dosya: metin farkı yok.")).toBeVisible();
    await page.keyboard.press("End");
    await expect(dlg.getByRole("option").last()).toBeInViewport();
    await page.keyboard.press("Escape");
    await expect(dlg).toHaveCount(0);
  });
}

test("yeni worktree formu ve araç seçimi dar yan sütunda taşmaz", async ({ page }) => {
  await mock(page);
  await page.goto(`/?port=${MOCK_PORT}&token=${MOCK_TOKEN}#/proje/masa`);
  await page.getByRole("button", { name: "özellik/oturum-yenileme için terminal aç" }).click();
  const menu = page.getByRole("group", { name: "özellik/oturum-yenileme içinde açılacak araç" });
  await expect(menu.getByRole("button", { name: "Claude" })).toBeVisible();
  const sec = (await page.getByRole("group", { name: "Worktree'ler" }).boundingBox())!;
  for (const b of [...await menu.getByRole("button").all(), page.getByRole("button", { name: "Yeni worktree" })]) {
    const r = (await b.boundingBox())!;
    expect(r.x + r.width).toBeLessThanOrEqual(sec.x + sec.width + 1);
  }
  await menu.scrollIntoViewIfNeeded();
  await shot(page, "agac-arac");
  await page.getByRole("button", { name: "Yeni worktree" }).click();
  await expect(page.getByLabel("Yeni dalın adı")).toBeFocused();
  await expect(page.getByLabel("Şu daldan başla")).toContainText("gelistirme");
  await shot(page, "agac-yeni");
});

test("aynı projenin iki sekmesi dal rozetiyle ayrılır", async ({ page }) => {
  await mock(page, [term("t1"), term("t2", { worktree_id: "oturum-yenileme" })]);
  await page.goto(`/?port=${MOCK_PORT}&token=${MOCK_TOKEN}#/terminaller`);
  const badge = page.locator(".tab-branch");
  await expect(badge).toHaveCount(1);
  await expect(badge).toContainText("özellik/oturum-yenileme-uzun-dal");
  await shot(page, "agac-sekme");
});

test("eksik kayıtlar onayla temizlenir, korunanın nedeni görünür", async ({ page }) => {
  const gone = { missing: true, prunable: true, changed: null };
  await mock(page, [], [items[0], wt("eski-1", gone), wt("eski-2", gone)]);
  await page.goto(`/?port=${MOCK_PORT}&token=${MOCK_TOKEN}#/proje/masa`);
  await page.getByRole("button", { name: "Eksik kayıtları temizle (2)" }).click();
  const dialog = page.getByRole("dialog");
  await shot(page, "agac-temizle");
  await dialog.getByRole("button", { name: "Kayıtları temizle" }).click();
  await expect(dialog.getByRole("status")).toHaveText("1 kayıt temizlendi.");
  await expect(dialog.getByRole("listitem")).toContainText("hiçbir dalda olmayan commit");
});

test("terminalden değişiklikler: commit formu ve inceleme notu küçük pencerede diff'i ezmez", async ({ page }) => {
  await page.setViewportSize({ width: 960, height: 640 });
  await mock(page, [term("t2", { worktree_id: "oturum-yenileme" })]);
  await page.goto(`/?port=${MOCK_PORT}&token=${MOCK_TOKEN}#/terminaller`);
  await page.getByRole("button", { name: "Değişiklikler", exact: true }).click();
  const dlg = page.getByRole("dialog");
  await expect(dlg.getByText("    return yeni")).toBeVisible();
  await expect(dlg.getByRole("button", { name: "62 dosyayı commit'le" })).toBeDisabled();
  await dlg.getByLabel("Commit mesajı").fill("Oturum yenileme");
  await expect(dlg.getByRole("button", { name: "62 dosyayı commit'le" })).toBeEnabled();
  await dlg.locator('.wtd-line[data-kind="add"] .wtd-no').nth(1).click();
  await expect(dlg.getByLabel("Ajana not")).toBeFocused();
  await page.keyboard.type("bu satır neden var?");
  await page.keyboard.press("Enter");
  await expect(dlg.getByRole("listitem")).toContainText("bu satır neden var?");
  await expect(dlg.getByRole("button", { name: "Notları kopyala" })).toBeVisible();
  await shot(page, "agac-not");
  const box = (await dlg.boundingBox())!;
  const pane = (await dlg.getByRole("region").boundingBox())!;
  expect(pane.height).toBeGreaterThan(100);
  expect(pane.y + pane.height).toBeLessThanOrEqual(box.y + box.height + 1);
});
