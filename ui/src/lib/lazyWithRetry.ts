// Otomatik iyileşmeli lazy chunk yükleme: geçici ağ/önbellek hatalarında yeniden dener,
// paket güncellenip eski chunk silindiyse belge başına en fazla 2 kez sayfayı yeniler.
import { lazy } from "react";
import type { ComponentType } from "react";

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

function readReloadCount(key: string): number {
  try {
    if (typeof sessionStorage === "undefined") return 0;
    const raw = sessionStorage.getItem(key);
    const n = raw ? Number.parseInt(raw, 10) : 0;
    return Number.isFinite(n) && n > 0 ? n : 0;
  } catch {
    return 0;
  }
}

function writeReloadCount(key: string, count: number): void {
  try {
    if (typeof sessionStorage !== "undefined") sessionStorage.setItem(key, String(count));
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
      const mod = await loader();
      writeReloadCount(storageKey, 0);
      return mod;
    } catch (err) {
      lastError = err;
      if (attempt < retries) {
        await new Promise((r) => setTimeout(r, delayMs * (attempt + 1)));
      }
    }
  }

  if (isChunkLoadError(lastError)) {
    const reloads = readReloadCount(storageKey);
    if (reloads < MAX_RELOAD_REQUESTS_PER_DOCUMENT) {
      writeReloadCount(storageKey, reloads + 1);
      if (options.onReload) {
        options.onReload();
      } else if (typeof window !== "undefined" && typeof window.location?.reload === "function") {
        window.location.reload();
      }
    }
  }

  throw lastError;
}

export function lazyWithRetry<T extends ComponentType<Record<string, never>>>(
  loader: () => Promise<{ default: T }>,
  options?: LazyRetryOptions,
) {
  return lazy(() => loadWithRetry(loader, options));
}
