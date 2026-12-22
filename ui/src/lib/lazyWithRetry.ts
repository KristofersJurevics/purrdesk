// Otomatik iyileşmeli lazy chunk yükleme: geçici ağ/önbellek hatalarında yeniden dener,
// paket güncellenip eski chunk silindiyse 5 dakikalık pencerede en fazla 2 kez sayfayı yeniler.
import { createElement, lazy } from "react";
import type { ComponentType, LazyExoticComponent } from "react";

export const MAX_RELOAD_REQUESTS_PER_DOCUMENT = 2;
const DEFAULT_STORAGE_KEY = "masa.lazyRetryReloads";

export interface LazyRetryOptions {
  retries?: number;
  delayMs?: number;
  storageKey?: string;
  onReload?: () => void;
}

export function isChunkLoadError(err: unknown): boolean {
  const msg = err instanceof Error ? err.message : String(err ?? "");
  return /Failed to fetch dynamically imported module|Importing a module script failed|Loading chunk .* failed|ChunkLoadError|dynamically imported module/i.test(msg);
}

// Sayaç başarılı yüklemede SIFIRLANMAZ: kalıcı eksik bir chunk varken başka bir lazy modül yüklenince sayaç
// sıfırlanıyor, sınır hiç devreye girmeyip sayfa sonsuz yenileniyordu. Bunun yerine son yenilemeden bu yana
// RELOAD_WINDOW_MS geçtiyse sayaç yeniden başlar (sonraki bir güncellemede yine kendiliğinden iyileşsin).
export const RELOAD_WINDOW_MS = 5 * 60 * 1000;

function readReloadCount(key: string, now: number): number {
  try {
    if (typeof sessionStorage === "undefined") return 0;
    const raw = sessionStorage.getItem(key);
    if (!raw) return 0;
    const [countRaw, tsRaw] = raw.split(":");
    const n = Number.parseInt(countRaw, 10);
    const ts = Number.parseInt(tsRaw ?? "", 10);
    if (!Number.isFinite(n) || n <= 0) return 0;
    if (!Number.isFinite(ts) || now - ts > RELOAD_WINDOW_MS || ts > now) return 0;
    return n;
  } catch {
    return 0;
  }
}

function writeReloadCount(key: string, count: number, now: number): void {
  try {
    if (typeof sessionStorage !== "undefined") sessionStorage.setItem(key, `${count}:${now}`);
  } catch {
    /* sessionStorage kapalıysa sessizce geç */
  }
}

export async function loadWithRetry<T>(
  loader: () => Promise<T>,
  options: LazyRetryOptions = {},
): Promise<T> {
  const retries = options.retries ?? 2;
  const delayMs = options.delayMs ?? 250;
  const storageKey = options.storageKey ?? DEFAULT_STORAGE_KEY;

  let lastError: unknown;
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    try {
      return await loader();
    } catch (err) {
      lastError = err;
      if (attempt < retries) {
        await new Promise((r) => setTimeout(r, delayMs * (attempt + 1)));
      }
    }
  }

  if (isChunkLoadError(lastError)) {
    const now = Date.now();
    const reloads = readReloadCount(storageKey, now);
    if (reloads < MAX_RELOAD_REQUESTS_PER_DOCUMENT) {
      writeReloadCount(storageKey, reloads + 1, now);
      if (options.onReload) {
        options.onReload();
      } else if (typeof window !== "undefined" && typeof window.location?.reload === "function") {
        window.location.reload();
      }
    }
  }

  throw lastError;
}

let retryEpoch = 0;

/** Kullanıcı "yeniden dene" dediğinde çağrılır: React.lazy'nin kalıcı sakladığı reddedilmiş söz bırakılır. */
export function resetLazyRetries(): void {
  retryEpoch += 1;
}

export function lazyWithRetry<T extends ComponentType<Record<string, never>>>(
  loader: () => Promise<{ default: T }>,
  options?: LazyRetryOptions,
) {
  interface Holder { epoch: number; lazy: LazyExoticComponent<T> }
  const make = (): Holder => ({ epoch: retryEpoch, lazy: lazy(() => loadWithRetry(loader, options)) });
  const holder = { current: make() };
  function LazyWithRetry(props: Record<string, never>) {
    if (holder.current.epoch !== retryEpoch) holder.current = make();
    return createElement(holder.current.lazy as unknown as ComponentType<Record<string, never>>, props);
  }
  return LazyWithRetry as unknown as ComponentType<Record<string, never>>;
}
