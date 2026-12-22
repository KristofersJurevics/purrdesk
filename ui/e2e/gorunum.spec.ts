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
