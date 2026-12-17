// Ana ekran etkinlik dinleyicisi (TodayIdeas'tan ayrılmış saf kanca).
import { useEffect, useMemo, useState } from "react";
import { client } from "../../app/connection";
import type { ActivityItem } from "../../lib/protocol.gen";
import { useStore } from "../../lib/store";

const ACTIVITY_LOAD = 100;

export function useHomeActivity(): ActivityItem[] {
  const live = useStore((s) => s.activity);
  const conn = useStore((s) => s.conn);
  const [loaded, setLoaded] = useState<ActivityItem[]>([]);
  useEffect(() => {
    if (conn !== "online") return;
    let alive = true;
    client.request("activity.list", { limit: ACTIVITY_LOAD })
      .then((r) => { if (alive && Array.isArray(r?.items)) setLoaded(r.items); })
      .catch(() => undefined);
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
