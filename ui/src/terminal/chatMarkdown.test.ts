// Sohbet görünümü Markdown okuyucusu: bloklar ve satır içi biçim; HTML yorumlanmaz.
import { describe, expect, it } from "vitest";
import { parseBlocks, parseInline } from "./chatMarkdown";

describe("parseBlocks", () => {
  it("başlık, liste, sıralı liste, alıntı ve paragrafı ayırır", () => {
    const b = parseBlocks("# Özet\nİlk satır\nikinci satır\n\n- bir\n- iki\n  devam\n1. ilk\n2) ikinci\n> not");
    expect(b).toEqual([
      { kind: "h", level: 1, text: "Özet" },
      { kind: "p", text: "İlk satır\nikinci satır" },
      { kind: "ul", items: ["bir", "iki devam"] },
      { kind: "ol", items: ["ilk", "ikinci"], start: 1 },
      { kind: "quote", text: "not" },
    ]);
  });
  it("boş metin boş liste verir", () => {
    expect(parseBlocks("\n\n")).toEqual([]);
  });
});

describe("parseInline", () => {
  it("kod ve kalın parçaları ayırır, HTML'i düz metin bırakır", () => {
    expect(parseInline("a `x<b>` **çok** <img src=x>")).toEqual([
      { kind: "text", value: "a " },
      { kind: "code", value: "x<b>" },
      { kind: "text", value: " " },
      { kind: "bold", value: "çok" },
      { kind: "text", value: " <img src=x>" },
    ]);
  });
  it("kapanmamış işaret düz metin kalır", () => {
    expect(parseInline("`açık **yarım")).toEqual([{ kind: "text", value: "`açık **yarım" }]);
  });
});
