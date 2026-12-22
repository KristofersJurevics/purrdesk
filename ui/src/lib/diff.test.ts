import { describe, expect, it } from "vitest";
import { MAX_LINE, parseDiff } from "./diff";

const HEAD = "diff --git a/f.txt b/f.txt\nindex 1..2 100644\n--- a/f.txt\n+++ b/f.txt\n";

describe("parseDiff", () => {
  it("eski ve yeni satır numaralarını ayrı sürdürür, ikinci parçada yeniden başlar", () => {
    const rows = parseDiff(`${HEAD}@@ -1,3 +1,3 @@ fn\n a\n-b\n+B\n c\n@@ -10 +10,2 @@\n x\n+y\n`);
    expect(rows.map((r) => [r.kind, r.oldNo, r.newNo, r.text])).toEqual([
      ["hunk", null, null, "@@ -1,3 +1,3 @@ fn"],
      ["ctx", 1, 1, "a"], ["del", 2, null, "b"], ["add", null, 2, "B"], ["ctx", 3, 3, "c"],
      ["hunk", null, null, "@@ -10 +10,2 @@"],
      ["ctx", 10, 10, "x"], ["add", null, 11, "y"],
    ]);
  });
  it("içeriği başlığa benzeyen satırlar içerik sayılır", () => {
    const rows = parseDiff(`${HEAD}@@ -1,2 +1,2 @@\n--- a/eski\n-@@ -1 +1 @@\n+++ b/yeni\n+diff --git\n`);
    expect(rows.slice(1).map((r) => [r.kind, r.text])).toEqual([
      ["del", "-- a/eski"], ["del", "@@ -1 +1 @@"], ["add", "++ b/yeni"], ["add", "diff --git"],
    ]);
  });
  it("dosya sonu notu numara almaz; kırpılmış diff çökmez", () => {
    const rows = parseDiff(`${HEAD}@@ -1 +1 @@\n-a\n\\ No newline at end of file\n+b\n`);
    expect(rows.map((r) => r.kind)).toEqual(["hunk", "del", "note", "add"]);
    expect(parseDiff(`${HEAD}@@ -1,900 +1,900 @@\n a\n-b`)).toHaveLength(3);
    expect(parseDiff("")).toEqual([]);
  });
  it("parça yoksa anlamlı başlık satırları kalır (kip değişimi, bağlantı notu)", () => {
    expect(parseDiff("diff --git a/x b/x\nold mode 100644\nnew mode 100755\n").map((r) => r.text)).toEqual(["old mode 100644", "new mode 100755"]);
    expect(parseDiff("(bağlantı: gösterilmiyor)").map((r) => r.text)).toEqual(["(bağlantı: gösterilmiyor)"]);
  });
  it("yön değiştiren gizli karakter görünür yazılır, çok uzun satır kısalır", () => {
    const rows = parseDiff(`@@ -0,0 +1,2 @@\n+a\u202Eb\tç\n+${"z".repeat(MAX_LINE + 50)}\n`);
    expect(rows[1].text).toBe("a⟨U+202E⟩b\tç");
    expect(rows[2].text).toHaveLength(MAX_LINE + 1);
  });
  it("yalnız satır sonu değiştiyse fark görünür; tümü CRLF ise işaret yok", () => {
    expect(parseDiff("@@ -1 +1 @@\n-a\r\n+a\n").map((r) => r.text).slice(1)).toEqual(["a␍", "a"]);
    expect(parseDiff("@@ -1 +1 @@\n-a\r\n+b\r\n").map((r) => r.text).slice(1)).toEqual(["a", "b"]);
  });
});
