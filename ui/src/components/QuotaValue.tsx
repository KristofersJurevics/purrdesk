// P33: yüzde + kesinlik etiketi (resmî / ölçülen / tahmini) ya da "bilinmiyor". `bare`: etiketsiz (dar yer; etiket açılır listede).
import type { QuotaCell } from "../lib/quota";
import { TR } from "../metin/tr";

export function QuotaValue({ cell, title, bare = false }: { cell: QuotaCell; title?: string; bare?: boolean }) {
  if (cell.unknown) {
    return <b className="quota-unknown" title={title ?? TR.kota.bilinmiyorIpucu}>{cell.text}</b>;
  }
  return (
    <>
      <b className="mono">{cell.text}</b>
      {!bare && <span className="quota-cert" data-certainty={cell.label} title={TR.kota.etiketIpucu}>{cell.label}</span>}
    </>
  );
}
