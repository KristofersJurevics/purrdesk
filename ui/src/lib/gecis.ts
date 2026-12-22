// View Transitions sarmalayıcısı (sayfa geçişi ve tema dökülmesi): tarayıcının beklenen iptalleri sessiz, gerçek hata görünür.

export interface ViewTransitionLike {
  ready?: Promise<unknown>;
  finished?: Promise<unknown>;
  updateCallbackDone?: Promise<unknown>;
}

/** Tarayıcı animasyonu atladı (ardışık geçiş, gizlenen/boyutlanan pencere, süre aşımı): değişiklik yine uygulanmıştır. */
const SKIPPED = new Set(["AbortError", "InvalidStateError", "TimeoutError"]);

export function runViewTransition<T extends ViewTransitionLike>(doc: { startViewTransition(cb: () => void): T }, apply: () => void): T {
  let failed = false, reported = false;
  let own: unknown;
  const vt = doc.startViewTransition(() => {
    try {
      apply();
    } catch (e) {
      failed = true;
      own = e;
      throw e;
    }
  });
  const check = (e: unknown) => {
    if (failed && e === own) { // uygulamanın kendi hatası üç sözü de reddeder: bir kez bildir
      if (reported) return;
      reported = true;
      throw e;
    }
    if (!SKIPPED.has((e as { name?: string } | null)?.name ?? "")) throw e;
  };
  for (const p of [vt?.ready, vt?.finished, vt?.updateCallbackDone]) p?.catch?.(check);
  return vt;
}
