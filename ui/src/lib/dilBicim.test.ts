// Dil denetimi 04: biçim/çoğul/terim ve daemon hata çevirileri (TR + EN).
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

const mem = new Map<string, string>();
const fakeStorage = {
  getItem: (k: string) => mem.get(k) ?? null,
  setItem: (k: string, v: string) => { mem.set(k, v); },
  removeItem: (k: string) => { mem.delete(k); },
};

beforeAll(() => {
  vi.stubGlobal("window", {
    localStorage: fakeStorage,
    location: { reload: () => {}, hash: "", search: "", pathname: "/" },
    history: { state: null, replaceState: () => {}, pushState: () => {}, back: () => {} },
    addEventListener: () => {}, removeEventListener: () => {},
  });
  vi.stubGlobal("document", { documentElement: { lang: "tr" } });
  vi.stubGlobal("navigator", { language: "tr-TR", languages: ["tr-TR"] });
});
afterAll(() => { mem.clear(); vi.unstubAllGlobals(); });

async function setLang(lang: "tr" | "en", nav: string) {
  mem.set("masa.dil", lang);
  vi.stubGlobal("navigator", { language: nav, languages: [nav] });
  const dil = await import("./dil");
  dil.resetLangCache();
  expect(dil.uiLang()).toBe(lang);
}

describe("tarih, sayı ve çoğul biçimleri", () => {
  it("İngilizce modda tarih ve sayı Intl biçiminde, çoğullar tekil/çoğul doğru", async () => {
    await setLang("en", "en-US");
    const { shortWhen } = await import("./history");
    const now = new Date(2026, 10, 17, 15, 0).getTime();
    expect(shortWhen(new Date(2026, 2, 3).getTime(), now)).toBe("03/03");
    expect(shortWhen(new Date(2025, 0, 9).getTime(), now)).toBe("09/01/2025");
    const { taskWhen } = await import("./format");
    expect(taskWhen("2026-11-24 08:10")).toBe("24/11 08:10");
    const { workerParts } = await import("./projects");
    expect(workerParts("2026-11-16 23:05 · lead · work", now).time).toBe("16/11 23:05");
    const { dayLabel, yesterday } = await import("./termlog");
    expect(dayLabel(yesterday(new Date(2026, 11, 1).getTime()))).toBe("30/11/2026");
    const { formatBuildDate } = await import("./buildInfo");
    expect(formatBuildDate(new Date(2026, 10, 24, 9, 5).toISOString())).toBe("24/11/2026, 09:05");
    const diag = await import("../views/settings/DiagnosticsSection");
    expect(diag.formatBayt(2048)).toBe("2.0 KB");
    expect(diag.formatSure(1500)).toBe("1.5 s");
    expect(diag.formatZaman(new Date(2026, 10, 24, 9, 5).getTime())).toBe("24/11/2026, 09:05:00");
    const { ROUTINES_EN, ROUTINES_TR, routinesCopy } = await import("../metin/routines");
    expect(ROUTINES_EN.gun(1)).toBe("1 day");
    expect(ROUTINES_EN.gun(5)).toBe("5 days");
    expect(ROUTINES_TR.sureMs(1500)).toBe("1,5 sn");
    expect(ROUTINES_EN.sureMs(1500)).toBe("1.5 sec");
    expect(routinesCopy().baslik).toBe("Routines");
  });

  it("Türkçe biçimler korunur: gün.ay, virgül, tam imla", async () => {
    await setLang("tr", "tr-TR");
    const { shortWhen } = await import("./history");
    const now = new Date(2026, 10, 17, 15, 0).getTime();
    expect(shortWhen(new Date(2026, 2, 3).getTime(), now)).toBe("3.03");
    expect(shortWhen(new Date(2025, 0, 9).getTime(), now)).toBe("9.01.2025");
    const { formatBuildDate } = await import("./buildInfo");
    expect(formatBuildDate(new Date(2026, 10, 24, 9, 5).toISOString())).toBe("24.11.2026 09:05");
    const diag = await import("../views/settings/DiagnosticsSection");
    expect(diag.formatBayt(2048)).toBe("2,0 KB");
    expect(diag.formatSure(1500)).toBe("1,5 sn");
    const { ROUTINES_TR } = await import("../metin/routines");
    expect(ROUTINES_TR.sureMs(1500)).toBe("1,5 sn");
  });

  it("İngilizce kasa terimleri Password safe; metinler doğal ve kısa", async () => {
    await setLang("en", "en-US");
    const { TR } = await import("../metin/tr");
    expect(TR.ayarlar.kasa).toBe("Password safe");
    expect(TR.tarayici.kasaRozet).toBe("Saved in password safe");
    expect(TR.tarayici.kasadanDoldurKilitli).toContain("Settings > Password safe");
    expect(TR.gizli.rozet).toBe("Private session");
    expect(TR.tarayici.kayitsizRozet).toBe("Incognito");
  });
});

describe("daemon iletileri ve eylem adları", () => {
  it("bilinen daemon hata/neden metinleri çevrilir; bilinmeyen metin olduğu gibi kalır", async () => {
    await setLang("en", "en-US");
    const d = await import("../metin/daemon");
    expect(d.kasaHataText("mevcut parola yanlış")).toBe("current password is wrong");
    expect(d.kasaHataText("parola yanlış; 10 sn bekleyin")).toBe("wrong password; wait 10 s");
    expect(d.kasaHataText("çok fazla yanlış deneme: 4 sn sonra tekrar deneyin")).toBe("too many wrong attempts: try again in 4 s");
    expect(d.kasaHataText("bilinmeyen yeni metin")).toBe("bilinmeyen yeni metin");
    expect(d.routineHataText("zaman aşımı (30 sn)")).toBe("timeout (30 s)");
    expect(d.routineHataText("çıkış kodu 2")).toBe("exit code 2");
    expect(d.routineHataText("art arda 3 hata: otomatik kapatıldı (çıkış kodu 1)")).toBe("3 consecutive failures: disabled automatically (exit code 1)");
    expect(d.worktreeEngelText("Kilitli: usb")).toBe("Locked: usb");
    expect(d.worktreeEngelText("Değişiklik var (2)")).toBe("Changes present (2)");
    expect(d.worktreeEngelText("yeni engel")).toBe("yeni engel");
    expect(d.agyNedenText("Antigravity CLI günlük dosyası yok")).toBe("no Antigravity CLI log file");
    expect(d.havuzNedenText("HTTP 503: uç nokta bu yolda veri vermiyor")).toBe("HTTP 503: endpoint returns no data on this path");
    expect(d.apiTestHataText("bağlantı başarılı")).toBe("connection successful");
    expect(d.apiTestHataText("anahtar reddedildi (401/403)")).toBe("key rejected (401/403)");
  });

  it("kasa API özeti, uyarı metni ve bilinmeyen maliyet çoğulu İngilizce", async () => {
    await setLang("en", "en-US");
    const { importSummary } = await import("../app/actions/kasaActions");
    expect(importSummary({ added: 1, duplicates: 0, skipped_non_login: 0, skipped_invalid: 0, detected_format: null } as never)).toContain("1 new entry");
    expect(importSummary({ added: 2, duplicates: 0, skipped_non_login: 0, skipped_invalid: 0, detected_format: null } as never)).toContain("2 new entries");
    const api = await import("./apiAccounts");
    expect(api.USAGE_LIMITATION).toContain("Usage is counted locally");
    expect(api.alertText({ id: "a", label: "A", state: "warn", pct: 85, paused: false })).toBe("A: reached 85% of the monthly budget");
  });

  it("tarayıcı ajan eylem kodu iki dilde fiile çevrilir", async () => {
    const { ajanEylem } = await import("../metin/tarayici");
    await setLang("tr", "tr-TR");
    expect(ajanEylem("click")).toBe("tıklıyor");
    await setLang("en", "en-US");
    expect(ajanEylem("click")).toBe("clicking");
    expect(ajanEylem("screenshot")).toBe("taking a screenshot");
    expect(ajanEylem("bilinmeyen")).toBe("bilinmeyen");
  });

  it("worktrees göreli zaman 'just now' / 'az önce' der, 'now ago' demez", async () => {
    await setLang("en", "en-US");
    const { wtMeta } = await import("./worktrees");
    const now = 1_800_000_000_000;
    const text = wtMeta({
      id: "w", path: "C:/x", branch: "main", detached: false, is_main: false, missing: false, prunable: false,
      locked: false, changed: 0, merged: true, terminals: [], removable: true, blocked_reason: null,
      commit: { hash: "abc1234", subject: "msg", ts: now - 1000 },
    } as never, now).join(" · ");
    expect(text).toContain("just now");
    expect(text).not.toContain("now ago");
  });
});
