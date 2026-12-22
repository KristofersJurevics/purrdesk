// Bildirim yığını: üst çubuğun üstünde en çok üç kart. Üstüne gelince ya da odak girince açılır ve süre durur;
// pencere arkadayken de süre işlemez (kullanıcı görmeden kaybolmaz). Ekran okuyucu yalnız son metni, bir kez okur.
import { useCallback, useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { BILDIRIM_SURE_MS, bildirimCikar, bildirimEkle, type BildirimOgesi } from "../lib/bildirim";
import { t } from "../lib/dil";
import { useStore } from "../lib/store";
import { Icon } from "./ui";

const CIKIS_MS = 160;
let sayac = 0;

function Kart({ oge, sira, dur, onKapat }: { oge: BildirimOgesi; sira: number; dur: boolean; onKapat(oge: BildirimOgesi): void }) {
  const kalan = useRef(BILDIRIM_SURE_MS);
  const [gidiyor, setGidiyor] = useState(false);
  useEffect(() => {
    if (!oge.bilgi || dur || gidiyor) return;
    const bas = Date.now();
    const z = setTimeout(() => setGidiyor(true), kalan.current);
    return () => { clearTimeout(z); kalan.current = Math.max(0, kalan.current - (Date.now() - bas)); };
  }, [oge.bilgi, dur, gidiyor]);
  useEffect(() => {
    if (!gidiyor) return;
    const z = setTimeout(() => onKapat(oge), CIKIS_MS);
    return () => clearTimeout(z);
  }, [gidiyor, oge, onKapat]);
  return (
    <li className="notice-toast bildirim" data-gidiyor={gidiyor || undefined} style={{ "--sira": sira } as React.CSSProperties}>
      <span className="bildirim-metin">{oge.metin}</span>
      <button type="button" className="icon-btn" aria-label={t("Bildirimi kapat", "Dismiss notification")} onClick={() => setGidiyor(true)}>
        <Icon as={X} size={14} />
      </button>
    </li>
  );
}

export function Bildirimler() {
  const [liste, setListe] = useState<BildirimOgesi[]>(() => bildirimEkle([], useStore.getState().notice, ++sayac));
  const [acik, setAcik] = useState(false);
  const [arkada, setArkada] = useState(() => document.hidden);

  useEffect(() => useStore.subscribe((s, once) => {
    if (s.notice === once.notice) return;
    if (s.notice) setListe((l) => bildirimEkle(l, s.notice, ++sayac));
    else setListe((l) => l.filter((x) => x.metin !== once.notice));
  }), []);
  useEffect(() => {
    const bak = () => setArkada(document.hidden);
    document.addEventListener("visibilitychange", bak);
    return () => document.removeEventListener("visibilitychange", bak);
  }, []);

  const kapat = useCallback((oge: BildirimOgesi) => {
    setListe((l) => bildirimCikar(l, oge.id));
    const s = useStore.getState();
    if (s.notice === oge.metin) s.set({ notice: "" });
  }, []);

  const son = liste[0];
  if (!son) return null;
  return (
    <>
      <p key={son.id} className="sr-only" role="alert">{son.metin}</p>
      <ol className="bildirimler" data-acik={acik || undefined} aria-label={t("Bildirimler", "Notifications")}
        onMouseEnter={() => setAcik(true)} onMouseLeave={() => setAcik(false)}
        onFocus={() => setAcik(true)} onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setAcik(false); }}>
        {liste.map((o, i) => <Kart key={o.id} oge={o} sira={i} dur={acik || arkada} onKapat={kapat} />)}
      </ol>
    </>
  );
}
