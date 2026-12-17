// Ağır panelleri (xterm / WebView / görünüm) DOM'dan sökmeden gizler:
// gizli paneller `hidden` + `inert` alır; görünür olunca kademeli (rAF / 50ms / 150ms) fit senkronu tetikler.
import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

export const SYNC_FIT_PANES_EVENT = "purrdesk:sync-fit-panes";
export const MIN_FIT_WIDTH = 48;
export const MIN_FIT_HEIGHT = 24;

export interface RetainedPaneItem {
  id: string;
  render: () => ReactNode;
}

interface RetainedPaneProps {
  pane: RetainedPaneItem;
  active: boolean;
  onFitSync?: (id: string) => void;
}

function RetainedPaneSlot({ pane, active, onFitSync }: RetainedPaneProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.inert = !active;
  }, [active]);

  useEffect(() => {
    if (!active) return;
    const sync = () => {
      const el = ref.current;
      if (el && typeof el.getBoundingClientRect === "function") {
        const rect = el.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0 && (rect.width < MIN_FIT_WIDTH || rect.height < MIN_FIT_HEIGHT)) {
          return;
        }
      }
      onFitSync?.(pane.id);
      if (typeof window !== "undefined" && typeof CustomEvent === "function") {
        window.dispatchEvent(new CustomEvent(SYNC_FIT_PANES_EVENT, { detail: { id: pane.id } }));
      }
    };

    const raf = typeof requestAnimationFrame === "function" ? requestAnimationFrame(sync) : 0;
    const t50 = setTimeout(sync, 50);
    const t150 = setTimeout(sync, 150);
    return () => {
      if (raf && typeof cancelAnimationFrame === "function") cancelAnimationFrame(raf);
      clearTimeout(t50);
      clearTimeout(t150);
    };
  }, [active, pane.id, onFitSync]);

  return (
    <div
      ref={ref}
      className="retained-pane-slot"
      data-pane-id={pane.id}
      data-active={active}
      hidden={!active}
      aria-hidden={!active || undefined}
    >
      {pane.render()}
    </div>
  );
}

export function RetainedPaneHost({
  panes,
  activeId,
  className = "",
  onFitSync,
}: {
  panes: readonly RetainedPaneItem[];
  activeId: string | null;
  className?: string;
  onFitSync?: (id: string) => void;
}) {
  return (
    <div className={`retained-pane-host ${className}`.trim()} data-active-pane={activeId ?? ""}>
      {panes.map((pane) => (
        <RetainedPaneSlot
          key={pane.id}
          pane={pane}
          active={pane.id === activeId}
          onFitSync={onFitSync}
        />
      ))}
    </div>
  );
}
