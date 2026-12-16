// 0.5.0 rol/izin şablonları: gerçek masa.toml requires/plan_mode, rol etiketi/ipucu (TR/EN), rol–profil uyumu,
// hesap çözümleme, pasif düğme + ipucu, şablon yöneticisi ve palet.
import { readFileSync } from "node:fs";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { requestMock } = vi.hoisted(() => ({ requestMock: vi.fn(() => Promise.resolve({ items: [] as unknown[] })) }));
vi.mock("../app/connection", () => ({ client: { request: requestMock } }));

import { TemplateChips, TemplateManagerBody, loadTemplates, templateAccountFor, useTemplateStore } from "../components/Templates";
import { Palette } from "../components/Palette";
import type { AccountSummary, LaunchTemplate, ProfileSummary, Project } from "./protocol.gen";
import { useStore } from "./store";
import {
  SABLON_ROLLER, sablonBaslik, sablonGirisGerekli, sablonPaletHint, sablonPlanProfiliYok, sablonProfilEngeli,
  sablonRolEtiket, sablonRolIpucu, sablonRolPlanGerektirir, sablonRolYok, sablonSefKlasoru, sablonUygunProfiller,
} from "../metin/sablon";

interface RawProfile { requires?: string; planMode: boolean; firstPrompt: boolean }

function parseMasaToml(): Record<string, RawProfile> {
  const text = readFileSync(new URL("../../../masa.toml", import.meta.url), "utf8");
  const out: Record<string, RawProfile> = {};
  let cur: string | null = null;
  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim();
    const head = /^\[profiles\.([a-z0-9-]+)\]$/.exec(line);
    if (head) {
      cur = head[1];
      out[cur] = { planMode: false, firstPrompt: false };
      continue;
    }
    if (line.startsWith("[")) { cur = null; continue; }
    if (!cur) continue;
    const req = /^requires\s*=\s*"([^"]+)"/.exec(line);
    if (req) out[cur].requires = req[1];
    if (/^args\s*=/.test(line)) {
      out[cur].planMode = /--permission-mode(?:=|\s+)plan\b|--mode(?:=|\s+)plan\b/.test(line);
      out[cur].firstPrompt = line.includes("MASA_FIRST_PROMPT");
    }
  }
  return out;
}

const RAW_TOML = parseMasaToml();

/** which hiçbir komutu bulamadığında daemon'ın döndüreceği özet: requires'lı profiller pasif. */
const PROFILES_NO_PATH: ProfileSummary[] = Object.entries(RAW_TOML).map(([name, r]) => ({
  name, label: name, available: !r.requires, first_prompt: r.firstPrompt, plan_mode: r.planMode,
}));

const PROFILES: ProfileSummary[] = [
  { name: "claude-plan-ilk", label: "Claude (plan)", available: true, first_prompt: true, plan_mode: true },
  { name: "claude-plan-surdur", label: "Claude (plan, sürdür)", available: true, first_prompt: true, plan_mode: true },
  { name: "agy-plan-ilk", label: "Antigravity (plan)", available: false, first_prompt: true, plan_mode: true },
  { name: "claude-ilk", label: "Claude (ilk mesaj)", available: true, first_prompt: true, plan_mode: false },
  { name: "pwsh", label: "PowerShell", available: true, first_prompt: false, plan_mode: false },
];

const TPL: LaunchTemplate = {
  id: "projeyi-planla", label: "Projeyi planla (salt-okunur)", profile: "claude-plan-ilk",
  where: "project", prompt: "Yalnızca oku ve planla.", role: "plan", builtin: true,
};

const mkProj = (id: string): Project => ({
  id, name: "Masa", status: "aktif", phase: null, next_action: null, updated: "2026-12-16", folder: "C:/code/masa", workers: [],
});

describe("gerçek masa.toml requires ve plan_mode", () => {
  it("claude/agy profilleri requires taşır; which yokken pasif ve engel ipucu verir", () => {
    expect(RAW_TOML["claude-ilk"].requires).toBe("claude");
    expect(RAW_TOML["claude-plan-ilk"].requires).toBe("claude");
    expect(RAW_TOML["claude-plan-surdur"].requires).toBe("claude");
    expect(RAW_TOML["agy-plan-ilk"].requires).toBe("agy");
    expect(RAW_TOML["claude-plan-ilk"].planMode).toBe(true);
    expect(RAW_TOML["claude-plan-surdur"].planMode).toBe(true);
    expect(RAW_TOML["agy-plan-ilk"].planMode).toBe(true);
    expect(RAW_TOML["claude-ilk"].planMode).toBe(false);
    const by = Object.fromEntries(PROFILES_NO_PATH.map((p) => [p.name, p]));
    expect(by["claude-plan-ilk"].available).toBe(false);
    expect(by["claude-ilk"].available).toBe(false);
    expect(by["agy-plan-ilk"].available).toBe(false);
    expect(by["pwsh"].available).toBe(true);
    expect(sablonProfilEngeli("claude-plan-ilk", PROFILES_NO_PATH, "tr")).toContain("komutu bulunamadı");
    expect(sablonProfilEngeli("agy-plan-ilk", PROFILES_NO_PATH, "en")).toContain("command not found");
  });
});

describe("rol şablonu metinleri TR/EN", () => {
  it("üç rol etiketi ve ipucu iki dilde tanımlı", () => {
    expect(SABLON_ROLLER).toEqual(["plan", "uygula", "incele"]);
    expect(SABLON_ROLLER.map((r) => sablonRolEtiket(r, "tr"))).toEqual(["Plan", "Uygula", "İncele"]);
    expect(SABLON_ROLLER.map((r) => sablonRolEtiket(r, "en"))).toEqual(["Plan", "Apply", "Review"]);
    expect(sablonRolIpucu("plan", "tr")).toContain("Salt-okunur");
    expect(sablonRolIpucu("plan", "en")).toContain("Read-only");
    expect(sablonRolYok("tr")).toBe("Rol yok");
    expect(sablonRolYok("en")).toBe("No role");
    expect(sablonPlanProfiliYok("tr")).toContain("plan modlu");
    expect(sablonPlanProfiliYok("en")).toContain("plan-mode");
    expect(sablonPaletHint("tr")).toBe("şablon");
    expect(sablonPaletHint("en")).toBe("template");
    expect(sablonSefKlasoru("tr")).toBe("Şef klasörü");
    expect(sablonSefKlasoru("en")).toBe("Chief folder");
    expect(sablonGirisGerekli("Ana", "tr")).toBe("Ana: giriş yapılmamış");
    expect(sablonGirisGerekli("Ana", "en")).toBe("Ana: not signed in");
  });

  it("eksik/pasif profil ve rol–profil uyumsuzluğu engel ipucu verir; boş profil listesi engellemez", () => {
    expect(sablonProfilEngeli("claude-plan-ilk", PROFILES, "tr", "plan")).toBeNull();
    expect(sablonProfilEngeli("agy-plan-ilk", PROFILES, "tr", "incele")).toContain("Antigravity (plan)");
    expect(sablonProfilEngeli("agy-plan-ilk", PROFILES, "en", "incele")).toContain("command not found");
    expect(sablonProfilEngeli("yok-plan", PROFILES, "tr", "plan")).toContain("tanımlı değil");
    expect(sablonProfilEngeli("yok-plan", PROFILES, "en")).toContain("not defined");
    expect(sablonProfilEngeli("claude-ilk", PROFILES, "tr", "plan")).toContain("plan modlu");
    expect(sablonProfilEngeli("claude-ilk", PROFILES, "en", "incele")).toContain("plan-mode");
    expect(sablonProfilEngeli("claude-ilk", PROFILES, "tr", "uygula")).toBeNull();
    expect(sablonProfilEngeli("claude-ilk", PROFILES, "tr", null)).toBeNull();
    expect(sablonProfilEngeli("claude-plan-ilk", [], "tr", "plan")).toBeNull();
  });

  it("başlık rol etiketini ve engeli taşır", () => {
    expect(sablonBaslik(TPL, null, "tr")).toBe("[Plan] Projeyi planla (salt-okunur) — Yalnızca oku ve planla.");
    expect(sablonBaslik(TPL, "Claude komutu bulunamadı", "en")).toContain("[Plan] Projeyi planla");
    expect(sablonBaslik({ ...TPL, role: null, prompt: "" }, null, "tr")).toBe("Projeyi planla (salt-okunur)");
  });

  it("plan/incele rolleri yalnız plan modlu profilleri kullanır; uygula/rolsüz hepsi", () => {
    expect(sablonRolPlanGerektirir("plan")).toBe(true);
    expect(sablonRolPlanGerektirir("incele")).toBe(true);
    expect(sablonRolPlanGerektirir("uygula")).toBe(false);
    expect(sablonUygunProfiller("plan", PROFILES).map((p) => p.name)).toEqual(["claude-plan-ilk", "claude-plan-surdur", "agy-plan-ilk"]);
    expect(sablonUygunProfiller("incele", PROFILES).every((p) => p.plan_mode === true)).toBe(true);
    expect(sablonUygunProfiller("uygula", PROFILES)).toHaveLength(PROFILES.length);
    expect(sablonUygunProfiller("", PROFILES)).toHaveLength(PROFILES.length);
    expect(sablonUygunProfiller("plan", [])).toEqual([]);
  });
});

function syncStore(patch: Record<string, unknown>) {
  useStore.setState(patch);
  Object.assign(useStore.getInitialState(), useStore.getState());
}

function syncTemplates(items: LaunchTemplate[], loaded = true) {
  const next = { items, loaded, failed: false };
  useTemplateStore.setState(next);
  Object.assign(useTemplateStore.getInitialState(), useTemplateStore.getState());
}

beforeEach(() => {
  requestMock.mockClear();
  syncStore({
    profiles: PROFILES, accounts: [], selectedAccounts: {}, projects: [mkProj("masa")], projectId: "masa", paletteOpen: false,
  });
  syncTemplates([], false);
});

describe("şablon arayüzü rol rozeti, pasiflik ve hesap", () => {
  it("uygun profilde düğme açık, rol rozeti görünür; profili olmayan/pasif/uyumsuz şablon pasif + ipucu", () => {
    const items: LaunchTemplate[] = [
      TPL,
      { ...TPL, id: "projeyi-incele", label: "Projeyi incele (plan modu)", profile: "agy-plan-ilk", role: "incele" },
      { ...TPL, id: "plani-uygula", label: "Uygula (onaylı plan)", profile: "claude-ilk", role: "uygula" },
      { ...TPL, id: "sahte-plan", label: "Sahte plan", profile: "claude-ilk", role: "plan" },
      { ...TPL, id: "yok-profil", label: "Yok", profile: "claude-plan-yok", role: "plan" },
    ];
    syncTemplates(items);
    const html = renderToStaticMarkup(createElement(TemplateChips, { target: { kind: "project", projectId: "masa" } }));
    expect(html).toContain('data-role="plan"');
    expect(html).toContain('data-role="incele"');
    expect(html).toContain('data-role="uygula"');
    expect(html).toContain(sablonRolEtiket("plan"));
    expect(html).toContain(sablonRolEtiket("incele"));
    expect(html).toContain(sablonRolEtiket("uygula"));
    // agy-plan-ilk pasif; claude-ilk profili plan rolüne uyumsuz; yok-profil tanımsız → 3 engelli
    expect(html.match(/data-blocked="true"/g)?.length).toBe(3);
    expect(html).toContain("Antigravity (plan)");
    expect(html).toContain("plan modlu");
    expect(html).toContain("tanımlı değil");
    // claude-plan-ilk açık: data-blocked almadı ve disabled değil
    const planButton = html.split("<button").find((s) => s.includes('data-role="plan"') && s.includes("Projeyi planla"));
    expect(planButton).toBeDefined();
    expect(planButton).not.toContain("disabled");
    expect(planButton).toContain(`[${sablonRolEtiket("plan")}] Projeyi planla`);
    // B7: pasif düğmede iç rozetin title'ı kaldırıldı (engel sebebi düğme title'ında kalır)
    const blockedBtn = html.split("<button").find((s) => s.includes('data-blocked="true"'));
    expect(blockedBtn).toBeDefined();
    expect(blockedBtn).not.toMatch(/<span class="tpl-role" data-role="[a-z]+" title=/);
  });

  it("şablon yöneticisi rol rozetini, rol seçimini ve uyumsuz profil engelini gösterir", () => {
    const html = renderToStaticMarkup(createElement(TemplateManagerBody, {
      items: [TPL, { ...TPL, id: "u-1", label: "Benim", profile: "claude", builtin: false, role: null }],
      profiles: PROFILES,
      onClose: () => {},
    }));
    expect(html).toContain('data-role="plan"');
    expect(html).toContain('aria-label="Şablon rolü"');
    expect(html).toContain(`>${sablonRolYok()}</option>`);
    for (const r of SABLON_ROLLER) expect(html).toContain(`value="${r}"`);
    // rolsüz varsayılan seçimde tüm uygun profiller listelenir
    expect(html).toContain(">Claude (ilk mesaj)</option>");
    expect(html).toContain(">PowerShell</option>");
  });

  it("templateAccountFor seçili/varsayılan hesabı çözer ve girişi yoksa engeller", () => {
    const accounts: AccountSummary[] = [
      { id: "c1", label: "Ana", tool: "claude", order: 1, launch_default: true, logged_in: false },
      { id: "c2", label: "İkinci", tool: "claude", order: 2, logged_in: true },
    ];
    expect(templateAccountFor("claude-plan-ilk", accounts, {}, "tr")).toEqual({ accountId: "c1", blocked: sablonGirisGerekli("Ana", "tr") });
    expect(templateAccountFor("claude-plan-ilk", accounts, { claude: "c2" }, "tr")).toEqual({ accountId: "c2", blocked: null });
    expect(templateAccountFor("pwsh", accounts, {}, "tr")).toEqual({ accountId: null, blocked: null });
  });

  it("palet rol şablonlarını rozetiyle listeler, pasif profilde ve girişsiz hesapta engeller", () => {
    const accounts: AccountSummary[] = [{ id: "c1", label: "Ana", tool: "claude", order: 1, launch_default: true, logged_in: false }];
    syncTemplates([
      TPL,
      { ...TPL, id: "projeyi-incele", label: "Projeyi incele", profile: "agy-plan-ilk", role: "incele" },
    ]);
    syncStore({ paletteOpen: true, accounts });
    const html = renderToStaticMarkup(createElement(Palette));
    expect(html).toContain(`[${sablonRolEtiket("plan")}] Projeyi planla`);
    expect(html).toContain(`[${sablonRolEtiket("incele")}] Projeyi incele`);
    expect(html).toContain("aria-disabled=\"true\"");
    expect(html).toContain(sablonProfilEngeli("agy-plan-ilk", PROFILES) ?? "");
    expect(html).toContain(sablonGirisGerekli("Ana"));
  });

  it("başarısız yükleme sonrası loadTemplates(true) zorla yeniden dener", async () => {
    syncTemplates([], true);
    useTemplateStore.setState({ loaded: true, failed: true, items: [] });
    await loadTemplates();
    expect(requestMock).not.toHaveBeenCalled();
    await loadTemplates(true);
    expect(requestMock).toHaveBeenCalledWith("template.list", {});
  });
});
