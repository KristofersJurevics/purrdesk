// @vitest-environment jsdom
// Bırakılan dosya: yol güvenli tırnaklanır, yalnız altındaki terminale ya da sohbet kutusuna yazılır.
import { afterEach, expect, it, vi } from "vitest";
const paste = vi.hoisted(() => vi.fn(() => true));
vi.mock("./termPool", () => ({ pasteToTerminal: paste }));
import { chatInserters } from "./chatView";
import { dropFiles, dropTarget, markDropTarget, pathsText } from "./fileDrop";

afterEach(() => { document.body.innerHTML = ""; chatInserters.clear(); vi.clearAllMocks(); vi.unstubAllGlobals(); });
const at = (el: Element | null) => { document.elementFromPoint = vi.fn(() => el); return document.elementFromPoint as ReturnType<typeof vi.fn>; };

it("yolları tırnaklar; PowerShell'in açacağı yol tek tırnakta kalır", () => {
  expect(pathsText(["C:\\kod\\şema_1.ts"])).toBe("C:\\kod\\şema_1.ts ");
  expect(pathsText(["C:\\a b\\x.png", "C:\\k\\y.md"])).toBe('"C:\\a b\\x.png" C:\\k\\y.md ');
  expect(pathsText(["C:\\$env's\\`x`.txt"])).toBe("'C:\\$env''s\\`x`.txt' ");
  expect(pathsText(["C:\\a;calc"])).toBe('"C:\\a;calc" ');
  expect(pathsText(["C:\\a\nrm", ""])).toBe("");
});

it("hedefi fiziksel pikselden bulur, işaretler ve yapıştırır", () => {
  document.body.innerHTML = '<div data-term="t1"><canvas id="c"></canvas></div><div id="diyalog"></div>';
  const probe = at(document.getElementById("c"));
  expect(dropTarget({ x: 300, y: 150 }, document, 1.5)?.id).toBe("t1");
  expect(probe).toHaveBeenLastCalledWith(200, 100);
  const box = document.querySelector<HTMLElement>("[data-term]")!;
  markDropTarget(box);
  expect(box.hasAttribute("data-drop")).toBe(true);
  expect(dropFiles(["C:\\x.png"], { x: 1, y: 1 })).toBe(true);
  expect(paste).toHaveBeenCalledWith("t1", "C:\\x.png ");
  expect(box.hasAttribute("data-drop")).toBe(false);
  at(document.getElementById("diyalog"));
  expect(dropFiles(["C:\\x.png"], { x: 1, y: 1 })).toBe(false);
  expect(paste).toHaveBeenCalledOnce();
});

it("sohbet görünümü terminalin üstündeyse kutuya yazılır", () => {
  document.body.innerHTML = '<div data-term="t1"></div><section data-chat-term="t1"><p id="p"></p></section>';
  at(document.getElementById("p"));
  const insert = vi.fn();
  chatInserters.set("t1", insert);
  expect(dropFiles(["C:\\x.png"], { x: 1, y: 1 })).toBe(true);
  expect(insert).toHaveBeenCalledWith("C:\\x.png ");
  expect(paste).not.toHaveBeenCalled();
});
