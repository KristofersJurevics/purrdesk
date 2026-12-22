// Dosya sürükleyip bırakma: olayları Tauri verir (WebView yolu vermez). Uygulama dışında (tarayıcıda) hiçbir şey yapmaz.
import { useEffect } from "react";
import { dropFiles, dropTarget, markDropTarget } from "../terminal/fileDrop";
import type { DropPoint } from "../terminal/fileDrop";

interface DropPayload { paths?: string[]; position?: DropPoint }

export function useFileDrop() {
  useEffect(() => {
    if (!("__TAURI_INTERNALS__" in window)) return;
    const stops: (() => void)[] = [];
    let gone = false;
    const keep = (un: () => void) => { if (gone) un(); else stops.push(un); };
    import("@tauri-apps/api/event")
      .then(({ listen }) => Promise.all([
        listen<DropPayload>("tauri://drag-drop", ({ payload: p }) => { if (p?.paths && p.position) dropFiles(p.paths, p.position); }).then(keep),
        listen<DropPayload>("tauri://drag-over", ({ payload: p }) => { markDropTarget(p?.position ? dropTarget(p.position)?.el ?? null : null); }).then(keep),
        listen("tauri://drag-leave", () => markDropTarget(null)).then(keep),
      ]))
      .catch(() => undefined);
    return () => { gone = true; stops.forEach((un) => un()); };
  }, []);
}
