// İngilizce modda ana ekranları sabit Türkçe metin kalmadığını denetler (kullanıcı verisi hariç).
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const mem = new Map<string, string>([["masa.dil", "en"]]);
vi.stubGlobal("localStorage", {
  getItem: (k: string) => mem.get(k) ?? null,
  setItem: (k: string, v: string) => { mem.set(k, v); },
  removeItem: (k: string) => { mem.delete(k); },
});
vi.stubGlobal("window", {
  localStorage: (globalThis as unknown as { localStorage: Storage }).localStorage,
  location: { hash: "#/", search: "", pathname: "/", reload: () => {} },
  history: { state: null, pushState: () => {}, replaceState: () => {}, back: () => {} },
  addEventListener: () => {}, removeEventListener: () => {},
  matchMedia: () => ({ matches: false, addEventListener: () => {}, removeEventListener: () => {} }),
  dispatchEvent: () => {},
});
vi.stubGlobal("document", { documentElement: { lang: "en", dataset: {} }, addEventListener: () => {}, removeEventListener: () => {} });
vi.stubGlobal("navigator", { language: "en-US", languages: ["en-US"], userAgent: "node", platform: "win32", hardwareConcurrency: 1 });

const { resetLangCache, uiLang } = await import("../lib/dil");
resetLangCache();
expect(uiLang()).toBe("en");

const { useStore } = await import("../lib/store");
const now = Date.now();
const project = {
  id: "p1", name: "Alpha", status: "active", phase: "Build", next_action: "Next step", updated: "2026-12-20",
  folder: "C:/code/alpha", workers: [{ text: "2026-12-20 09:00 · lead · work", stale: false }],
  description: "Sample project", card_path: "projeler/Alpha/Alpha",
};
useStore.setState({
  loaded: true, conn: "online", view: "home",
  projects: [project],
  details: {
    p1: {
      project, decisions: ["First decision"],
      handoff: { active_goal: "Goal", last_step: "Step", next_step: "Next", open_question: "None" },
      git: { branch: "main", detached: false, ahead: 1, behind: 0, changed: 1, worktrees: [
        { id: "w1", path: "C:/code/alpha", branch: "main", detached: false, is_main: true, missing: false, prunable: false, locked: false, changed: 0, commit: null, merged: true, terminals: [], removable: false, blocked_reason: "Ana klasör silinemez" },
      ] },
    },
  } as never,
  terminals: [{ id: "t1", launch_id: "l1", project_id: "p1", profile: "claude", title: "Alpha terminal", cwd: "C:/code/alpha", status: "running", started_at: now - 60_000, last_activity_at: now - 5_000 } as never],
  agents: [{ session_id: "s1", terminal_id: "t1", project_id: "p1", provider: "claude", state: "your_turn", updated_at: now, context_pct: 87 } as never],
  tasks: [{ id: "task1", project: "Alpha", title: "Ship the feature", status: "running", started: "2026-12-20 08:00", details: ["detail"] } as never],
  attention: [{ session_id: "s1", state: "your_turn", since: now - 10_000, project_id: "p1", terminal_id: "t1", title: "Alpha" } as never],
  accounts: [
    { id: "a1", label: "Main", tool: "claude", order: 1, path: "C:/home", branch: null, detached: false, is_main: true, missing: false, prunable: false, locked: false, changed: 0, commit: null, merged: true, terminals: [], removable: false, blocked_reason: null, logged_in: true, email: null, usage: null } as never,
    { id: "api1", label: "My API", tool: "api", order: 2, path: "", branch: null, detached: false, is_main: false, missing: false, prunable: false, locked: false, changed: null, commit: null, merged: null, terminals: [], removable: false, blocked_reason: null,
      api: { provider: "openai", base_url: null, key_present: true, key_hint: "WXYZ", budget_usd: 20, month_cost_usd: 3.5, month_calls: 2, month_input_tokens: 10, month_output_tokens: 5, unpriced_calls: 0, budget_state: "warn", budget_pct: 85, paused: false, auto_pause: false, paid_ack: true, calls_total: 2, last_ok_at: now - 3600_000, last_error_at: now - 60_000, last_error: "bağlantı başarılı" } } as never,
  ],
  profiles: [{ name: "claude", label: "Claude", available: true, plan_mode: false, first_prompt: true } as never],
  settings: { theme: "dark" },
  selectedAccounts: {},
  limit: { five_hour_pct: 42, weekly_pct: 70, measured_at: now - 60_000, stale: false } as never,
  quota: {
    antigravity_last_error_at: null, pool: null, pool_configured: false, local_usage: [], local_usage_note: null,
    antigravity: { status: "no_error_seen", checked_at: now, reason: "son 1 günlükte kota hatası yok; Antigravity kullanım yüzdesi yerel olarak yayımlanmıyor" },
    pool_status: { source: "none", reachable: null, requests: 0, reason: "veri yok: kaynak tanımlı değil ([quota] pool_file ya da pool_url)" },
  } as never,
  activity: [{ id: "e1", ts: now - 10_000, kind: "session.start", session_id: "s1", project_id: "p1", terminal_id: "t1", detail: {} } as never],
  components: [], panels: [], restore: null, setup: null, kasa: null, notice: "Saved 1 item",
  projectId: "p1", panelId: "limit", terminalId: "t1",
  setupOpen: false, noteOpen: false, quitConfirmOpen: false, paletteOpen: false, historySession: null,
  selectedProjectPin: "otomatik",
});

const { Home } = await import("../views/home/Home");
const { Settings } = await import("../views/settings/Settings");
const { Projects } = await import("../views/projects/Projects");
const { ProjectPage } = await import("../views/projects/ProjectPage");
const { LimitPage } = await import("../views/panel/LimitPage");
const { Chiefs } = await import("../views/chiefs/Chiefs");
const { Routines } = await import("../views/routines/Routines");
const { Sohbet } = await import("../views/sohbet/Sohbet");
const { Terminals } = await import("../views/terminals/Terminals");
const { TopBar, Sidebar } = await import("../components/Shell");
const { HomeHero } = await import("../views/home/HomeHero");
const { HomeStrips } = await import("../views/home/HomeStrips");
const { TaskBoard } = await import("../components/TaskBoard");
const { TemplateManagerBody } = await import("../components/Templates");
const { WorktreeCreateDialog } = await import("../components/WorktreeCreate");
const { WorktreeDiffDialog } = await import("../components/WorktreeDiff");
const { PromptQueueList } = await import("../terminal/PromptQueueList");
const { usePromptQueue } = await import("../terminal/promptQueue");
const { Bildirimler } = await import("../components/Bildirimler");
const { SetupDialog } = await import("../components/SetupDialog");
const { SetupWizard } = await import("../components/SetupWizard");
const { VersionRowView } = await import("../views/settings/AppLogsSection");
const { LimitPill } = await import("../components/LimitPill");

const TURKISH = /[çğıöşüÇĞİÖŞÜ]/;
const WORDS = /\b(Kaydet|Kapat|Silinemedi|Yenile|Kopyala|Kopyalandı|Kopyalanamadı|Temizle|Göster|Gizle|Yeni|Vazgeç|İptal|Durdur|Başlat|Gönder|Kaydedildi|Devir|Kabuk|Profil|Unut|Bilinmiyor|Otomatik|Aktif|Pasif|Ayarlar|Projeler|Ajanlar|Görev|Şablonlar|Kasa|Hesap|Günlük|Tanılama|Güncelleme|Sürüm|Çalışıyor|Bekliyor|Hata|Bitti|Açık|Kapalı|Ara|Ekle|Seç)\b/;

function visibleText(html: string): string {
  const text = html
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, "&")
    .replace(/\s+/g, " ")
    .trim();
  const attrs = Array.from(html.matchAll(/\b(?:aria-label|title|placeholder)="([^"]*)"/g), (m) => m[1]).join(" · ");
  return `${text} · ${attrs}`
    .replaceAll("Türkçe", "")
    // Vault şemasının sabit Türkçe dosya/bölüm adları (EN iskelette de aynı yapı anahtarları).
    .replaceAll("Yönetim - devir.md", "")
    .replaceAll("'Açık görevler'", "")
    .replaceAll("Şu an çalışan", "")
    .replaceAll("00-ozet/Beni tanı.md", "");
}

function render(name: string, el: unknown): string {
  try {
    return visibleText(renderToStaticMarkup(el as never));
  } catch (e) {
    throw new Error(`${name} render failed: ${(e as Error).message}`);
  }
}

describe("İngilizce modda sabit Türkçe metin kalmadı", () => {
  it("ana ekranlar TR karakteri ya da sabit TR sözcük içermez", () => {
    usePromptQueue.setState({ queues: { t1: { items: [{ id: "q1", text: "queued prompt" }], held: "stopped", editing: null, turns: 1 } } } as never);
    const screens: Array<[string, string]> = [];
    const add = (name: string, el: unknown) => screens.push([name, render(name, el)]);
    add("home", createElement(Home));
    add("settings:genel", createElement(Settings, { tab: "genel" }));
    add("settings:gorunum", createElement(Settings, { tab: "gorunum" }));
    add("settings:hesaplar", createElement(Settings, { tab: "hesaplar" }));
    add("settings:kasa", createElement(Settings, { tab: "kasa" }));
    add("settings:araclar", createElement(Settings, { tab: "araclar" }));
    add("settings:tanilama", createElement(Settings, { tab: "tanilama" }));
    add("settings:gelismis", createElement(Settings, { tab: "gelismis" }));
    add("projects", createElement(Projects));
    add("project", createElement(ProjectPage));
    add("limit", createElement(LimitPage));
    add("chiefs", createElement(Chiefs));
    add("routines", createElement(Routines));
    add("sohbet", createElement(Sohbet));
    add("terminals", createElement(Terminals));
    add("topbar", createElement(TopBar));
    add("sidebar", createElement(Sidebar));
    add("homehero", createElement(HomeHero, { activity: [] }));
    add("homestrips", createElement(HomeStrips, { activity: [] }));
    add("limitpill", createElement(LimitPill));
    add("taskboard", createElement(TaskBoard, { tasks: useStore.getState().tasks, now, empty: "Empty" }));
    add("templates", createElement(TemplateManagerBody, {
      items: [
        { id: "plan", label: "Projeyi planla", label_en: "Plan the project (read-only)", profile: "claude", where: "project", prompt: "oku", prompt_en: "read", builtin: true },
        { id: "u-1", label: "My template", profile: "claude", where: "chief", prompt: "my prompt", builtin: false },
      ],
      profiles: useStore.getState().profiles, onClose: () => {},
    }));
    add("worktree-create", createElement(WorktreeCreateDialog, { projectId: "p1", onClose: () => {} }));
    add("worktree-diff", createElement(WorktreeDiffDialog, { projectId: "p1", w: useStore.getState().details.p1!.git!.worktrees[0] as never, onClose: () => {} }));
    add("prompt-queue", createElement(PromptQueueList, { terminalId: "t1", canSend: true, onFail: () => {} }));
    add("bildirimler", createElement(Bildirimler));
    useStore.setState({ setupOpen: true });
    add("setup-dialog", createElement(SetupDialog));
    add("setup-wizard", createElement(SetupWizard, { status: null, onDismiss: () => {}, onCompleted: () => {} }));
    add("version-row", createElement(VersionRowView, { daemon: { daemon: "0.6.11", protocol: 1 } }));

    const leaks: string[] = [];
    for (const [name, text] of screens) {
      const m = TURKISH.exec(text);
      if (m) leaks.push(`${name}: Turkish character in "${text.slice(Math.max(0, m.index - 40), m.index + 40)}"`);
      const w = WORDS.exec(text);
      if (w) leaks.push(`${name}: Turkish word "${w[0]}" in "${text.slice(Math.max(0, w.index - 40), w.index + 40)}"`);
    }
    expect(leaks).toEqual([]);
  });
});
