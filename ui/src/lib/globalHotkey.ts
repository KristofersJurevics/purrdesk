// Genel kısayol: Purrdesk arkadayken de çalışan tek birleşim (varsayılan kapalı). Kaydı kabuk yapar (`genel_kisayol`).
import { invokeShell } from "./daemon";
import { t } from "./dil";
import { useStore } from "./store";

export const GLOBAL_HOTKEY_KEY = "global_hotkey";
/** `shell/src-tauri/src/kisayol.rs` içindeki listeyle aynı olmalı. AltGr'yi (Ctrl+Alt) kullanan harfler bilerek yok. */
export const GLOBAL_HOTKEYS = ["Ctrl+Shift+Space", "Ctrl+Alt+Space", "Ctrl+Shift+F12", "Win+Alt+P"] as const;

export const globalHotkeyText = (combo: string) => combo.replace("Space", t("Boşluk", "Space"));

/** Ayardaki değer; listede olmayan (bozuk/eski) değer kapalı sayılır. */
export function globalHotkey(raw: unknown): string {
  return (GLOBAL_HOTKEYS as readonly unknown[]).includes(raw) ? (raw as string) : "";
}

let applied = "";
/** Birleşimi kabuğa kaydettirir. Alınamazsa eskisi yerinde kalır ve nedeni gösterilecek metinle atılır. */
export async function applyGlobalHotkey(combo: string): Promise<void> {
  if (combo === applied) return;
  try {
    await invokeShell("genel_kisayol", { combo: combo || null });
    applied = combo;
  } catch (e) {
    const code = typeof e === "string" ? e : (e as Error)?.message;
    throw new Error(code === "kisayol_dolu"
      ? t(`${globalHotkeyText(combo)} başka bir programda kullanılıyor. Başka bir birleşim seç.`, `${globalHotkeyText(combo)} is used by another program. Pick another one.`)
      : t("Genel kısayol ayarlanamadı. Purrdesk'i kapatıp yeniden aç.", "Could not set the global shortcut. Close Purrdesk and open it again."), { cause: e });
  }
}

/** Açılışta (ve ayar başka yerden değişince) kabuktaki kaydı ayara eşitler. */
export function startGlobalHotkey(): () => void {
  let seen: string | null = null;
  const sync = () => {
    const s = useStore.getState();
    if (!s.loaded) return;
    const want = globalHotkey(s.settings[GLOBAL_HOTKEY_KEY]);
    if (want === seen) return;
    seen = want;
    applyGlobalHotkey(want).catch((e: Error) => useStore.getState().set({ notice: e.message }));
  };
  sync();
  return useStore.subscribe(sync);
}
