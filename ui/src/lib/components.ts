// U7: sistem bileşenleri (Asistan vb.) için saf yardımcılar. Bileşenler terminallerden bağımsızdır.
import type { Shape, Tone } from "./format";
import type { ComponentInfo } from "./protocol.gen";
import { t } from "./dil";

type ComponentStatus = ComponentInfo["status"];

export const COMPONENT_STATUS: Record<ComponentStatus, { text: string; tone: Tone; pulse: boolean; shape: Shape }> = {
  disabled: { text: t("Kapalı", "Off"), tone: "gray", pulse: false, shape: "circle" },
  stopped: { text: t("Durdu", "Stopped"), tone: "gray", pulse: false, shape: "circle" },
  starting: { text: t("Başlıyor", "Starting"), tone: "gray", pulse: true, shape: "circle" },
  running: { text: t("Çalışıyor", "Running"), tone: "green", pulse: true, shape: "circle" },
  crashed: { text: t("Çöktü", "Crashed"), tone: "red", pulse: false, shape: "square" },
  failed: { text: t("Başarısız (durduruldu)", "Failed (stopped)"), tone: "red", pulse: false, shape: "square" },
};

/** Ana ekranda rozetle gösterilen bileşenler: çökmüş ya da tekrar denemeyi bırakmış olanlar. */
export const crashedComponents = (list: readonly ComponentInfo[]): ComponentInfo[] =>
  list.filter((c) => c.status === "crashed" || c.status === "failed");

export const canStartComponent = (c: ComponentInfo): boolean =>
  c.enabled && (c.status === "stopped" || c.status === "crashed" || c.status === "failed");

export const canStopComponent = (c: ComponentInfo): boolean =>
  c.status === "starting" || c.status === "running" || c.status === "crashed";

/** Acil durdur düğmesi yalnız çalışan/başlayan/geri çekilen bileşen varken anlamlıdır. */
export const hasLiveComponent = (list: readonly ComponentInfo[]): boolean =>
  list.some((c) => c.status === "starting" || c.status === "running" || c.status === "crashed");

export function componentDetail(c: ComponentInfo, now: number): string {
  const parts: string[] = [];
  if (c.port != null) parts.push(`port ${c.port}`);
  if (c.pid != null) parts.push(`pid ${c.pid}`);
  if (c.status === "crashed" && c.next_retry_at != null) {
    const s = Math.max(0, Math.ceil((c.next_retry_at - now) / 1000));
    parts.push(t(`${s} sn sonra yeniden denenecek (${c.restarts}. çökme)`, `retrying in ${s} s (crash ${c.restarts})`));
  }
  if (c.status === "disabled") parts.push(t("masa.local.toml içinde [components.<ad>] enabled = true ile açılır", "Turn it on with enabled = true under [components.<name>] in masa.local.toml"));
  return parts.join(" · ");
}
