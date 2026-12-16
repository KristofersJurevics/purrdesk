// OpenCode sağlayıcısı: hesap/ajan yardımcıları, başlık ayrıştırma, Limit sayfası ve Ayarlar görünümü.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { AccountSummary, ProfileSummary } from "./protocol.gen";
import { useStore } from "./store";
import {
  ADDABLE_TOOLS, loginProfileFor, loginStatus, profileTool, profileUnavailable, TOOL_LABEL,
} from "./accounts";
import { formatToolName, parseTerminalTitle } from "./agents";
import { WIZARD_TOOL_LABEL } from "./setup";
import { AGENTS } from "../components/Launch";

const OC: AccountSummary = {
  id: "opencode-ana", label: "Ana", tool: "opencode", order: 1,
  uses_home_config: true, launch_default: true, logged_in: null,
};

describe("OpenCode yardımcıları", () => {
  it("etiket ve profil eşlemesi opencode ve opencode-* profillerini tanır", () => {
    expect(TOOL_LABEL.opencode).toBe("OpenCode");
    expect(profileTool("opencode")).toBe("opencode");
    expect(profileTool("opencode-ilk")).toBe("opencode");
    expect(profileTool("opencode-giris")).toBe("opencode");
    expect(profileTool("olmayan")).toBeNull();
    expect(ADDABLE_TOOLS).toContain("opencode");
  });

  it("giriş profili opencode-giris; yoksa ya da komut yoksa pwsh", () => {
    const profs: ProfileSummary[] = [
      { name: "pwsh", label: "PowerShell" },
      { name: "opencode-giris", label: "OpenCode (giriş)" },
    ];
    expect(loginProfileFor("opencode", profs)).toBe("opencode-giris");
    const gone = profs.map((p) => (p.name === "opencode-giris" ? { ...p, available: false } : p));
    expect(loginProfileFor("opencode", gone)).toBe("pwsh");
    expect(loginProfileFor("opencode", [])).toBe("pwsh");
  });

  it("OpenCode kurulu değilse profil pasif ve ipucu var; eski daemon'da profil yok ipucu", () => {
    expect(profileUnavailable([{ name: "opencode", label: "OpenCode", available: false }], "opencode"))
      .toContain("bulunamadı");
    expect(profileUnavailable([], "opencode")).toContain("tanımlı değil");
    expect(profileUnavailable([{ name: "opencode", label: "OpenCode", available: true }], "opencode")).toBeNull();
  });

  it("giriş durumu opencode için asla yanlış rozet göstermez", () => {
    expect(loginStatus({ tool: "opencode", logged_in: null }))
      .toMatchObject({ text: "Belirsiz", state: "unknown", canLogin: true, action: "Girişi dene" });
    expect(loginStatus({ tool: "opencode", logged_in: true }).text).toBe("Girişli");
    expect(loginStatus({ tool: "opencode", logged_in: false }).text).toBe("Giriş yok");
  });

  it("başlık ayrıştırma OpenCode ve opencode-ilk profillerini tanır", () => {
    expect(formatToolName("opencode")).toBe("OpenCode");
    expect(parseTerminalTitle("OpenCode")).toEqual({ tool: "OpenCode", customTitle: null });
    expect(parseTerminalTitle("opencode · Masa")).toEqual({ tool: "OpenCode", customTitle: "Masa" });
    expect(parseTerminalTitle("opencode-giris")).toEqual({ tool: "OpenCode", customTitle: null });
  });

  it("başlatma listesinde OpenCode var", () => {
    expect(AGENTS.map((a) => a.profile)).toContain("opencode");
    expect(WIZARD_TOOL_LABEL.opencode).toBe("OpenCode");
  });
});

function syncStore(patch: Record<string, unknown>) {
  useStore.setState(patch);
  Object.assign(useStore.getInitialState(), useStore.getState());
}

describe("OpenCode arayüz görünümü", () => {
  it("Limit sayfası OpenCode hesabında çökmez, bilinmiyor gösterir", async () => {
    syncStore({ accounts: [OC], selectedAccounts: {}, limit: null, quota: null });
    const { LimitPage } = await import("../views/panel/LimitPage");
    const html = renderToStaticMarkup(createElement(LimitPage));
    expect(html).toContain('data-testid="opencode-limit"');
    expect(html).toContain("bilinmiyor");
    expect(html).toContain("1 hesap");
    expect(html).toContain("OpenCode kullanım yüzdesi bildirmiyor");
    expect(html).toContain("Ana");
  });

  it("Ayarlar hesap ekle listesinde OpenCode seçeneği, belirsiz rozet ve terminal notu var", async () => {
    syncStore({ accounts: [OC], terminals: [], settings: {}, selectedAccounts: {} });
    const { Settings } = await import("../views/settings/Settings");
    const { ADD_HINT } = await import("../views/settings/AccountsSection");
    const html = renderToStaticMarkup(createElement(Settings, { tab: "hesaplar" as const }));
    expect(html).toContain('<option value="opencode">OpenCode</option>');
    expect(html).toContain("OpenCode");
    expect(html).toContain("Girişi dene");
    expect(ADD_HINT.opencode).toContain("yalnız terminalde izlenir");
  });

  it("Komut paleti opencode kurulu değilken OpenCode komutlarını pasifleştirir", async () => {
    const profiles = [
      { name: "pwsh", label: "PowerShell" },
      { name: "opencode", label: "OpenCode", available: false },
    ];
    syncStore({
      paletteOpen: true, profiles, projects: [], terminals: [], browserPages: [], projectId: null,
      settings: {}, accounts: [OC], history: [],
    });
    const { Palette } = await import("../components/Palette");
    const html = renderToStaticMarkup(createElement(Palette));
    const i = html.indexOf('id="pc-a.opencode"');
    expect(i).toBeGreaterThanOrEqual(0);
    expect(html.slice(i, i + 220)).toContain('aria-disabled="true"');
    expect(html.slice(i, i + 220)).toContain("bulunamadı");
    syncStore({ profiles: [{ name: "opencode", label: "OpenCode", available: true }] });
    const html2 = renderToStaticMarkup(createElement(Palette));
    const j = html2.indexOf('id="pc-a.opencode"');
    expect(j).toBeGreaterThanOrEqual(0);
    expect(html2.slice(j, j + 220)).not.toContain('aria-disabled="true"');
  });
});
