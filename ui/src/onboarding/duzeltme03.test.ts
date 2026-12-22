// Denetim 03: tur/tanışma sırası, yarıda kalan tanıtım, İngilizce arayüz metinleri.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { resetLangCache } from "../lib/dil";
import { installLabel } from "../lib/setup";
import { introPlan, tanismaNudgeWaiting } from "./logic";
import { TanismaNudge } from "./TanismaNudge";

afterEach(() => { vi.unstubAllGlobals(); resetLangCache(); });

describe("B6: yarım Tanışma'da tur bekler", () => {
  it("devam/davet kartı görünürken tur başlamaz, 'Şimdi değil' sonrası başlayabilir", () => {
    expect(tanismaNudgeWaiting("resume_banner", false)).toBe(true);
    expect(tanismaNudgeWaiting("gentle_invite", false)).toBe(true);
    expect(tanismaNudgeWaiting("resume_banner", true)).toBe(false);
    expect(tanismaNudgeWaiting("none", false)).toBe(false);
  });
});

describe("B17: yarıda kapatılan tanıtım yeniden oynar", () => {
  it("tanıtım bitmediyse (yalnız aday bayrağı varsa) 'existing' sayılmaz", () => {
    const settings = { ui_state: {} };
    expect(introPlan({ loaded: true, settings, localIntro: false, candidate: true })).toBe("intro");
    expect(introPlan({ loaded: true, settings, localIntro: false, candidate: false })).toBe("existing");
    expect(introPlan({ loaded: true, settings: { ilk_acilis_goruldu: true }, localIntro: false, candidate: true })).toBe("seen");
  });
});

describe("B7/B8: İngilizce arayüz", () => {
  it("Kur etiketi ve Tanışma kartı İngilizce", () => {
    vi.stubGlobal("window", { localStorage: { getItem: () => "en" } });
    resetLangCache();
    expect(installLabel(null, ["claude"])).toBe("Install");
    const html = renderToStaticMarkup(createElement(TanismaNudge, { kind: "resume_banner", onHide: () => {} }));
    expect(html).not.toContain("Şimdi değil");
    expect(html).toContain("Not now");
  });
});
