// 0.5.0 Tanılama eylemleri: diag.stats/query/export/clear + UI hata raporu (diag.report).
import { client } from "../connection";
import type {
  DiagClearResult, DiagExportResult, DiagQueryParams, DiagQueryResult, DiagReportParams,
  DiagReportResult, DiagStats,
} from "../../lib/protocol.gen";

export const diagStats = (): Promise<DiagStats> => client.request("diag.stats", {});

export const diagQuery = (params: Partial<DiagQueryParams> = {}): Promise<DiagQueryResult> =>
  client.request("diag.query", { limit: 50, offset: 0, ...params });

export const diagReport = (params: DiagReportParams): Promise<DiagReportResult> =>
  client.request("diag.report", params);

export const diagExport = (outDir?: string | null): Promise<DiagExportResult> =>
  client.request("diag.export", outDir ? { out_dir: outDir } : {});

export const diagClear = (): Promise<DiagClearResult> =>
  client.request("diag.clear", { confirm: true });
