// Panel sayfası: görev panosu, limit ve inbox gerçek veriden; diğerleri "henüz bağlı değil" iskeleti.
import { useState } from "react";
import { Button, Icon } from "../../components/ui";
import { VaultWriteDialog } from "../../components/VaultWriteDialog";
import { TR } from "../../metin/tr";
import type { VaultEditParams } from "../../lib/protocol.gen";
import { panelById } from "../../lib/panels";
import type { PanelId } from "../../lib/panels";
import { useStore } from "../../lib/store";
import { useNow } from "../../lib/useNow";
import { splitTasks, TaskBoard } from "../../components/TaskBoard";
import { PANEL_ICON, openTasks } from "../home/Home";
import { LimitPage } from "./LimitPage";
import { Routines } from "../routines/Routines";

function Tasks() {
  const tasks = useStore((s) => s.tasks);
  const open = openTasks({ tasks });
  const done = tasks.length - open.length;
  const now = useNow();
  const { fresh, old } = splitTasks(open, now);
  const [edit, setEdit] = useState<VaultEditParams | null>(null);
  const [pick, setPick] = useState<Record<string, string>>({});
  return (
    <div className="group">
      <VaultWriteDialog edit={edit} onClose={() => setEdit(null)} />
      <div className="group-head">
        <h2 className="section-label">Açık görevler</h2>
        <span className="meta faint">{fresh.length}{old.length > 0 ? ` · ${old.length} eski` : ""}</span>
      </div>
      <div className="box">
        <TaskBoard tasks={open} now={now}
          empty={<span className="faint">Açık görev yok</span>}
          actions={(t) => t.editable === false ? null : (
            // yalnız tablo satırının durumu yazılabilir; alıntı/kısa madde girdisi panoda elle güncellenir
            <span className="row vw-task">
              <select className="select" aria-label={`${TR.yazma.durum}: ${t.title}`} value={pick[t.id] ?? ""}
                onChange={(e) => setPick((p) => ({ ...p, [t.id]: e.target.value }))}>
                <option value="" disabled>{TR.yazma.durum}…</option>
                {TR.yazma.durumlar.filter((d) => d !== t.status).map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
              <button type="button" className="btn" data-variant="ghost" disabled={!pick[t.id]}
                onClick={() => setEdit({ kind: "task.status", target: t.id, value: pick[t.id] })}>{TR.yazma.durumDegistir}</button>
            </span>
          )} />
      </div>
      {done > 0 && <span className="meta faint">{done} biten görev gizli</span>}
    </div>
  );
}

function InboxPanel() {
  const set = useStore((s) => s.set);
  return (
    <div className="stack">
      <section className="box" aria-label="Vault inbox hızlı not">
        <div className="group-head">
          <h2 className="section-label">Vault inbox</h2>
        </div>
        <p className="meta" style={{ margin: 0 }}>
          Vault&apos;taki inbox notuna tek satırlık hızlı not veya görev ekler.
        </p>
        <div>
          <Button variant="primary" onClick={() => set({ noteOpen: true })}>Vault inbox&apos;a not ekle</Button>
        </div>
      </section>
    </div>
  );
}

function Pending({ id }: { id: PanelId }) {
  const def = panelById(id)!;
  return (
    <div className="box">
      <span className="pending-tag"><i />Henüz bağlı değil</span>
      <p className="meta" style={{ margin: 0 }}>{def.caption}. Bu panel bir veri kaynağına bağlandığında burada görünecek.</p>
      <div className="skeleton" aria-hidden="true"><i /><i /><i /></div>
    </div>
  );
}

export function PanelPage() {
  const panelId = useStore((s) => s.panelId);
  const def = panelById(panelId);
  if (!def) return <div className="view-pad"><h1 className="page-title">Panel bulunamadı</h1></div>;
  if (def.id === "automation") return <Routines />;
  return (
    <div className="view-pad" data-tour={`panel-${def.id}`}>
      <div className="page-head">
        <div>
          <h1 className="page-title">{def.title}</h1>
          <p className="meta">{def.caption}</p>
        </div>
        <Icon as={PANEL_ICON[def.id]} size={20} />
      </div>
      {def.id === "tasks" ? <Tasks /> : def.id === "limit" ? <LimitPage /> : def.id === "inbox" ? <InboxPanel /> : <Pending id={def.id} />}
    </div>
  );
}
