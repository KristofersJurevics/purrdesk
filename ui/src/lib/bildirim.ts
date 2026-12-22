// Bildirim yığını (v5): mağazadaki tek `notice` alanını en çok üç kartlık bir yığına çevirir. API aynı kalır:
// `set({ notice: "…" })` gösterir, `set({ notice: "" })` kapatır.
export const BILDIRIM_EN_COK = 3;
export const BILDIRIM_SURE_MS = 9000;

export interface BildirimOgesi { id: number; metin: string }

/** Yenisi en önde; aynı metin ikinci kez kart açmaz, öne gelir ve süresi yeniden başlar (yeni kimlik). */
export function bildirimEkle(liste: readonly BildirimOgesi[], metin: string, id: number): BildirimOgesi[] {
  if (!metin.trim()) return [...liste];
  return [{ id, metin }, ...liste.filter((x) => x.metin !== metin)].slice(0, BILDIRIM_EN_COK);
}

export function bildirimCikar(liste: readonly BildirimOgesi[], id: number): BildirimOgesi[] {
  return liste.filter((x) => x.id !== id);
}
