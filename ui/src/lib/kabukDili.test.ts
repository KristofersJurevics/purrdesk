// Tepsi menüsü ve kabuk iletişim kutuları arayüzün dilini `kabuk_dili` komutuyla öğrenir.
import { afterEach, expect, it, vi } from "vitest";
import { syncShellLang } from "./daemon";

afterEach(() => vi.unstubAllGlobals());

it("çözülmüş arayüz dilini kabuğa bildirir", async () => {
  const invoke = vi.fn().mockResolvedValue(null);
  vi.stubGlobal("window", { __TAURI_INTERNALS__: { invoke } });
  await syncShellLang("en");
  expect(invoke).toHaveBeenCalledExactlyOnceWith("kabuk_dili", { lang: "en" });
});

it("Tauri dışında ve komutu bilmeyen eski kabukta hata fırlatmaz", async () => {
  vi.stubGlobal("window", {});
  await expect(syncShellLang("tr")).resolves.toBeUndefined();
  vi.stubGlobal("window", { __TAURI_INTERNALS__: { invoke: vi.fn().mockRejectedValue(new Error("unknown command")) } });
  await expect(syncShellLang("tr")).resolves.toBeUndefined();
});
