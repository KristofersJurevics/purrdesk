// v0.3 ana ekran sağ sütunu: Bugün zaman çizelgesi (gerçek etkinlik kaydından).
// Etkinlik bir kez activity.list ile yüklenir, sonra canlı olaylar (store.activity) üstüne eklenir. Veri yoksa boş durum.
import { useEffect, useMemo, useState } from "react";
import { openAgentTarget } from "../../app/actions";
import { client } from "../../app/connection";
import { Dot } from "../../components/ui";
import { formatStartClock } from "../../lib/agents";
import type { ActivityItem } from "../../lib/protocol.gen";
import { useStore } from "../../lib/store";
import { useNow } from "../../lib/useNow";
import { TR } from "../../metin/tr";
import { todayTimeline } from "./homeView";

const ACTIVITY_LOAD = 100;

/** Kayıtlı etkinlik (bir kez) + canlı olaylar; kimliğe göre tekilleştirilir. Eski daemon'da yalnız canlı olaylar. */
export function useHomeActivity(): ActivityItem[] {
  const live = useStore((s) => s.activity);
  const conn = useStore((s) => s.conn);
  const [loaded, setLoaded] = useState<ActivityItem[]>([]);
  useEffect(() => {
    if (conn !== "online") return;
    let alive = true;
    client.request("activity.list", { limit: ACTIVITY_LOAD })
      .then((r) => { if (alive && Array.isArray(r?.items)) setLoaded(r.items); })
      .catch(() => { /* eski daemon ya da kopma: canlı olaylarla yetinilir */ });
    return () => { alive = false; };
  }, [conn]);
  return useMemo(() => {
    const seen = new Set<string>();
    const out: ActivityItem[] = [];
    for (const it of [...live, ...loaded]) {
      if (seen.has(it.id)) continue;
      seen.add(it.id);
      out.push(it);
    }
    return out;
  }, [live, loaded]);
}

export function TodayTimeline({ activity }: { activity: readonly ActivityItem[] }) {
  const projects = useStore((s) => s.projects);
  const now = useNow();
  const entries = useMemo(() => todayTimeline(activity, now), [activity, now]);
  const pname = (id: string | null) => (id ? projects.find((p) => p.id === id)?.name ?? null : null);
  return (
    <section className="today-card" aria-label={TR.ana.bugun}>
      <div className="group-head">
        <h2 className="section-label">{TR.ana.bugun}</h2>
        <span className="meta faint">{entries.length > 0 ? TR.ana.olaySayisi(entries.length) : ""}</span>
      </div>
      {entries.length === 0 ? (
        <div className="today-empty">
          <span className="today-empty-mark" aria-hidden="true" />
          <span>
            <strong>{TR.ana.bugunBos}</strong>
            <span className="meta faint">{TR.ana.bugunBosIpucu}</span>
          </span>
        </div>
      ) : (
        <ol className="timeline">
          {entries.map((e) => {
            const proj = pname(e.projectId);
            const canOpen = Boolean(e.terminalId || e.projectId);
            const body = (
              <>
                <span className="tl-time mono">{formatStartClock(e.ts)}</span>
                <span className="tl-node" aria-hidden="true"><Dot tone={e.tone} /></span>
                <span className="tl-text">
                  <b>{e.text}</b>
                  {proj && <span className="meta faint">{proj}</span>}
                </span>
              </>
            );
            return (
              <li key={e.id} className="tl-item" data-tone={e.tone}>
                {canOpen ? (
                  <button type="button" className="tl-row" title={TR.ana.olayaGit}
                    onClick={() => openAgentTarget({ terminal_id: e.terminalId, project_id: e.projectId })}>{body}</button>
                ) : <div className="tl-row">{body}</div>}
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
