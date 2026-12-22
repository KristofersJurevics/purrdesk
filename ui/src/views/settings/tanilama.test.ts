// 0.5.0 Tanılama: hata raporlama sır süzgeci/gruplama, diag eylemleri, Ayarlar > Tanılama render ve süzgeç yardımcıları.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { DiagStats } from "../../lib/protocol.gen";

vi.mock("../../app/connection", () => ({ client: { request: vi.fn(() => Promise.resolve({})) } }));

const { client } = await import("../../app/connection");
const {
  HataToplayici, hataRaporuYuku, installGlobalErrorHandlers, reportUiError, resetHataYakalama, sanitizeHataMetni,
} = await import("../../lib/hataRaporu");
const { diagClear, diagExport, diagQuery, diagStats } = await import("../../app/actions/diagActions");
const {
  BOS_FILTRE, DiagnosticsSection, duzeyEtiketi, filtreParamlari, formatBayt, formatSure, formatZaman, ozetKartlari,
} = await import("./DiagnosticsSection");
const { SETTINGS_TABS, parseSettingsTab } = await import("./Settings");
const { EN_TANILAMA, TR_TANILAMA } = await import("../../metin/tanilama");

const istek = vi.mocked(client.request);
// Test sırları parça parça: depo sır taraması (yayin_hazirla) dosyada desen yakalamasın.
const SK_TEST = "sk-" + "ABCDEFGHIJKLMNOPQRSTUV";
const GHP_TEST = "ghp_" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";

beforeEach(() => {
  istek.mockReset();
  istek.mockResolvedValue({});
  resetHataYakalama();
});

afterEach(() => {
  resetHataYakalama();
  vi.restoreAllMocks();
});

describe("hata raporlama: sır süzgeci ve gruplama", () => {
  it("URL sorgusu, token, şifre, sk-/ghp_, ozel yolu ve e-posta temizlenir", () => {
    const raw = "Hata https://ornek.test/a?token=GIZLI123&x=1 password=parola9 " +
      `${SK_TEST} ${GHP_TEST} C:\\vault\\ozel\\gunluk.md kisi@example.com`;
    const out = sanitizeHataMetni(raw);
    for (const secret of ["GIZLI123", "parola9", SK_TEST, GHP_TEST,
      "gunluk.md", "kisi@example.com"]) {
      expect(out).not.toContain(secret);
    }
    expect(out).toContain("https://ornek.test/a");
    expect(out).not.toContain("?");
    expect(out.length).toBeLessThanOrEqual(1000);
    expect(sanitizeHataMetni("x".repeat(5000)).length).toBe(1000);
  });

  it("B1: JSON/kaçışlı/tek tırnaklı ve Türkçe şifre/parola + PRIVATE KEY maskelenir", () => {
    const samples: Array<[string, string[]]> = [
      ['{"password": "JsonPass123", "token": "JsonTok456"}', ["JsonPass123", "JsonTok456"]],
      [String.raw`{\"token\": \"EscTok789\"}`, ["EscTok789"]],
      ["{'password': 'PyPass111'}", ["PyPass111"]],
      ["şifre=TurkceSifre123", ["TurkceSifre123"]],
      ["Şifre: TurkceSifre456", ["TurkceSifre456"]],
      ["parola=Parola789", ["Parola789"]],
      ["-----BEGIN " + "RSA " + "PRIVATE KEY-----\n" + "MIIEow\n" + "-----END " + "RSA " + "PRIVATE KEY-----", ["MIIEow"]],
      ["https://x.test/a?auth=EXP_AUTH_999&uid=USER42", ["EXP_AUTH_999", "USER42"]],
      ["https://x.test/a%3Ftoken%3DENCLEAK999&x=1", ["ENCLEAK999"]],
      ["C:\\vault\\özel\\gizli not.md", ["gizli not.md"]],
      ['{"password": "my\'SecretPass123"}', ["SecretPass123"]],
      ["{'password': 'my\"SecretPass456'}", ["SecretPass456"]],
      ["Authorization: Token CustomAuthTok777", ["CustomAuthTok777"]],
      ["Authorization: Digest CustomDigest666", ["CustomDigest666"]],
      ["Authorization: ApiKey CustomApiKey555", ["CustomApiKey555"]],
      ['{"Authorization": "Digest CustomDigest666"}', ["CustomDigest666"]],
      ["C:\\x\\o\u200bzel\\gizli2.md", ["gizli2.md"]],
      ["C:\\vault\\oze\u200bl\\gizli.md", ["gizli.md"]],
      ["C:\\vault\\o\u0308zel\\gizli.md", ["gizli.md"]],
    ];
    for (const [raw, secrets] of samples) {
      const out = sanitizeHataMetni(raw);
      for (const s of secrets) expect(out, `${raw} -> ${out}`).not.toContain(s);
      // URL sorgusu tamamen atılır; diğer sırlarda *** kalır
      if (!/^https?:\/\//.test(raw)) expect(out, `${raw} -> ${out}`).toContain("***");
      else expect(out).toBe("https://x.test/a");
    }
  });

  it("T3: Digest tırnaklı alan, tırnaklı token, kapanmamış tırnak ve NFD+sıfır-genişlik maskelenir", () => {
    const samples: Array<[string, string[]]> = [
      ['Authorization: Digest username="Mufasa", response="SecretDigestResp123"', ["Mufasa", "SecretDigestResp123"]],
      ['Authorization: Bearer "QuotedBearer888"', ["QuotedBearer888"]],
      ['Authorization: Basic "QuotedBasic999"', ["QuotedBasic999"]],
      ['Proxy-Authorization: Digest username="Mufasa", response="ProxyDigest777"', ["ProxyDigest777"]],
      ['password="unterminatedSecret888', ["unterminatedSecret888"]],
      ["C:\\vault\\o\u200b\u0308zel\\gizli.md", ["gizli.md"]],
      ["C:\\vault\\O\u200b\u0308ZEL\\gizli.md", ["gizli.md"]],
    ];
    for (const [raw, secrets] of samples) {
      const out = sanitizeHataMetni(raw);
      for (const s of secrets) expect(out, `${raw} -> ${out}`).not.toContain(s);
      expect(out, `${raw} -> ${out}`).toContain("***");
      expect(sanitizeHataMetni(out), `${raw} -> ${out}`).toBe(out);
    }
  });

  it("Y5: kaçışlı JSON'da kapanış tırnağı diğer alanları yutmaz", () => {
    const raw = String.raw`{\"password\": \"PassA\", \"other\": \"KeepMe\"}`;
    const out = sanitizeHataMetni(raw);
    expect(out).not.toContain("PassA");
    expect(out).toContain("KeepMe");
    expect(out).toContain("***");
    const auth = String.raw`{\"Authorization\": \"Digest EscDigest111\", \"other\": \"KeepMe\"}`;
    const authOut = sanitizeHataMetni(auth);
    expect(authOut).not.toContain("EscDigest111");
    expect(authOut).toContain("KeepMe");
  });

  it("T4: kaçışlı JSON içindeki Digest değeri kendi kaçışlı tırnağında kesilmeden maskelenir", () => {
    const samples: Array<[string, string[]]> = [
      [String.raw`{\"Authorization\": \"Digest username=\\\"Mufasa\\\", response=\\\"JsonDigest555\\\"\"}`, ["Mufasa", "JsonDigest555"]],
      [String.raw`{\"Authorization\": \"Digest username=\\\"Mufasa\\\", response=\\\"JsonDigest555\\\"\", \"other\": \"KeepMe\"}`, ["Mufasa", "JsonDigest555", "KeepMe"]],
    ];
    for (const [raw, forbidden] of samples) {
      const out = sanitizeHataMetni(raw);
      for (const s of forbidden.slice(0, 2)) expect(out, `${raw} -> ${out}`).not.toContain(s);
      expect(out, `${raw} -> ${out}`).toContain("***");
      if (forbidden.length === 3) expect(out, `${raw} -> ${out}`).toContain("KeepMe");
      expect(sanitizeHataMetni(out), `${raw} -> ${out}`).toBe(out);
    }
  });

  it("T5: karma kaçışlı JSON içindeki Digest değeri erken kapanmadan maskelenir", () => {
    const samples: Array<[string, string[]]> = [
      [String.raw`{\"Authorization\": \"Digest username=\"Mufasa\", response=\"JsonDigest555\"}`, ["Mufasa", "JsonDigest555"]],
      [String.raw`{\"Authorization\": \"Digest username=\"Mu fasa\", response=\"JsonDigest555\"}`, ["Mu fasa", "JsonDigest555"]],
      [String.raw`{\"Authorization\": \"Digest username=\"Mufasa\", response=\"JsonDigest555\", \"other\": \"KeepMe\"}`, ["Mufasa", "JsonDigest555", "KeepMe"]],
    ];
    for (const [raw, forbidden] of samples) {
      const out = sanitizeHataMetni(raw);
      for (const s of forbidden.slice(0, 2)) expect(out, `${raw} -> ${out}`).not.toContain(s);
      if (forbidden.length === 3) expect(out, `${raw} -> ${out}`).toContain("KeepMe");
      expect(out, `${raw} -> ${out}`).toContain("***");
      expect(sanitizeHataMetni(out), `${raw} -> ${out}`).toBe(out);
    }
  });

  it("B11: Object.create(null) dönüşümü TypeError fırlatmaz", async () => {
    const bos = Object.create(null) as object;
    expect(() => sanitizeHataMetni(bos)).not.toThrow();
    expect(() => hataRaporuYuku(bos, { component: "P" })).not.toThrow();
    await expect(reportUiError(bos, { component: "P" })).resolves.toBe(true);
    expect(istek).toHaveBeenCalledTimes(1);
  });

  it("hataRaporuYuku sınırlı ve maskeli yük üretir", () => {
    const err = new Error("patladı token=abc123");
    const yuk = hataRaporuYuku(err, { component: "ViewBoundary", stack: "at f (https://a.test/x?sig=SECRET#f)" });
    expect(yuk.source).toBe("ui");
    expect(yuk.level).toBe("error");
    expect(yuk.message).toContain("patladı token=***");
    expect(yuk.stack).not.toContain("SECRET");
    expect(yuk.stack!.length).toBeLessThanOrEqual(4000);
    expect(yuk.component).toBe("ViewBoundary");
    expect(yuk.count).toBe(1);
  });

  it("aynı hata gruplanır, pencere sınırı aşılmaz ve sıfırlanabilir", () => {
    const t = new HataToplayici(30_000, 10_000, 3);
    expect(t.kabul("A|x", 0)).toBe(true);
    expect(t.kabul("A|x", 1000)).toBe(false);
    expect(t.kabul("A|x", 2000)).toBe(false);
    expect(t.sayi("A|x")).toBe(3);
    expect(t.kabul("A|x", 31_000)).toBe(true); // gruplama süresi geçti
    expect(t.kabul("B|y", 31_001)).toBe(true);
    expect(t.kabul("C|z", 31_002)).toBe(true);
    expect(t.kabul("D|w", 31_003)).toBe(false); // pencere sınırı 3
    expect(t.kabul("D|w", 92_000)).toBe(true); // eski pencere temizlendi
  });

  it("reportUiError diag.report çağırır; aynı hata tekrar gönderilmez, pencere yenilenince biriken count iletilir", async () => {
    let now = 0;
    vi.spyOn(Date, "now").mockImplementation(() => now);
    const err = new Error("boom https://x.test/p?code=SECRET token=abc123");
    expect(await reportUiError(err, { component: "View" })).toBe(true);
    now = 1000;
    expect(await reportUiError(err, { component: "View" })).toBe(false);
    now = 2000;
    expect(await reportUiError(err, { component: "View" })).toBe(false);
    expect(istek).toHaveBeenCalledTimes(1);
    const [cmd, params] = istek.mock.calls[0];
    expect(cmd).toBe("diag.report");
    expect((params as { message: string }).message).not.toContain("SECRET");
    expect((params as { message: string }).message).not.toContain("abc123");
    expect((params as { count: number }).count).toBe(1);
    now = 31_000;
    expect(await reportUiError(err, { component: "View" })).toBe(true);
    expect(istek).toHaveBeenCalledTimes(2);
    expect((istek.mock.calls[1][1] as { count: number }).count).toBe(3);
  });

  it("daemon kapalıyken raporlama hata fırlatmaz", async () => {
    istek.mockRejectedValueOnce(new Error("kapalı"));
    await expect(reportUiError(new Error("x"), { component: "Y" })).resolves.toBe(false);
  });

  it("global window hata ve unhandledrejection dinleyicileri tek kurulur ve raporlar", async () => {
    const listeners: Record<string, (e: unknown) => void> = {};
    const win = {
      addEventListener: vi.fn((name: string, fn: (e: unknown) => void) => { listeners[name] = fn; }),
      removeEventListener: vi.fn(),
    };
    vi.stubGlobal("window", win);
    const off1 = installGlobalErrorHandlers();
    const off2 = installGlobalErrorHandlers();
    expect(win.addEventListener).toHaveBeenCalledTimes(2);
    expect(off1).toBe(off2);
    listeners.error({ error: new Error("window boom token=abc"), message: "window boom" });
    listeners.unhandledrejection({ reason: new Error("promise boom") });
    await Promise.resolve();
    await Promise.resolve();
    expect(istek).toHaveBeenCalledTimes(2);
    expect(istek.mock.calls[0][0]).toBe("diag.report");
    expect((istek.mock.calls[0][1] as { component: string }).component).toBe("window");
    expect((istek.mock.calls[1][1] as { component: string }).component).toBe("promise");
    off1();
    expect(win.removeEventListener).toHaveBeenCalledTimes(2);
    vi.unstubAllGlobals();
  });
});

describe("diag eylemleri ve süzgeç yardımcıları", () => {
  it("diagActions protokol komutlarını doğru yüklerle çağırır", async () => {
    await diagStats();
    expect(istek).toHaveBeenLastCalledWith("diag.stats", {});
    await diagQuery({ level: "ERROR", limit: 20, offset: 40 });
    expect(istek).toHaveBeenLastCalledWith("diag.query", { limit: 20, offset: 40, level: "ERROR" });
    await diagExport();
    expect(istek).toHaveBeenLastCalledWith("diag.export", {});
    await diagExport("C:\\raporlar");
    expect(istek).toHaveBeenLastCalledWith("diag.export", { out_dir: "C:\\raporlar" });
    await diagClear();
    expect(istek).toHaveBeenLastCalledWith("diag.clear", { confirm: true });
  });

  it("filtreParamlari boş alanları göndermez, kırpar ve sınırlar", () => {
    const p = filtreParamlari({
      ...BOS_FILTRE, level: "WARNING", category: "  command  ", query: "  " + "a".repeat(300) + "  ",
      errorsOnly: true, slowOnly: true,
    }, 50, 25);
    expect(p).toEqual({
      source: "events", offset: 50, limit: 25, slow_only: true, errors_only: true,
      level: "WARNING", category: "command", query: "a".repeat(200),
    });
    const bos = filtreParamlari(BOS_FILTRE);
    expect(bos).toEqual({ source: "events", offset: 0, limit: 50, slow_only: false, errors_only: false });
    expect("level" in bos).toBe(false);
    const kabuk = filtreParamlari({ ...BOS_FILTRE, source: "shell", level: "ERROR", slowOnly: true }, 0);
    expect(kabuk).toMatchObject({ source: "shell", level: "ERROR", offset: 0, limit: 50, slow_only: false });
    expect(kabuk.slow_only).toBe(false);
    expect(duzeyEtiketi("ERROR", TR_TANILAMA)).toBe("Hata");
    expect(duzeyEtiketi("ERROR", EN_TANILAMA)).toBe("Error");
    expect(duzeyEtiketi("WARNING", EN_TANILAMA)).toBe("Warning");
    expect(duzeyEtiketi("DEBUG", EN_TANILAMA)).toBe("Debug");
  });

  it("biçimlendiriciler ve özet kartları", () => {
    expect(formatBayt(0)).toBe("0 B");
    expect(formatBayt(2048)).toBe("2,0 KB");
    expect(formatBayt(3 * 1024 * 1024)).toBe("3,0 MB");
    expect(formatSure(45.4)).toBe("45 ms");
    expect(formatSure(1500)).toBe("1,5 sn");
    expect(formatSure(90_000)).toBe("1 dk 30 sn");
    expect(formatSure(null)).toBe("—");
    expect(formatZaman(0)).toBe("—");
    expect(formatZaman(Date.now())).toMatch(/^\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2}$/);
    const st = {
      total: 12, errors: 2, warnings: 3, failures: 4, commands: [], slow: [], recent_errors: [], files: [],
      logs_bytes: 2048, db_bytes: 1048576, startup_ms: 850, uptime_ms: 65000, memory_mb: 84.5, cpu_pct: 1.2,
      ws_clients: 1, retention_days: 14, slow_ms: 500, log_level: "INFO", auth: {},
    } as DiagStats;
    const kartlar = ozetKartlari(st, TR_TANILAMA);
    expect(kartlar.find((k) => k.id === "acilis")?.deger).toBe("850 ms");
    expect(kartlar.find((k) => k.id === "hata")?.deger).toBe("2");
    expect(kartlar.find((k) => k.id === "db")?.deger).toBe("1,0 MB");
    expect(ozetKartlari(null, TR_TANILAMA)).toEqual([]);
  });

  it("Settings sekmelerinde Tanılama var ve adresten seçilebilir", () => {
    const ids = SETTINGS_TABS.map((t) => t.id);
    expect(ids).toContain("tanilama");
    expect(ids).toContain("gelismis");
    expect(parseSettingsTab("tanilama")).toBe("tanilama");
    expect(parseSettingsTab("bilinmeyen")).toBe("genel");
  });
});

describe("DiagnosticsSection render (TR + EN)", () => {
  it("TR başlık, kart alanı, olay süzgeci, paket ve temizle düğmeleri basılır", () => {
    const html = renderToStaticMarkup(createElement(DiagnosticsSection, { lang: "tr" }));
    expect(html).toContain("Tanılama");
    expect(html).toContain(TR_TANILAMA.disaAktar);
    expect(html).toContain(TR_TANILAMA.temizle);
    expect(html).toContain(TR_TANILAMA.yavasBaslik);
    expect(html).toContain(TR_TANILAMA.olaylarBaslik);
    expect(html).toContain('role="search"');
    expect(html).toContain('aria-label="Olaylarda ara"');
    expect(html).toContain("Günlük klasörünü aç");
    expect(html).toContain('data-variant="primary"');
  });

  it("EN sözlük başlıkları ve düğmeleri İngilizce", () => {
    const html = renderToStaticMarkup(createElement(DiagnosticsSection, { lang: "en" }));
    expect(html).toContain("Diagnostics");
    expect(html).toContain(EN_TANILAMA.disaAktar);
    expect(html).toContain(EN_TANILAMA.yalnizYavas);
    expect(html).toContain(EN_TANILAMA.komutYok);
    expect(TR_TANILAMA.baslik).not.toBe(EN_TANILAMA.baslik);
  });
});
