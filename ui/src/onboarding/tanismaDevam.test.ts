// "Tanışma yarım kaldı" kartı: kullanıcı kapattıysa sonraki açılışlarda dönmez; "devam et" kapatma sayılmaz.
// @vitest-environment jsdom
import { fireEvent, render } from "@testing-library/react";
import { createElement } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const setSetting = vi.fn(async (..._a: unknown[]) => undefined);
vi.mock("../app/actions/sessionActions", async (orig) => ({ ...(await orig<object>()), setSetting }));
const { decideTanismaFlow, LOCAL_TANISMA_RESUME_DISMISSED, TANISMA_RESUME_DISMISSED_KEY } = await import("./logic");
const { TanismaNudge } = await import("./TanismaNudge");

const base = {
  loaded: true, settings: { tanisma_durum: "devam_ediyor" } as Record<string, unknown>, localCandidate: true,
  localInviteSeen: false, localIntro: true, localResumeDismissed: false,
};

beforeEach(() => { localStorage.clear(); setSetting.mockClear(); });

describe("yarım kalan Tanışma kartı", () => {
  it("kapatılmadıysa gösterilir; daemon ayarı ya da yerel bayrak varsa gösterilmez", () => {
    expect(decideTanismaFlow(base)).toBe("resume_banner");
    expect(decideTanismaFlow({ ...base, settings: { ...base.settings, [TANISMA_RESUME_DISMISSED_KEY]: true } })).toBe("none");
    expect(decideTanismaFlow({ ...base, localResumeDismissed: true })).toBe("none");
  });
  it("'Şimdi değil' kalıcı yazılır", () => {
    const onHide = vi.fn();
    const ui = render(createElement(TanismaNudge, { kind: "resume_banner", onHide, lang: "tr" }));
    fireEvent.click(ui.getByRole("button", { name: "Şimdi değil" }));
    expect(onHide).toHaveBeenCalled();
    expect(localStorage.getItem(LOCAL_TANISMA_RESUME_DISMISSED)).not.toBeNull();
    expect(setSetting).toHaveBeenCalledWith(TANISMA_RESUME_DISMISSED_KEY, true);
    ui.unmount();
  });
  it("'Kaldığın yerden devam et' kapatma sayılmaz", () => {
    const ui = render(createElement(TanismaNudge, { kind: "resume_banner", onHide: vi.fn(), lang: "tr" }));
    fireEvent.click(ui.getByRole("button", { name: "Kaldığın yerden devam et" }));
    expect(localStorage.getItem(LOCAL_TANISMA_RESUME_DISMISSED)).toBeNull();
    expect(setSetting).not.toHaveBeenCalledWith(TANISMA_RESUME_DISMISSED_KEY, true);
    ui.unmount();
  });
});
