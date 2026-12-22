// @vitest-environment node
// İngilizce arayüzde ham Türkçe hata kalmasın: daemon kaynağındaki kodsuz hata metinleri taranır, her birinin EN
// karşılığı olmalı. Yeni bir hata eklenince ya message_code verilir ya da daemonHata.ts'e satır eklenir.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { controlErrorText, daemonText } from "./daemon";

const KAYNAK = resolve(__dirname, "../../../daemon/src/masa_daemon");
const files = (dir: string): string[] => readdirSync(dir).flatMap((f) => {
  const full = join(dir, f);
  return statSync(full).isDirectory() ? files(full) : f.endsWith(".py") ? [full] : [];
});

/** `Sınıf(... "metin" ...)` çağrılarının ilk metin değişmezi (f-string ise `{…}` yerine "7" konur). */
function literals(src: string, call: RegExp): string[] {
  const out: string[] = [];
  for (const m of src.matchAll(call)) {
    const rest = src.slice(m.index + m[0].length);
    const parts: string[] = [];
    let tail = rest;
    // Art arda gelen dizgeler birleşir (Python'un örtük birleştirmesi).
    for (let lit = /^\s*(f?)(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')/.exec(tail); lit; lit = /^\s*(f?)(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')/.exec(tail)) {
      let text = (lit[2] ?? lit[3]).replace(/\\(["'\\])/g, "$1");
      if (lit[1]) text = text.replace(/\{[^{}]*\}/g, "7");
      parts.push(text);
      tail = tail.slice(lit[0].length);
    }
    if (parts.length === 0) continue;
    const end = tail.slice(0, 200);
    if (/^(?:\[[^\]]*\])?\s*,\s*message_code=/.test(end)) continue;
    out.push(parts.join(""));
  }
  return out;
}

describe("daemon hata metinleri", () => {
  it("kodsuz her hatanın İngilizcesi var", () => {
    const eksik = new Set<string>();
    let sayi = 0;
    for (const file of files(KAYNAK)) {
      const src = readFileSync(file, "utf-8").replace(/\r\n/g, "\n");
      const calls = [/(?:ControlError|McpBaglamaHatasi)\(\s*"[a-z_]+",/g, /raise (?:ImporterError|TanismaError|CronError|McpDisHatasi)\(/g];
      if (/[\\/](?:api_)?accounts\.py$/.test(file)) calls.push(/raise (?:ValueError|AccountNotFound|ApiBlocked)\((?!f?"standart dışı)/g);
      for (const metin of calls.flatMap((c) => literals(src, c))) {
        sayi++;
        if (metin === "hesap 7: 7") continue; // eylem ve neden değişken; aşağıda ayrıca denenir
        const en = controlErrorText(null, null, metin, "en");
        if (en === metin || /[çğıöşüÇĞİÖŞÜ]/.test(en.replace(/klasör/g, ""))) eksik.add(metin);
        expect(controlErrorText(null, null, metin, "tr")).toBe(metin);
      }
    }
    expect(sayi).toBeGreaterThan(350);
    expect([...eksik]).toEqual([]);
  });

  it("birleşik geri yükleme notu parça parça çevrilir; bilinmeyen parça varsa bütünü ham kalır", () => {
    const not = "hesap silinmiş; varsayılan ortamla açılacak; aynı oturum başka sekmede sürdürülüyor; yeni oturum açılacak";
    expect(daemonText(not, "en")).toBe("the account was deleted; it will open with the default environment; the same session is resumed in another tab; a new session will open");
    expect(daemonText(not, "tr")).toBe(not);
    expect(daemonText("klasör silinmiş; yeni neden", "en")).toBe("klasör silinmiş; yeni neden");
    expect(daemonText("", "en")).toBe("");
  });

  it("değişken parçalar yerinde kalır; bilinmeyen metin değişmez", () => {
    const en = (s: string) => controlErrorText(null, null, s, "en");
    expect(en("en çok 12 terminal")).toBe("at most 12 terminals");
    expect(en("Çalışma klasörü bulunamadı: C:\\a b\\ş. Kurulum sihirbazından bir klasör seç."))
      .toBe("Working folder not found: C:\\a b\\ş. Choose a folder in the setup wizard.");
    expect(en("rutin adı en çok 120 karakter")).toBe("the routine name can be at most 120 characters");
    expect(en("cron hafta-günü alanı 0-7 dışında")).toBe("the cron weekday field is outside 0-7");
    expect(en("hesap eklenemedi: bu araçta 'iş' adlı bir hesap zaten var")).toBe("the account could not be added: this tool already has an account named 'iş'");
    expect(en("kasa kilitli")).toBe("the password safe is locked");
    expect(en("config.json bozuk JSON; dokunulmadı")).toBe("config.json is corrupt JSON; it was not changed");
    expect(en("fatal: not a git repository")).toBe("fatal: not a git repository");
  });
});
