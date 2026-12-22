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

async function mock(page: Page) {
  await page.routeWebSocket(/\/ws\/control$/, (ws) => {
    ws.onMessage((raw) => {
      const req = JSON.parse(String(raw));
      const reply = (data: unknown) => ws.send(JSON.stringify({ v: 1, id: req.id, ok: true, data }));
      switch (req.cmd) {
        case "hello": return reply({ protocol_version: 1, daemon_version: "0.7.0" });
        case "snapshot": return reply({
          projects: [{ id: "masa", name: "Masa", folder: "C:\\code\\masa", workers: [] }], terminals: [], agents: [], attention: [],
          limit: null, settings: {}, accounts: [], tasks: [], profiles: [{ name: "claude", label: "Claude Code", first_prompt: true }],
        });
        case "project.get": return reply({ project: { id: "masa", name: "Masa", workers: [] }, handoff: {}, decisions: [],
          git: { branch: "master", detached: false, ahead: 0, behind: 0, changed: 0, worktrees: [] } });
        case "worktree.list": return reply({ project_id: "masa", available: true, items, truncated: false });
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
