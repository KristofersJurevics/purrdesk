// Dahili tarayıcı: açılış sürerken yazılan adres ve sekme değiştirip dönünce ikinci açılış.
import { describe, expect, it } from "vitest";
import { beginPageMount, endPageMount, isPageMounting, notePendingUrl } from "./bridge";

describe("sekme açılışı", () => {
  it("açılış sürerken yazılan son adres açılış bitince döner, bir kez", () => {
    beginPageMount("a");
    expect(isPageMounting("a")).toBe(true);
    notePendingUrl("a", "https://bir.example/");
    notePendingUrl("a", "https://iki.example/");
    expect(endPageMount("a")).toBe("https://iki.example/");
    expect(isPageMounting("a")).toBe(false);
    expect(endPageMount("a")).toBeNull();
  });

  it("açılış yokken yazılan adres saklanmaz: ilk açılış zaten o adresle yapılır", () => {
    notePendingUrl("b", "https://bir.example/");
    beginPageMount("b");
    expect(endPageMount("b")).toBeNull();
  });
});
