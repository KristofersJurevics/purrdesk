import { describe, expect, it } from "vitest";
import { foldSearch } from "./format";

describe("foldSearch", () => {
  it("ı/i farkını ve büyük harfi yok sayar", () => {
    expect(foldSearch("Ideas").includes(foldSearch("ide"))).toBe(true);
    expect(foldSearch("IŞIK").includes(foldSearch("ışık"))).toBe(true);
    expect(foldSearch("İstanbul").includes(foldSearch("ist"))).toBe(true);
    expect(foldSearch("Masa")).toBe("masa");
  });
});
