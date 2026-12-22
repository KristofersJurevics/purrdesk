import { afterEach, expect, it } from "vitest";
import { sablonBaslik, sablonEtiket, sablonIstem } from "../metin/sablon";
import type { LaunchTemplate } from "./protocol.gen";
import { resetLangCache } from "./dil";

afterEach(() => resetLangCache());

const YERLESIK: LaunchTemplate = {
  id: "projeyi-planla", label: "Projeyi planla (salt-okunur)", label_en: "Plan the project (read-only)",
  profile: "claude-plan-ilk", where: "project", role: "plan", builtin: true,
  prompt: "Yalnızca oku ve planla: {proje}.", prompt_en: "Read and plan only: {proje}.",
};
const KULLANICI: LaunchTemplate = {
  id: "u-1", label: "Benim şablonum", profile: "claude-ilk", where: "project",
  prompt: "kendi istemim", builtin: false,
};

it("yerleşik şablon İngilizce modda İngilizce ad ve istem kullanır", () => {
  expect(sablonEtiket(YERLESIK, "en")).toBe("Plan the project (read-only)");
  expect(sablonIstem(YERLESIK, "en")).toBe("Read and plan only: {proje}.");
  expect(sablonBaslik(YERLESIK, null, "en")).toBe("[Plan] Plan the project (read-only) — Read and plan only: {proje}.");
});

it("Türkçe modda ve kullanıcı şablonunda kullanıcının metnine dokunulmaz", () => {
  expect(sablonEtiket(YERLESIK, "tr")).toBe("Projeyi planla (salt-okunur)");
  expect(sablonEtiket(KULLANICI, "en")).toBe("Benim şablonum");
  expect(sablonIstem(KULLANICI, "en")).toBe("kendi istemim");
});
