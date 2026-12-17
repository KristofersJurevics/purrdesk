// Paneller sayfası (#/paneller).
import { PANELS } from "../../lib/panels";
import { useStore } from "../../lib/store";
import { ComponentCard } from "./ComponentCard";
import { PanelCard } from "../home/Home";

export function Panels() {
  const go = useStore((s) => s.go);
  return (
    <div className="view-pad">
      <div className="page-head">
        <div>
          <h1 className="page-title">Paneller</h1>
          <p className="meta">Purrdesk&apos;in durum panelleri</p>
        </div>
      </div>
      <section className="panel-grid" aria-label="Paneller">
        {PANELS.map((def, i) => (
          <PanelCard key={def.id} def={def} index={i} wide={false}
            onOpen={() => go(def.route.view, { panelId: def.route.panelId ?? undefined })} />
        ))}
      </section>
      <ComponentCard />
    </div>
  );
}
