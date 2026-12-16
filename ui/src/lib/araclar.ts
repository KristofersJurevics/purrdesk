// Dış araçlar: daemon istekleri ve saf yardımcılar (test edilebilir). Arayüz süreç başlatmaz; her iş daemon'da.
import { client } from "../app/connection";
import type {
  ExternalTool, ExternalToolList, FastshApplyResult, FastshPlan, McpApplyResult, McpDurum, McpHedef, McpPlan,
  NoteExportPdfResult,
} from "./protocol.gen";

export const HEADLESS_READ_KEY = "headless_read_enabled";

export const listTools = (): Promise<ExternalToolList> => client.request("arac.list", {});
export const planFastsh = (agent: FastshPlan["agent"], action: FastshPlan["action"]): Promise<FastshPlan> =>
  client.request("arac.fastsh.plan", { agent, action });
export const applyFastsh = (planId: string): Promise<FastshApplyResult> =>
  client.request("arac.fastsh.apply", { plan_id: planId });
export const mcpDurum = (): Promise<McpDurum> => client.request("arac.mcp.durum", {});
export const planMcp = (hedef: McpHedef["id"], action: McpPlan["action"]): Promise<McpPlan> =>
  client.request("arac.mcp.plan", { hedef, action });
export const applyMcp = (planId: string): Promise<McpApplyResult> =>
  client.request("arac.mcp.apply", { plan_id: planId });
export const exportNotesPdf = (outDir: string, onlyOpen: boolean): Promise<NoteExportPdfResult> =>
  client.request("note.export_pdf", onlyOpen ? { out_dir: outDir.trim(), status: "acik" } : { out_dir: outDir.trim() });

/** Araç çalıştırılabilir mi (kurulu ya da eski; eskide işlem denenir, uyarı gösterilir). */
export function toolUsable(t: ExternalTool | undefined): boolean {
  return !!t && (t.state === "kurulu" || t.state === "eski") && !!t.path;
}

export function findTool(list: ExternalToolList | null, name: ExternalTool["name"]): ExternalTool | undefined {
  return list?.tools.find((t) => t.name === name);
}

/** Klasör girdisi gönderilebilir mi: yerel tam yol (C:\\... ya da /...). UNC (\\\\sunucu\\pay), \\\\?\\ / \\\\.\\ cihaz yolu ve
 * NUL reddedilir (eğik çizgiler karışık olsa da); asıl denetim daemon'da. */
export function isAbsoluteDir(raw: string): boolean {
  const v = raw.trim();
  if (v.includes("\0") || v.replace(/\//g, "\\").startsWith("\\\\")) return false;
  return /^[a-zA-Z]:[\\/]/.test(v) || v.startsWith("/");
}

/** Plan süresi dolduysa onay düğmesi kapanır (daemon da reddeder). */
export function planExpired(plan: Pick<FastshPlan, "expires_at">, nowMs: number): boolean {
  return nowMs >= plan.expires_at;
}

/** MCP hedefi bağlanabilir/güncellenebilir mi (bozuk dosyaya dokunulmaz; bağlı olan zaten güncel). */
export function mcpBaglanabilir(h: Pick<McpHedef, "durum">): boolean {
  return h.durum === "bagli_degil" || h.durum === "bayat";
}

/** MCP hedefinde kaldırılacak masa girdisi var mı (bağlı ya da bayat). */
export function mcpAyrilabilir(h: Pick<McpHedef, "durum">): boolean {
  return h.durum === "bagli" || h.durum === "bayat";
}
