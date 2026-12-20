// v3 bölme ayracı: sürükleyerek ya da klavyeyle (ok tuşları, Home = eşitle) bölmeleri yeniden boyutlandırır.
// Çift tıklama eşitler. Sürükleme sırasında ızgara data-resizing alır: bölmelerin içi (xterm, tarayıcı) imleci yutmaz.
import type { KeyboardEvent, PointerEvent } from "react";
import { useRef } from "react";
import type { SplitDir } from "./layout";
import { moveDivider } from "./paneSizes";
import { t } from "../lib/dil";

interface Props {
  index: number;
  dir: SplitDir;
  count: number;
  /** Sekmenin şu anki bölme oranları. */
  sizes: readonly number[];
  onSet(next: number[]): void;
  onReset(): void;
}

export function PaneDivider({ index, dir, count, sizes, onSet, onReset }: Props) {
  // Sürükleme başlangıçtaki oranlara göre mutlak hesaplanır: en küçük boyuta dayanıp geri gelince ayraç imleçten kopmaz.
  const drag = useRef<{ start: number; unit: number; base: readonly number[] } | null>(null);
  const share = sizes[index] ?? 1;
  const horizontal = dir === "cols";
  const down = (e: PointerEvent<HTMLDivElement>) => {
    const grid = e.currentTarget.parentElement;
    if (!grid || e.button !== 0) return;
    const rect = grid.getBoundingClientRect();
    const unit = (horizontal ? rect.width : rect.height) / count;
    if (unit <= 0) return;
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { start: horizontal ? e.clientX : e.clientY, unit, base: [...sizes] };
    grid.dataset.resizing = "true";
    e.currentTarget.dataset.dragging = "true";
  };
  const move = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (!d) return;
    const pos = horizontal ? e.clientX : e.clientY;
    onSet(moveDivider(d.base, index, (pos - d.start) / d.unit));
  };
  const up = (e: PointerEvent<HTMLDivElement>) => {
    if (!drag.current) return;
    drag.current = null;
    const grid = e.currentTarget.parentElement;
    if (grid) delete grid.dataset.resizing;
    delete e.currentTarget.dataset.dragging;
    if (e.currentTarget.hasPointerCapture(e.pointerId)) e.currentTarget.releasePointerCapture(e.pointerId);
  };
  const key = (e: KeyboardEvent<HTMLDivElement>) => {
    const back = horizontal ? "ArrowLeft" : "ArrowUp";
    const fwd = horizontal ? "ArrowRight" : "ArrowDown";
    if (e.key === back || e.key === fwd) {
      e.preventDefault();
      onSet(moveDivider(sizes, index, (e.key === fwd ? 1 : -1) * (e.shiftKey ? 0.25 : 0.05)));
    } else if (e.key === "Home") {
      e.preventDefault();
      onReset();
    }
  };
  return (
    <div className="split-divider pane-divider" data-dir={horizontal ? "cols" : "rows"} role="separator" tabIndex={0}
      aria-orientation={horizontal ? "vertical" : "horizontal"} aria-label={t("Bölme boyutu", "Pane size")}
      aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round((share / count) * 100)}
      title={t("Sürükle: boyutlandır · çift tıkla: eşitle", "Drag: resize · double-click: equalize")}
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onDoubleClick={onReset} onKeyDown={key} />
  );
}
