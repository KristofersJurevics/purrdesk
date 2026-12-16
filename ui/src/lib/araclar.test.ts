import { describe, expect, it } from "vitest";
import { araclarCopy } from "../metin/araclar";
import { findTool, isAbsoluteDir, mcpAyrilabilir, mcpBaglanabilir, parseArgsText, parseListText, planExpired, toolUsable } from "./araclar";
import type { ExternalToolList } from "./protocol.gen";

const list: ExternalToolList = {
  tools: [
    { name: "fastsh", label: "fastsh", state: "kurulu", version: "1.4.3", path: "C:\\A\\fastsh.exe", url: "https://x", min_version: "1.4.0" },
    { name: "obscura", label: "Obscura", state: "dogrulanamadi", version: null, path: "C:\\A\\obscura.exe", url: "https://x", min_version: "0.2.9" },
    { name: "pmd", label: "pmd", state: "eski", version: null, path: "C:\\A\\pmd.exe", url: "https://x", min_version: null },
  ],
  fastsh_links: [], fastsh_detach_scoped: false, headless_read_enabled: false, obscura_serve: false,
  pmd_style_custom: false, export_dir: "",
};

describe("araclar yardımcıları", () => {
  it("yalnız kurulu/eski ve yolu olan araç kullanılabilir", () => {
    expect(toolUsable(findTool(list, "fastsh"))).toBe(true);
    expect(toolUsable(findTool(list, "pmd"))).toBe(true);
    expect(toolUsable(findTool(list, "obscura"))).toBe(false);
    expect(toolUsable(findTool(null, "pmd"))).toBe(false);
  });

  it("klasör tam yol olmalı (boşluk ve Türkçe karakter serbest)", () => {
    expect(isAbsoluteDir("C:\\Kullanıcılar\\çıktı klasörü")).toBe(true);
    expect(isAbsoluteDir("  D:/notlar ")).toBe(true);
    for (const bad of ["\\\\sunucu\\pay", "//sunucu/pay", "\\/sunucu/pay", "/\\sunucu/pay", "\\\\?\\C:\\vault", "\\\\.\\C:\\x", "C:\\a\0b"]) {
      expect(isAbsoluteDir(bad)).toBe(false);
    }
    expect(isAbsoluteDir("göreli\\yol")).toBe(false);
    expect(isAbsoluteDir("")).toBe(false);
    expect(isAbsoluteDir("C:")).toBe(false);
  });

  it("plan süresi dolunca onay kapanır", () => {
    expect(planExpired({ expires_at: 1000 }, 999)).toBe(false);
    expect(planExpired({ expires_at: 1000 }, 1000)).toBe(true);
  });

  it("TR ve EN metinleri aynı anahtarlara sahip; güvenlik uyarısı sed -i içerir", () => {
    const tr = araclarCopy("tr");
    const en = araclarCopy("en");
    expect(Object.keys(tr).sort()).toEqual(Object.keys(en).sort());
    expect(Object.keys(tr.durum).sort()).toEqual(Object.keys(en.durum).sort());
    expect(tr.fastshUyari).toContain("sed -i");
    expect(en.fastshUyari).toContain("sed -i");
    expect(en.sekme).toBe("Tools");
    expect(araclarCopy("en-US").sekme).toBe("Tools");
    expect(araclarCopy("de-DE").sekme).toBe("Tools");
    expect(araclarCopy("tr-TR").sekme).toBe("Araçlar");
    expect(tr.pdfTamam(2, "C:\\x.pdf")).toContain("C:\\x.pdf");
  });

  it("MCP hedef durumuna göre bağla/ayır düğmeleri: bozuk dosyaya dokunulmaz", () => {
    expect(mcpBaglanabilir({ durum: "bagli_degil" })).toBe(true);
    expect(mcpBaglanabilir({ durum: "bayat" })).toBe(true);
    expect(mcpBaglanabilir({ durum: "bagli" })).toBe(false);
    expect(mcpBaglanabilir({ durum: "bozuk" })).toBe(false);
    expect(mcpAyrilabilir({ durum: "bagli" })).toBe(true);
    expect(mcpAyrilabilir({ durum: "bayat" })).toBe(true);
    expect(mcpAyrilabilir({ durum: "bagli_degil" })).toBe(false);
    expect(mcpAyrilabilir({ durum: "bozuk" })).toBe(false);
  });

  it("MCP metinleri TR/EN aynı anahtarlara sahip; deneysel not ve bozuk durum tanımlı", () => {
    const tr = araclarCopy("tr");
    const en = araclarCopy("en");
    expect(Object.keys(tr.mcpDurum).sort()).toEqual(Object.keys(en.mcpDurum).sort());
    expect(tr.mcpDurum.bozuk).toContain("dokunulmadı");
    expect(en.mcpDeneyselNot).toContain("Codex");
    expect(tr.mcpOzetBaslik("Claude Code", true)).toContain("bağlama");
    expect(en.mcpOzetBaslik("Claude Code", false)).toContain("unlink");
    expect(en.mcpGuncelle).toBe("Update");
  });

  it("dış MCP yardımcıları: argüman satırları ve env/araç listesi ayrıştırma; TR/EN metinler eşleşir", () => {
    expect(parseArgsText("--a\r\n  --b  \n\n\"x y\"")).toEqual(["--a", "--b", "\"x y\""]);
    expect(parseListText("SAFE_DIR, OTHER ,, SAFE_DIR\nX")).toEqual(["SAFE_DIR", "OTHER", "X"]);
    const tr = araclarCopy("tr");
    const en = araclarCopy("en");
    expect(Object.keys(tr.disMcpTestDurum).sort()).toEqual(Object.keys(en.disMcpTestDurum).sort());
    expect(tr.disMcpNot).toContain("token");
    expect(en.disMcpNot.toLowerCase()).toContain("environment");
    expect(tr.disMcpBaslik).toBe("Dış MCP sunucuları");
    expect(en.disMcpBaslik).toBe("External MCP servers");
  });
});
