// F3-1: toplayıcı panelleri. Daemon Günlük Bakış kartını panelden besler (snapshot daily_brief) ve eskisi gibi görünür; kayıtsız panel genel kartla gelir (Ö14, Ö15).
import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { MOCK_PORT, MOCK_TOKEN } from "../playwright.config";

const open = (page: Page) => page.goto(`/?port=${MOCK_PORT}&token=${MOCK_TOKEN}#/`);
const now = Date.now();

const BRIEF = {
  generated_at: new Date(now).toISOString(),
  expires_at: new Date(now + 45 * 60000).toISOString(),
  news: [{ title: "Panelden gelen haber", source: "Kaynak", url: "https://example.org/a", published_at: new Date(now).toISOString() }],
  markets: ["a", "b", "c", "d"].map((k) => ({ key: k, label: `Piyasa ${k}`, value: 10, change_pct: 1, as_of: new Date(now).toISOString(), stale: false })),
};
const panel = (name: string, extra: Record<string, unknown>) => ({
  name, title: name, privacy: "E0", interval_s: 60, stale_after_s: 120, stale: false, generated_at: now, ...extra,
});

async function mockPanels(page: Page, panels: unknown[], dailyBrief: unknown = null) {
  await page.unrouteAll({ behavior: "ignoreErrors" });
  await page.routeWebSocket(/\/ws\/control$/, (ws) => {
    ws.onMessage((raw) => {
      const req = JSON.parse(String(raw));
      const reply = (data: unknown) => ws.send(JSON.stringify({ v: 1, id: req.id, ok: true, data }));
      if (req.cmd === "hello") reply({ protocol_version: 1, daemon_version: "0.1.0-f3-1" });
      else if (req.cmd === "snapshot") {
        reply({ projects: [], terminals: [], agents: [], tasks: [], attention: [], limit: null, settings: {}, daily_brief: dailyBrief, panels });
      } else reply({});
    });
  });
}

test.use({ viewport: { width: 1440, height: 900 } });

test("F3-1: gunluk-bakis verisi ana ekranda kart açmaz; ikinci kart çıkmaz", async ({ page }) => {
  // v3 (0711f32) Paneller sayfası ve veri kartları kalktı; ana ekran odaklı özet (Proje kartları, Özet) kalır.
  await mockPanels(page, [panel("gunluk-bakis", { title: "Günlük bakış", data: BRIEF })], BRIEF);
  await open(page);
  await expect(page.getByRole("heading", { name: "Ana ekran", level: 1 })).toBeVisible();
  await expect(page.getByRole("region", { name: "Özet" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Günlük bakış" })).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Veri panelleri" })).toHaveCount(0);
  await expect(page.getByText("Panelden gelen haber")).toHaveCount(0);
  await expect(page.getByText("Piyasa a")).toHaveCount(0);
});

test("F3-1: kayıtlı genel panel verisi DOM'a basılmaz; bozuk/bayat veri sayfayı etkilemez; HTML/XSS basılmaz", async ({ page }) => {
  await mockPanels(page, [
    panel("taze", { data: { sicaklik: 21, ad: "<img src=x onerror=window.__xss=1>" } }),
    panel("bayat", { stale: true, last_error: "ağ yok", data: { x: 1 } }),
    panel("bozuk", { problem: "dosya okunamadı", data: null }),
    panel("bos", { generated_at: null, data: null }),
  ]);
  await page.goto(`/?port=${MOCK_PORT}&token=${MOCK_TOKEN}#/paneller`); // v3: eski adres ana ekrana düşer
  await expect(page.getByRole("heading", { name: "Ana ekran", level: 1 })).toBeVisible();
  await expect(page.getByRole("region", { name: "Proje kartları" })).toBeVisible();
  for (const id of ["taze", "bayat", "bozuk", "bos"]) await expect(page.getByTestId(`data-panel-${id}`)).toHaveCount(0);
  await expect(page.getByText("21", { exact: true })).toHaveCount(0);
  await expect(page.getByText("Son deneme: ağ yok")).toHaveCount(0);
  await expect(page.locator('img[src="x"]')).toHaveCount(0);
  expect(await page.evaluate(() => (window as unknown as { __xss?: number }).__xss)).toBeUndefined();
});
