import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { kasaLang } from "../metin/kasa";

// Testlerin sonucu makinenin diline bağlı olmasın (yayın kapısı windows-latest/en-US'de koşar).
describe("test dil kurulumu", () => {
  it("vitest kurulum dosyası yapılandırmaya bağlı", () => {
    const conf = readFileSync(new URL("../../vite.config.ts", import.meta.url), "utf8");
    expect(conf).toContain('setupFiles: ["src/test/dilKurulumu.ts"]');
  });

  it("makinenin dili ne olursa olsun testlerde varsayılan dil Türkçe", () => {
    expect(navigator.language).toBe("tr-TR");
    expect(kasaLang()).toBe("tr");
  });
});
