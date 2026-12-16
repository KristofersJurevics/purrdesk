// Fırsat #5: sağlayıcı rozeti, filtresi ve TR/EN metinleri.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ProviderBadge, ProviderFilter } from "../components/History";
import {
  GECMIS_EN, GECMIS_TR, HISTORY_PROVIDERS, gecmisCopy, providerFilterOptions, providerLabel,
} from "../metin/gecmis";

describe("geçmiş sağlayıcı metinleri (TR/EN)", () => {
  it("filtre seçenekleri dört değer sunar ve dile göre çevrilir", () => {
    expect(HISTORY_PROVIDERS).toEqual(["claude", "codex", "opencode"]);
    expect(providerFilterOptions("tr")).toEqual([
      { value: "", label: "Tümü" },
      { value: "claude", label: "Claude" },
      { value: "codex", label: "Codex" },
      { value: "opencode", label: "OpenCode" },
    ]);
    expect(providerFilterOptions("en")[0]).toEqual({ value: "", label: "All" });
    expect(GECMIS_TR.filtreEtiket).toBe("Sağlayıcı filtresi");
    expect(GECMIS_EN.filtreEtiket).toBe("Provider filter");
    expect(gecmisCopy("tr").saglayiciRozetEtiket("Codex")).toBe("Sağlayıcı: Codex");
    expect(gecmisCopy("en").saglayiciRozetEtiket("Codex")).toBe("Provider: Codex");
    expect(gecmisCopy("tr").devamEdilemez).not.toBe(gecmisCopy("en").devamEdilemez);
  });

  it("sağlayıcı etiketi bilinen adları büyük harfle yazar, bilinmeyeni olduğu gibi korur", () => {
    expect(providerLabel("claude")).toBe("Claude");
    expect(providerLabel("CODEX")).toBe("Codex");
    expect(providerLabel("opencode")).toBe("OpenCode");
    expect(providerLabel("yeni-saglayici")).toBe("yeni-saglayici");
    expect(providerLabel(null, "tr")).toBe("Bilinmiyor");
    expect(providerLabel("", "en")).toBe("Unknown");
  });
});

describe("geçmiş sağlayıcı bileşenleri", () => {
  it("rozet sağlayıcı adını ve veri özniteliğini basar", () => {
    const html = renderToStaticMarkup(createElement(ProviderBadge, { provider: "opencode", lang: "tr" }));
    expect(html).toContain('data-provider="opencode"');
    expect(html).toContain(">OpenCode</span>");
    expect(html).toContain('title="Sağlayıcı: OpenCode"');
  });

  it("filtre seçili değeri aria-pressed ile bildirir; TR ve EN etiketleri kullanır", () => {
    const tr = renderToStaticMarkup(createElement(ProviderFilter, {
      value: "codex", onChange: () => undefined, lang: "tr",
    }));
    expect(tr).toContain('aria-label="Sağlayıcı filtresi"');
    expect(tr).toContain('data-active="true"');
    expect(tr).toContain("Tümü");
    expect(tr).not.toContain("All<");
    const en = renderToStaticMarkup(createElement(ProviderFilter, {
      value: "", onChange: () => undefined, lang: "en",
    }));
    expect(en).toContain('aria-label="Provider filter"');
    expect(en).toContain(">All</button>");
  });
});
