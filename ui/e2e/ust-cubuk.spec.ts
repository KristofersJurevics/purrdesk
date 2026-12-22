// Üst çubuk arama tetikleyicisi: 800-1440 px aralığında TR/EN tek satır, taşma yok.
import { expect, test } from "@playwright/test";
import { MOCK_PORT, MOCK_TOKEN } from "../playwright.config";

for (const lang of ["tr", "en"]) {
  test(`üst çubuk ${lang}: arama tetikleyicisi tek satır ve taşmasız`, async ({ page }) => {
    await page.addInitScript((l) => localStorage.setItem("masa.dil", l), lang);
    await page.goto(`/?port=${MOCK_PORT}&token=${MOCK_TOKEN}`);
    const trigger = page.locator(".palette-trigger");
    await expect(trigger).toBeVisible();
    for (const width of [800, 861, 961, 1024, 1180, 1440]) {
      await page.setViewportSize({ width, height: 768 });
      const m = await trigger.evaluate((el) => {
        const text = el.querySelector<HTMLElement>(".palette-trigger-text")!;
        const bar = el.closest<HTMLElement>(".topbar")!;
        const box = el.getBoundingClientRect();
        return {
          textHeight: text.getBoundingClientRect().height,
          line: parseFloat(getComputedStyle(text).fontSize) * 2,
          inside: el.scrollWidth <= el.clientWidth + 1,
          bar: bar.scrollWidth <= bar.clientWidth + 1 && box.right <= bar.getBoundingClientRect().right + 1,
        };
      });
      expect(m.textHeight, `${width}px satır`).toBeLessThan(m.line);
      expect(m.inside, `${width}px tetikleyici`).toBe(true);
      expect(m.bar, `${width}px üst çubuk`).toBe(true);
    }
  });
}
