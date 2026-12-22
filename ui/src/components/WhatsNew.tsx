// Güncellemeden sonra ana ekranda bir kez "Yenilikler" kartı; ayrıntı penceresi Ayarlar > Sistem'den de açılır.
import { Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { setSetting } from "../app/actions";
import { BUILD } from "../lib/buildInfo";
import { t } from "../lib/dil";
import { useStore } from "../lib/store";
import { RELEASE_NOTES } from "../metin/yenilikler";
import type { ReleaseNote } from "../metin/yenilikler";
import { LAYOUT_KEY } from "../terminal/layout";
import { Button, Dialog, Icon } from "./ui";

export const SEEN_VERSION_KEY = "gorulen_surum";

/** a > b ise pozitif. Yalnız sayısal X.Y.Z karşılaştırılır; tanınmayan sürüm en küçük sayılır. */
export function compareVersions(a: string, b: string): number {
  const nums = (v: string) => /^(\d+)\.(\d+)\.(\d+)/.exec(v)?.slice(1).map(Number) ?? [-1, -1, -1];
  const x = nums(a), y = nums(b);
  return x[0] - y[0] || x[1] - y[1] || x[2] - y[2];
}

/** Son görülenden bu sürüme kadar gelen notlar. Hiç kayıt yoksa: daha önce kullanılmışsa yalnız bu sürüm, yeni kurulumda hiçbiri. */
export function unseenNotes(settings: Record<string, unknown>, version: string, notes: readonly ReleaseNote[] = RELEASE_NOTES): ReleaseNote[] {
  const seen = settings[SEEN_VERSION_KEY];
  if (typeof seen === "string") return notes.filter((n) => compareVersions(n.version, seen) > 0 && compareVersions(n.version, version) <= 0);
  return settings[LAYOUT_KEY] ? notes.filter((n) => n.version === version) : [];
}

export function WhatsNewDialog({ notes, onClose }: { notes: readonly ReleaseNote[]; onClose(): void }) {
  return (
    <Dialog open onClose={onClose} title={t("Yenilikler", "What's new")}>
      <div className="dialog-body stack">
        {notes.map((n) => (
          <section key={n.version} className="stack">
            <h3 className="section-label">{n.version}</h3>
            <ul className="whats-new-list">{n.items.map((i) => <li key={i.en}>{t(i.tr, i.en)}</li>)}</ul>
          </section>
        ))}
      </div>
      <div className="dialog-actions"><Button variant="primary" onClick={onClose}>{t("Kapat", "Close")}</Button></div>
    </Dialog>
  );
}

export function WhatsNewCard({ version = BUILD.version }: { version?: string }) {
  const settings = useStore((s) => s.settings);
  const loaded = useStore((s) => s.loaded);
  const [open, setOpen] = useState<ReleaseNote[] | null>(null);
  const notes = loaded ? unseenNotes(settings, version) : [];
  // Yeni kurulum: bir sonraki açılışta "yeni" diye gösterilmesin.
  const fresh = loaded && settings[SEEN_VERSION_KEY] === undefined && !settings[LAYOUT_KEY];
  useEffect(() => { if (fresh) void setSetting(SEEN_VERSION_KEY, version).catch(() => undefined); }, [fresh, version]);
  const done = () => { void setSetting(SEEN_VERSION_KEY, version).catch(() => undefined); };
  if (open) return <WhatsNewDialog notes={open} onClose={() => { setOpen(null); done(); }} />;
  if (notes.length === 0) return null;
  return (
    <section className="restore-card" role="region" aria-label={t("Yenilikler", "What's new")}>
      <div className="restore-main">
        <Icon as={Sparkles} size={16} />
        <div className="restore-copy">
          <span className="launch-name">{t(`Purrdesk ${version} hazır`, `Purrdesk ${version} is ready`)}</span>
          <span className="meta">{t(notes[0].items[0].tr, notes[0].items[0].en)}</span>
        </div>
        <Button onClick={() => setOpen(notes)}>{t("Yenilikleri gör", "See what's new")}</Button>
        <Button variant="ghost" onClick={done}>{t("Kapat", "Dismiss")}</Button>
      </div>
    </section>
  );
}

/** Ayarlar'daki düğme: bu sürüme kadarki bütün notlar. */
export function WhatsNewButton() {
  const [open, setOpen] = useState(false);
  const notes = RELEASE_NOTES.filter((n) => compareVersions(n.version, BUILD.version) <= 0);
  if (notes.length === 0) return null;
  return (
    <>
      <Button variant="ghost" onClick={() => setOpen(true)}>{t("Yenilikler", "What's new")}</Button>
      {open && <WhatsNewDialog notes={notes} onClose={() => setOpen(false)} />}
    </>
  );
}
