// v0.4 P4: Veri Kaynakları Rehberi ve Yerel İçe Aktarma RPC eylemleri (yalnız yerel daemon'a; ağ/OAuth yok).
import { client } from "../connection";
import type {
  IcerialCommitParams,
  IcerialCommitResult,
  IcerialPreviewParams,
  IcerialPreviewResult,
  IcerialSourcesResult,
} from "../../lib/protocol.gen";
import type { IcerialLang } from "../../components/importer/importerLogic";
import { useStore } from "../../lib/store";
import { t } from "../../lib/dil";

export function openImporter(): void {
  useStore.setState({ importerOpen: true });
}

export function closeImporter(): void {
  useStore.setState({ importerOpen: false });
}

export async function fetchImportSources(
  lang?: IcerialLang,
): Promise<{ data: IcerialSourcesResult | null; error: string | null }> {
  try {
    const data = await client.request("icerial.sources", lang ? { lang } : {});
    return { data, error: null };
  } catch (e) {
    return { data: null, error: (e as Error).message || t("Veri kaynakları rehberi yüklenemedi", "Couldn't load the data sources guide") };
  }
}

export async function previewImportData(
  params: IcerialPreviewParams,
): Promise<{ data: IcerialPreviewResult | null; error: string | null }> {
  try {
    const data = await client.request("icerial.preview", params);
    return { data, error: null };
  } catch (e) {
    return { data: null, error: (e as Error).message || t("Önizleme oluşturulamadı", "Couldn't build the preview") };
  }
}

export async function commitImportData(
  params: IcerialCommitParams,
): Promise<{ data: IcerialCommitResult | null; error: string | null }> {
  try {
    const data = await client.request("icerial.commit", params);
    return { data, error: null };
  } catch (e) {
    return { data: null, error: (e as Error).message || t("İçe aktarma tamamlanamadı", "Couldn't finish the import") };
  }
}
