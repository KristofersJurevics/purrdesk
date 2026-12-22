// Sayfa/tema geçişi: tarayıcının beklenen iptalleri sessiz kalır, uygulamanın kendi hatası görünür.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { runViewTransition } from "./gecis";

const err = (name: string, message = name) => Object.assign(new Error(message), { name });
const unhandled = vi.fn();
const settle = () => new Promise((r) => setTimeout(r, 20));

/** Tarayıcı gibi: geri çağrıyı çalıştırır; `abort` ready'yi reddeder, geri çağrı hatası üç sözü de reddeder. */
function doc(abort?: unknown) {
  return {
    startViewTransition(cb: () => void) {
      const update = Promise.resolve().then(cb);
      return { updateCallbackDone: update, finished: update.then(() => undefined), ready: update.then(() => { if (abort) throw abort; }) };
    },
  };
}

beforeEach(() => { unhandled.mockReset(); process.on("unhandledRejection", unhandled); });
afterEach(() => { process.off("unhandledRejection", unhandled); });

describe("runViewTransition", () => {
  it.each([
    err("AbortError", "Transition was skipped"),
    err("InvalidStateError", "Transition was aborted because of invalid state. Prepaint layout check failed"),
    err("TimeoutError", "Transition was aborted because of timeout in DOM update"),
  ])("beklenen iptal ($name) işlenmemiş ret olmaz; değişiklik yine uygulanır", async (e) => {
    const apply = vi.fn();
    runViewTransition(doc(e), apply);
    await settle();
    expect(apply).toHaveBeenCalledTimes(1);
    expect(unhandled).not.toHaveBeenCalled();
  });

  it.each([err("Error", "çizim hatası"), err("InvalidStateError", "uygulamanın kendi hatası"), err("AbortError", "uygulamanın kendi iptali")])(
    "geri çağrının hatası ($name) yutulmaz, bir kez bildirilir", async (e) => {
      runViewTransition(doc(), () => { throw e; });
      await settle();
      expect(unhandled).toHaveBeenCalledTimes(1);
      expect(unhandled.mock.calls[0][0]).toBe(e);
    });

  it("bilinmeyen ready hatası da görünür kalır", async () => {
    const e = err("TypeError");
    runViewTransition(doc(e), () => undefined);
    await settle();
    expect(unhandled.mock.calls.map((c) => c[0])).toEqual([e]);
  });
});
