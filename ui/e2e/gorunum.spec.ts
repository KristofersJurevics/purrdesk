// Gerçek pencerede görülen üç kusur: sekme çizgisi, terminal durum çubuğu, oklu kaydırma çubuğu.
import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { MOCK_PORT, MOCK_TOKEN } from "../playwright.config";

const open = (page: Page, hash: string) => page.goto(`/?port=${MOCK_PORT}&token=${MOCK_TOKEN}${hash}`);

/** Seçili çizgi ile seçili sekmenin sol ve genişlik farkı (px). */
const inkDelta = (page: Page) => page.locator(".tabs").first().evaluate((list) => {
  const tab = list.querySelector('[aria-selected="true"]')!;
  const box = (tab.closest(".tab-wrap") ?? tab).getBoundingClientRect();
  const ink = list.querySelector(".tab-ink")!.getBoundingClientRect();
  return Math.max(Math.abs(ink.left - box.left), Math.abs(ink.width - box.width));
});

test("sekme çizgisi sekme genişlikleri sonradan değişince de yerinde kalır", async ({ page }) => {
  await open(page, "#/ayarlar/gorunum");
  await expect(page.locator(".tabs .tab-ink").first()).toBeAttached();
  await expect.poll(() => inkDelta(page)).toBeLessThan(1.5);
  // Yazı tipinin geç yüklenmesi gibi: liste boyutu aynı, sekmeler genişler.
  await page.addStyleTag({ content: ".tabs .tab { letter-spacing: 2px; }" });
  await expect.poll(() => inkDelta(page)).toBeLessThan(1.5);
});

test("durum çubuğunda kısa alanlar kesilmez, uzun yol baştan kısalır", async ({ page }) => {
  await page.setViewportSize({ width: 961, height: 700 });
  await open(page, "#/terminaller");
  const path = page.locator(".term-status .term-path");
  await expect(path).toBeVisible();
  await expect(path).toHaveAttribute("title", /.+/);
  await path.locator("bdi").evaluate((el) => { el.textContent = "C:\\Users\\biri\\" + "cok-uzun-klasor\\".repeat(20) + "vault"; });
  const clipped = await page.locator(".term-status > span:not(.term-path)").evaluateAll((spans) =>
    spans.filter((s) => s.scrollWidth > s.clientWidth + 1).map((s) => s.textContent));
  expect(clipped).toEqual([]);
  expect(await path.evaluate((el) => el.scrollWidth > el.clientWidth && getComputedStyle(el).direction === "rtl")).toBe(true);
  expect(await page.locator(".term-status").evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
});

test("kaydırma çubukları tek stilde: oklu standart çubuk hiçbir yerde açılmaz", async ({ page }) => {
  // scrollbar-width/color verilen öğede Chromium ::-webkit-scrollbar stilini yok sayar ve Windows'un oklu çubuğunu çizer.
  for (const hash of ["#/ayarlar/gorunum", "#/terminaller"]) {
    await open(page, hash);
    await page.locator(".side-scroll").hover();
    const bad = await page.evaluate(() => [...document.querySelectorAll("*")].filter((el) => {
      const s = getComputedStyle(el);
      return s.scrollbarWidth !== "none" && (s.scrollbarWidth !== "auto" || s.scrollbarColor !== "auto");
    }).map((el) => el.getAttribute("class") ?? el.tagName).slice(0, 5));
    expect(bad).toEqual([]);
  }
});

/** Ekran görüntüsünde satırdaki en uzun koyu çizgi: boyanan pikselleri ölçer (getBoundingClientRect yuvarlama hatasını görmez). */
async function paintedInk(page: Page, clip: { x: number; y: number; width: number; height: number }) {
  const png = (await page.screenshot({ clip })).toString("base64");
  return page.evaluate(async (b64) => {
    const img = new Image();
    img.src = `data:image/png;base64,${b64}`;
    await img.decode();
    const c = new OffscreenCanvas(img.width, img.height).getContext("2d")!;
    c.drawImage(img, 0, 0);
    const { data } = c.getImageData(0, 0, img.width, img.height);
    let best = { left: 0, width: 0 };
    for (let y = 0; y < img.height; y++) {
      let start = -1;
      for (let x = 0; x <= img.width; x++) {
        const dark = x < img.width && data[(y * img.width + x) * 4] < 90;
        if (dark && start < 0) start = x;
        if (!dark && start >= 0) { if (x - start > best.width) best = { left: start, width: x - start }; start = -1; }
      }
    }
    return best;
  }, png);
}

for (const scale of [1, 1.25, 1.5]) {
  test.describe(`ekran ölçeği ${scale}`, () => {
    test.use({ deviceScaleFactor: scale, colorScheme: "light" });
    test("sekme çizgisi seçili sekmenin tamamının altında boyanır", async ({ page }) => {
      await page.addInitScript(() => localStorage.setItem("masa.theme", "light"));
      for (const [hash, name] of [["#/ayarlar/gorunum", "Görünüm"], ["#/terminaller", ""]]) {
        await open(page, hash);
        const tab = page.locator('.tabs [aria-selected="true"]').first();
        await expect(tab).toContainText(name);
        await expect.poll(() => inkDelta(page)).toBeLessThan(1.5);
        await page.waitForTimeout(400); // çizgi kayması bitsin
        const box = await tab.evaluate((el) => { const r = (el.closest(".tab-wrap") ?? el).getBoundingClientRect(); return { x: r.x, y: r.bottom - 5, width: r.width, height: 7 }; });
        const ink = await paintedInk(page, { ...box, x: box.x - 4, width: box.width + 8 });
        expect(Math.abs(ink.width - box.width * scale), `${hash}: ${ink.width} / ${box.width * scale}`).toBeLessThanOrEqual(3);
      }
    });
  });
}

test("terminal kaydırma çubuğu ince; son sütunu örtmez, tekerlek ve sürükleme çalışır", async ({ page }) => {
  await open(page, "#/terminaller");
  const box = page.locator(".xterm-box:not([hidden])");
  await box.locator(".xterm").click();
  for (let i = 0; i < 120; i++) await page.keyboard.press("Control+j"); // sahte daemon satır başını yankılar: kaydırma geçmişi oluşur
  const slider = box.locator(".xterm-scrollable-element > .scrollbar.vertical > .slider");
  await box.locator(".xterm").hover();
  await expect.poll(async () => (await slider.boundingBox())?.y ?? 0).toBeGreaterThan(200); // dipte
  const g = await box.evaluate((el) => {
    const bar = el.querySelector(".scrollbar.vertical")!.getBoundingClientRect();
    const s = el.querySelector(".xterm-scrollable-element > .scrollbar.vertical > .slider")!;
    return { bar: bar.width, gap: bar.left - el.querySelector(".xterm-screen")!.getBoundingClientRect().right, clip: getComputedStyle(s).clipPath,
      ruler: [...el.querySelectorAll(".xterm-decoration-overview-ruler")].filter((r) => getComputedStyle(r).visibility !== "hidden").length };
  });
  expect(g.bar).toBe(10);
  expect(g.gap).toBeGreaterThanOrEqual(0);
  expect(g.clip).toContain("inset(");
  expect(g.ruler).toBe(0); // genişlik ayarının getirdiği cetvel çizgisi görünmez
  const y = async () => (await slider.boundingBox())!.y;
  const bottom = await y();
  await page.mouse.wheel(0, -600);
  await expect.poll(y).toBeLessThan(bottom - 5);
  const b = (await slider.boundingBox())!;
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
  await page.mouse.down();
  await page.mouse.move(b.x + b.width / 2, 0, { steps: 5 });
  await page.mouse.up();
  await expect.poll(async () => (await y()) - (await box.boundingBox())!.y).toBeLessThan(2);
});
