// Ayarlar > Kısayollar: tablo + değiştirme. Tuş beklenirken olay yakalama aşamasında durdurulur, kısayol çalışmaz.
import { useEffect, useRef, useState } from "react";
import { setSetting } from "../../app/actions";
import { Button, Kbd } from "../../components/ui";
import { t } from "../../lib/dil";
import { comboProblem, comboText, eventCombo, FIXED_SHORTCUTS, SHORTCUTS, SHORTCUTS_KEY, shortcuts } from "../../lib/shortcuts";
import { useStore } from "../../lib/store";

function readRaw(value: unknown): Record<string, string> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return {};
  return Object.fromEntries(Object.entries(value).filter((e): e is [string, string] => typeof e[1] === "string"));
}

export function ShortcutsSection() {
  const raw = useStore((s) => s.settings[SHORTCUTS_KEY]);
  const [waiting, setWaiting] = useState<string | null>(null);
  const [error, setError] = useState("");
  const list = shortcuts();
  const over = readRaw(raw);

  const save = (next: Record<string, string>) => {
    setError("");
    setSetting(SHORTCUTS_KEY, next).catch((e: Error) => setError(e.message || t("Ayar kaydedilemedi", "Could not save the setting")));
  };
  const assign = (id: string, combo: string | null) => {
    const next = { ...readRaw(useStore.getState().settings[SHORTCUTS_KEY]) };
    // Varsayılana dönen satır ayarda tutulmaz: ileride varsayılan değişirse kullanıcı da yenisini alır.
    if (combo === null || combo === SHORTCUTS.find((s) => s.id === id)?.combo) delete next[id];
    else next[id] = combo;
    save(next);
  };

  // Beklerken "Değiştir" düğmesi yerinden kalkar; bitince klavye odağı aynı satıra döner.
  const box = useRef<HTMLElement>(null);
  const last = useRef<string | null>(null);
  useEffect(() => {
    if (waiting) last.current = waiting;
    else if (last.current && (document.activeElement === null || document.activeElement === document.body)) {
      box.current?.querySelector<HTMLElement>(`[data-testid="kisayol-${last.current}"] button`)?.focus();
    }
  }, [waiting]);

  useEffect(() => {
    if (!waiting) return;
    const onKey = (e: KeyboardEvent) => {
      e.preventDefault();
      e.stopImmediatePropagation();
      if (e.repeat) return;
      const bare = !e.ctrlKey && !e.altKey && !e.metaKey && !e.shiftKey;
      if (bare && e.key === "Escape") { setWaiting(null); setError(""); return; }
      if (["Control", "Shift", "Alt", "Meta", "AltGraph"].includes(e.key)) return;
      const combo = eventCombo(e);
      const why = combo ? comboProblem(combo, waiting)
        : t("Ctrl ya da Ctrl+Shift ile birlikte bir tuşa bas.", "Press a key together with Ctrl or Ctrl+Shift.");
      if (why) { setError(why); return; }
      assign(waiting, combo);
      setWaiting(null);
    };
    const stop = () => setWaiting(null); // pencere odağı gidince bekleme kapanır
    window.addEventListener("keydown", onKey, true);
    window.addEventListener("blur", stop);
    return () => { window.removeEventListener("keydown", onKey, true); window.removeEventListener("blur", stop); };
  // eslint-disable-next-line react-hooks/exhaustive-deps -- assign her çizimde yenilenir ama ayarı depodan okur
  }, [waiting]);

  return (
    <section className="box" ref={box} aria-label={t("Kısayollar", "Shortcuts")}>
      <h2 className="section-label">{t("Kısayollar", "Shortcuts")}</h2>
      <p className="meta faint">{t("Dahili tarayıcı sayfası odaktayken varsayılan tuşlar geçerli kalır.", "While a page in the built-in browser has focus, the default keys still apply.")}</p>
      {error && <p className="meta error-text" role="alert">{error}</p>}
      {list.map((s) => {
        const fixed = FIXED_SHORTCUTS.has(s.id);
        const wait = waiting === s.id;
        return (
          <div className="setting-row" key={s.id} data-testid={`kisayol-${s.id}`}>
            <div className="setting-copy"><span className="launch-name">{s.label}</span></div>
            <div className="shortcut-edit">
              {wait ? <span className="meta" role="status">{t("Yeni tuşa bas · Esc vazgeçer", "Press the new keys · Esc cancels")}</span>
                : s.combo ? <><Kbd>{comboText(s.combo)}</Kbd>{s.also && <Kbd>{comboText(s.also)}</Kbd>}</>
                  : <span className="meta faint">{t("Kapalı", "Off")}</span>}
              {!fixed && !wait && (
                <>
                  <Button variant="ghost" aria-label={t(`${s.label}: kısayolu değiştir`, `${s.label}: change shortcut`)}
                    onClick={() => { setError(""); setWaiting(s.id); }}>{t("Değiştir", "Change")}</Button>
                  {s.combo && <Button variant="ghost" aria-label={t(`${s.label}: kısayolu kapat`, `${s.label}: turn shortcut off`)}
                    onClick={() => assign(s.id, "")}>{t("Kapat", "Turn off")}</Button>}
                  {s.id in over && <Button variant="ghost" aria-label={t(`${s.label}: varsayılana dön`, `${s.label}: back to default`)}
                    onClick={() => assign(s.id, null)}>{t("Varsayılan", "Default")}</Button>}
                </>
              )}
            </div>
          </div>
        );
      })}
      {Object.keys(over).length > 0 && (
        <Button variant="ghost" onClick={() => save({})}>{t("Tümünü varsayılana döndür", "Reset all to default")}</Button>
      )}
    </section>
  );
}
