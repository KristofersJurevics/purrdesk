// Ayarlar sekmeleri: Settings görünümü ve komut paleti aynı listeyi kullanır (palet görünümün paketini yüklemez).
import { TR } from "../metin/tr";
import { t } from "./dil";
import { useStore } from "./store";

export const SETTINGS_TABS = [
  { id: "genel", label: TR.ayarlar.genel },
  { id: "gorunum", label: TR.ayarlar.gorunum },
  { id: "kisayollar", label: t("Kısayollar", "Shortcuts") },
  { id: "hesaplar", label: TR.ayarlar.ajanlar },
  { id: "kasa", label: TR.ayarlar.kasa },
  { id: "araclar", label: TR.ayarlar.araclar },
  { id: "tanilama", label: TR.ayarlar.tanilama },
  { id: "gelismis", label: TR.ayarlar.gelismis },
] as const;
export type SettingsTabId = (typeof SETTINGS_TABS)[number]["id"];

export function parseSettingsTab(v: unknown): SettingsTabId {
  return SETTINGS_TABS.some((x) => x.id === v) ? (v as SettingsTabId) : "genel";
}

/** Ayarları belirli sekmede açar; Ayarlar zaten açıksa sekme adres olayıyla değişir. */
export function openSettingsTab(id: SettingsTabId): void {
  useStore.getState().go("settings");
  try {
    window.history.replaceState(window.history.state, "", `#/ayarlar/${id}`);
    window.dispatchEvent(new Event("popstate"));
  } catch { /* adres yazılamadı: Ayarlar ilk sekmesiyle açılır */ }
}
