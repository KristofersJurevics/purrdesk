// 0.6.0 / #12: Rutinler yardımcıları, TR/EN metinler, yönlendirme ve görünüm iskeleti.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import {
  actionLabel, formatArgs, fromDatetimeLocal, parseArgs, runStatusLabel, scheduleLabel, sortRoutines, statusTone,
  summarizeOutput, toDatetimeLocal,
} from "../../lib/routines";
import type { Routine, RoutineRun } from "../../lib/protocol.gen";
import { hashToRoute, readUiState, routeToHash, UI_STATE_KEY } from "../../lib/route";
import { ROUTINES_EN, ROUTINES_TR, routinesCopy } from "../../metin/routines";

vi.mock("../../app/connection", () => ({ client: { request: vi.fn(() => Promise.resolve({ routines: [], kill_switch: false })) } }));
vi.mock("../../app/actions", () => ({ setSetting: vi.fn(() => Promise.resolve()) }));
vi.mock("../../terminal/TerminalView", () => ({ TerminalView: () => null }));
const { Routines, RunHistory } = await import("./Routines");

const routine = (over: Partial<Routine> = {}): Routine => ({
  id: "r-1", name: "Günlük rapor", description: "kısa", schedule: "interval", interval_s: 3600, cron: null, run_at: null,
  action: "command", command: "python", args: ["-V"], profile: null, prompt: null, cwd: null, timeout_s: 60,
  enabled: true, failure_count: 0, max_failures: 3, next_run_at: 1000, last_run_at: null, last_status: null,
  last_error: null, running: false, created_at: 1, updated_at: 1, ...over,
});
const run = (over: Partial<RoutineRun> = {}): RoutineRun => ({
  id: "run-1", routine_id: "r-1", trigger: "manual", status: "ok", started_at: 1000, finished_at: 2000,
  exit_code: 0, duration_ms: 1000, output_summary: "selam", error: null, ...over,
});

describe("rutin yardımcıları", () => {
  it("argümanlar satır satır korunur, boş satırlar atlanır", () => {
    expect(parseArgs("  a b \r\n\r\n-c\nprint(1)")).toEqual(["  a b ", "-c", "print(1)"]);
    expect(formatArgs(["-c", "x"])).toBe("-c\nx");
    expect(parseArgs("")).toEqual([]);
  });

  it("zamanlama/aksiyon etiketleri TR ve EN metinleri kullanır", () => {
    expect(scheduleLabel(routine(), ROUTINES_TR)).toContain("Aralık");
    expect(scheduleLabel(routine({ schedule: "cron", cron: "0 9 * * *", interval_s: null }), ROUTINES_EN)).toContain("0 9 * * *");
    expect(actionLabel(routine(), ROUTINES_TR)).toBe("Komut · python -V");
    expect(actionLabel(routine({ action: "agent", profile: "claude-ilk", command: null, args: [] }), ROUTINES_EN)).toBe("Agent · claude-ilk");
    expect(runStatusLabel("timeout", ROUTINES_TR)).toBe("Zaman aşımı");
    expect(runStatusLabel(null, ROUTINES_EN)).toBe("Never run");
  });

  it("durum tonu çalışan/başarılı/hata/pasif ayrımı yapar", () => {
    expect(statusTone(routine({ running: true }))).toBe("accent");
    expect(statusTone(routine({ last_status: "ok" }))).toBe("green");
    expect(statusTone(routine({ last_status: "error" }))).toBe("red");
    expect(statusTone(routine({ enabled: false, last_status: "ok" }))).toBe("gray");
  });

  it("datetime-local dönüşümü ve kısa çıktı özeti", () => {
    const ms = fromDatetimeLocal("2026-12-16T09:30");
    expect(ms).not.toBeNull();
    expect(toDatetimeLocal(ms)).toBe("2026-12-16T09:30");
    expect(fromDatetimeLocal("")).toBeNull();
    expect(fromDatetimeLocal("bozuk")).toBeNull();
    expect(summarizeOutput("a\n  b   c")).toBe("a b c");
    expect(summarizeOutput("x".repeat(30), 10)).toHaveLength(10);
  });

  it("liste sıralaması etkin ve son güncelleneni öne alır", () => {
    const list = [routine({ id: "a", enabled: false, updated_at: 5 }), routine({ id: "b", updated_at: 3 }), routine({ id: "c", updated_at: 9 })];
    expect(sortRoutines(list).map((r) => r.id)).toEqual(["c", "b", "a"]);
  });

  it("TR/EN sözlükleri eksiksiz ve dil seçici çalışır", () => {
    expect(Object.keys(ROUTINES_TR).sort()).toEqual(Object.keys(ROUTINES_EN).sort());
    expect(routinesCopy("en-GB").baslik).toBe("Routines");
    expect(routinesCopy("tr-TR").baslik).toBe("Rutinler");
    expect(ROUTINES_TR.simdiCalistir).toBe("Şimdi Çalıştır");
  });
});

describe("yönlendirme ve görünüm", () => {
  it("#/rutinler ↔ routines; kayıtlı durum routines kabul edilir", () => {
    expect(routeToHash({ view: "routines" })).toBe("#/rutinler");
    expect(hashToRoute("#/rutinler")).toEqual({ view: "routines" });
    expect(readUiState({ [UI_STATE_KEY]: { view: "routines" } }, [])?.view).toBe("routines");
    expect(routeToHash({ view: "routines" })).not.toBe("#/sohbet");
  });

  it("görünüm başlık, acil durdurma ve boş/oluşturma iskeletini basar", () => {
    vi.stubGlobal("window", { location: { hash: "#/rutinler" }, history: { state: { i: 0 }, pushState: vi.fn(), replaceState: vi.fn(), back: vi.fn() }, addEventListener: vi.fn() });
    vi.stubGlobal("document", { documentElement: { dataset: {}, lang: "tr" }, visibilityState: "visible" });
    const html = renderToStaticMarkup(createElement(Routines));
    expect(html).toContain("Rutinler");
    expect(html).toContain("Yeni rutin");
    expect(html).toContain("Acil durdurma");
    expect(html).toContain("Rutinler yükleniyor");
    const history = renderToStaticMarkup(createElement(RunHistory, { runs: [run({ status: "error", error: "çıkış kodu 2", output_summary: "hata çıktısı", exit_code: 2 })], copy: ROUTINES_TR }));
    expect(history).toContain("Hata");
    expect(history).toContain("çıkış kodu 2");
    expect(history).toContain("hata çıktısı");
    expect(renderToStaticMarkup(createElement(RunHistory, { runs: [], copy: ROUTINES_EN }))).toContain("No run history yet.");
  });
});
