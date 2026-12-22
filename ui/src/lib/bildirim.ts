// Bildirim yığını (v5): mağazadaki tek `notice` alanını en çok üç kartlık bir yığına çevirir. API aynı kalır:
// `set({ notice: "…" })` gösterir, `set({ notice: "" })` kapatır. Varsayılan ileti hata/uyarıdır ve kullanıcı
// kapatana kadar kalır; yalnız `bilgi()` ile işaretlenen ileti süre dolunca kendiliğinden kapanır.
export const BILDIRIM_EN_COK = 3;
export const BILDIRIM_SURE_MS = 9000;

export interface BildirimOgesi { id: number; metin: string; bilgi: boolean }

const bilgiler = new Set<string>();

/** İletiyi "yalnız bilgi" diye işaretler: `set({ notice: bilgi("…") })`. */
export function bilgi(metin: string): string {
  bilgiler.add(metin);
  return metin;
}

/** Yenisi en önde; aynı metin ikinci kez kart açmaz, öne gelir ve süresi yeniden başlar (yeni kimlik).
 *  Sınır aşılınca önce en eski bilgi iletisi düşer; hata/uyarı ancak bilgi kalmayınca düşer. */
export function bildirimEkle(liste: readonly BildirimOgesi[], metin: string, id: number): BildirimOgesi[] {
  if (!metin.trim()) return [...liste];
  const yeni = [{ id, metin, bilgi: bilgiler.delete(metin) }, ...liste.filter((x) => x.metin !== metin)];
  while (yeni.length > BILDIRIM_EN_COK) {
    let at = yeni.length - 1;
    while (at > 0 && !yeni[at].bilgi) at--;
    yeni.splice(at || yeni.length - 1, 1);
  }
  return yeni;
}

export function bildirimCikar(liste: readonly BildirimOgesi[], id: number): BildirimOgesi[] {
  return liste.filter((x) => x.id !== id);
}
