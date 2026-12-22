// @vitest-environment jsdom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Bildirimler } from "../Bildirimler";
import { BILDIRIM_SURE_MS, bilgi, bildirimEkle } from "../../lib/bildirim";
import { useStore } from "../../lib/store";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
let host: HTMLElement;
let root: Root;
const goster = (m: string) => act(() => useStore.getState().set({ notice: m }));
const ilerle = (ms: number) => act(() => { vi.advanceTimersByTime(ms); });
const kartlar = () => [...host.querySelectorAll(".bildirim-metin")].map((x) => x.textContent);

beforeEach(() => {
  vi.useFakeTimers();
  useStore.getState().set({ notice: "" });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  act(() => root.render(createElement(Bildirimler)));
});
afterEach(() => { act(() => root.unmount()); host.remove(); vi.useRealTimers(); });

describe("bildirim yığını", () => {
  it("en çok üç kart, yenisi önde; aynı metin yeni kart açmaz", () => {
    for (const m of ["a", "b", "c", "d"]) goster(m);
    expect(kartlar()).toEqual(["d", "c", "b"]);
    goster("b");
    expect(kartlar()).toEqual(["b", "d", "c"]);
    expect(bildirimEkle([], "  ", 1)).toEqual([]);
  });

  it("canlı bölge tektir ve yalnız son metni taşır", () => {
    goster("ilk"); goster("ikinci");
    const uyari = host.querySelectorAll('[role="alert"]');
    expect(uyari).toHaveLength(1);
    expect(uyari[0].textContent).toBe("ikinci");
  });

  it("hata/uyarı bildirimi süre dolunca kapanmaz; yalnız kullanıcı kapatır", () => {
    goster("disk yazılamadı");
    ilerle(BILDIRIM_SURE_MS * 10);
    expect(kartlar()).toEqual(["disk yazılamadı"]);
    expect(useStore.getState().notice).toBe("disk yazılamadı");
    act(() => host.querySelector<HTMLButtonElement>(".bildirim button")!.click());
    ilerle(200);
    expect(kartlar()).toEqual([]);
  });

  it("sınır aşılınca hata değil, en eski bilgi iletisi düşer", () => {
    goster("hata"); goster(bilgi("b1")); goster(bilgi("b2")); goster(bilgi("b3"));
    expect(kartlar()).toEqual(["b3", "b2", "hata"]);
  });

  it("bilgi iletisi süre dolunca kapanır ve notice temizlenir; üstüne gelince süre durur", () => {
    goster(bilgi("bekle"));
    ilerle(BILDIRIM_SURE_MS - 1000);
    act(() => { host.querySelector(".bildirimler")!.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })); });
    ilerle(BILDIRIM_SURE_MS * 3);
    expect(kartlar()).toEqual(["bekle"]);
    act(() => { host.querySelector(".bildirimler")!.dispatchEvent(new MouseEvent("mouseout", { bubbles: true })); });
    ilerle(1000); ilerle(200);
    expect(kartlar()).toEqual([]);
    expect(useStore.getState().notice).toBe("");
  });

  it("eski API: notice boşaltılınca kart kalkar; düğme de notice'i boşaltır", () => {
    goster("x"); goster("");
    expect(kartlar()).toEqual([]);
    goster("y");
    act(() => host.querySelector<HTMLButtonElement>(".bildirim button")!.click());
    ilerle(200);
    expect(useStore.getState().notice).toBe("");
    expect(kartlar()).toEqual([]);
  });
});
