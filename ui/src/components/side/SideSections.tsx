// W2-E madde 3: yan panelin orta bölümü. Veri store'da hazır (yeni daemon komutu yok); bölümler daraltılabilir.
// Dar pencerede (≤960 px) yalnız ikonlu kısayollar kalır (.side-sec gizlenir). Metinler yalnız React metin düğümü.
import { BellRing, ChevronRight, ListChecks } from "lucide-react";
import { useMemo, useState } from "react";
import type { ReactNode } from "react";
import { agentDisplayName, isFinishedAgent, readTabNames, sortAgents } from "../../lib/agents";
import { AGENT_LABEL, formatPct, isClosedTaskStatus } from "../../lib/format";
import { limitSummary } from "../../lib/limitView";
import { orderedProjects, RECENT_PROJECT_LIMIT } from "../../lib/projects";
import type { Task } from "../../lib/protocol.gen";
import { useStore } from "../../lib/store";
import { useNow } from "../../lib/useNow";
import { ObsidianButton } from "../ObsidianButton";
import { splitTasks } from "../TaskBoard";
import { Dot, Icon } from "../ui";
import { t } from "../../lib/dil";

const MAX_AGENTS = 5;
const COLLAPSE_KEY = "masa_side_collapsed";

function readCollapsed(): Record<string, boolean> {
  try {
    const raw = localStorage.getItem(COLLAPSE_KEY);
    const v = raw ? (JSON.parse(raw) as unknown) : null;
    return v && typeof v === "object" ? (v as Record<string, boolean>) : {};
  } catch {
    return {};
  }
}

function SideSection({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  const [closed, setClosed] = useState(() => readCollapsed()[id] === true);
  const toggle = () => {
    const next = !closed;
    setClosed(next);
    try { localStorage.setItem(COLLAPSE_KEY, JSON.stringify({ ...readCollapsed(), [id]: next })); } catch { /* depolama kapalı: yalnız bu oturumda */ }
  };
  return (
    <section className="side-sec" aria-label={title}>
      <button type="button" className="side-sec-head" aria-expanded={!closed} onClick={toggle}>
        {title}<span className="side-sec-chev" aria-hidden="true"><Icon as={ChevronRight} size={13} /></span>
      </button>
      {/* v3: içerik kapanınca sökülmez; ızgara satırı 0fr ↔ 1fr kayar (pürüzsüz açılır/kapanır), kapalıyken odaklanamaz. */}
      <div className="side-sec-fold" data-open={!closed} inert={closed || undefined}>
        <div className="side-sec-body">{children}</div>
      </div>
    </section>
  );
}

/** Satır: solda sabit simge yuvası (gezinme simgeleriyle aynı eksen), ortada ad, sağda isteğe bağlı sayı. */
function SideRow({ title, onClick, lead, end, children }: { title: string; onClick(): void; lead?: ReactNode; end?: ReactNode; children: ReactNode }) {
  return (
    <button type="button" className="side-row" title={title} onClick={onClick}>
      <span className="side-lead">{lead}</span><span className="side-row-text">{children}</span>{end}
    </button>
  );
}

function ActiveAgents() {
  const agents = useStore((s) => s.agents);
  const terminals = useStore((s) => s.terminals);
  const projects = useStore((s) => s.projects);
  const settings = useStore((s) => s.settings);
  const go = useStore((s) => s.go);
  const view = useMemo(() => {
    const tmap = new Map(terminals.map((t) => [t.id, t]));
    const pmap = new Map(projects.map((p) => [p.id, p]));
    const tabs = readTabNames(settings);
    const live = sortAgents(agents.filter((a) => !isFinishedAgent(a)));
    return {
      total: live.length,
      rows: live.slice(0, MAX_AGENTS).map((a) => ({
        a, label: AGENT_LABEL[a.state] ?? AGENT_LABEL.unknown,
        name: agentDisplayName(a, tmap, pmap, tabs),
      })),
    };
  }, [agents, terminals, projects, settings]);
  if (view.total === 0) return <span className="side-empty meta faint">{t("Çalışan ajan yok", "No agents running")}</span>;
  return (
    <>
      {view.rows.map(({ a, label, name }) => (
        <SideRow key={a.session_id} title={`${name} · ${label.text}`}
          lead={<Dot tone={label.tone} pulse={label.pulse} shape={label.shape} label={label.text} />}
          onClick={() => (a.terminal_id ? go("terminals", { terminalId: a.terminal_id })
            : a.project_id ? go("project", { projectId: a.project_id }) : go("terminals"))}>
          {name}
        </SideRow>
      ))}
      {view.total > MAX_AGENTS && (
        <SideRow title={t("Tüm ajanlar ve terminaller", "All agents and terminals")} onClick={() => go("terminals")}>+{view.total - MAX_AGENTS} {t("ajan daha", "more agents")}</SideRow>
      )}
    </>
  );
}

export function TaskSummaryContent({
  tasks,
  attentionCount,
  now,
  onOpenTasks,
  onOpenAttention,
}: {
  tasks: Task[];
  attentionCount: number;
  now: number;
  onOpenTasks(): void;
  onOpenAttention(): void;
}) {
  const { fresh, old } = useMemo(
    () => splitTasks(tasks.filter((t) => !isClosedTaskStatus(t.status)), now),
    [tasks, now],
  );
  const openCount = fresh.length;
  const oldCount = old.length;
  const taskTitle = t(`${openCount} açık görev${oldCount > 0 ? ` · ${oldCount} eski` : ""} · Şefler sayfasını aç`, `${openCount} open task${openCount === 1 ? "" : "s"}${oldCount > 0 ? ` · ${oldCount} old` : ""} · open the Chiefs page`);
  return (
    <>
      <SideRow title={taskTitle} onClick={onOpenTasks} lead={<Icon as={ListChecks} size={15} />}
        end={<span className="side-count" data-zero={openCount === 0}>{openCount}</span>}>
        {t("Açık görev", "Open tasks")}
        {oldCount > 0 && <span className="side-stale meta faint"> · {oldCount} {t("eski", "old")}</span>}
      </SideRow>
      <SideRow title={t(`${attentionCount} oturum dikkat bekliyor · Ajanlar sayfasını aç`, `${attentionCount} session${attentionCount === 1 ? " needs" : "s need"} attention · open the Agents page`)} onClick={onOpenAttention}
        lead={<Icon as={BellRing} size={15} />}
        end={<span className="side-count" data-zero={attentionCount === 0} data-warn={attentionCount > 0}>{attentionCount}</span>}>
        {t("Dikkat bekliyor", "Need attention")}
      </SideRow>
    </>
  );
}

function TaskSummary() {
  const tasks = useStore((s) => s.tasks);
  const attention = useStore((s) => s.attention);
  const go = useStore((s) => s.go);
  const now = useNow();
  return (
    <TaskSummaryContent
      tasks={tasks}
      attentionCount={attention.length}
      now={now}
      onOpenTasks={() => go("chiefs")}
      onOpenAttention={() => go("terminals")}
    />
  );
}

function QuickProjects() {
  const projects = useStore((s) => s.projects);
  const settings = useStore((s) => s.settings);
  const go = useStore((s) => s.go);
  const now = useNow();
  const list = useMemo(() => orderedProjects(projects, settings, now).slice(0, RECENT_PROJECT_LIMIT), [projects, settings, now]);
  if (list.length === 0) return <span className="side-empty meta faint">{t("Proje yok", "No projects")}</span>;
  return (
    <>
      {list.map((p) => (
        <SideRow key={p.id} title={p.name} onClick={() => go("project", { projectId: p.id })}>{p.name}</SideRow>
      ))}
    </>
  );
}

function bar(pct: number | null) {
  const v = pct == null ? 0 : Math.max(0, Math.min(100, pct));
  return (
    <span className="side-bar" data-level={pct == null ? "none" : v >= 90 ? "high" : v >= 70 ? "mid" : "low"} aria-hidden="true">
      <i style={{ width: `${v}%` }} />
    </span>
  );
}

function LimitMini() {
  const accounts = useStore((s) => s.accounts);
  const selected = useStore((s) => s.selectedAccounts);
  const limit = useStore((s) => s.limit);
  const go = useStore((s) => s.go);
  const now = useNow();
  const sum = limitSummary(accounts, selected, limit, now);
  if (sum.source === "none") {
    return <SideRow title={t("Limit ölçümü yok · Limit sayfasını aç", "No limit measurement · open the Limits page")} onClick={() => go("panel", { panelId: "limit" })}>{t("Limit: ölçüm yok", "Limit: no measurement")}</SideRow>;
  }
  const text = `${t("5 saat", "5 hours")} ${formatPct(sum.fivePct)}, ${t("hafta", "week")} ${formatPct(sum.weekPct)}${sum.stale ? t(" (eski ölçüm)", " (old measurement)") : ""}`;
  return (
    <button type="button" className="side-limit" title={`${text} · ${t("Limit sayfasını aç", "open the Limits page")}`} aria-label={`Limit: ${text}`}
      data-stale={sum.stale || undefined} onClick={() => go("panel", { panelId: "limit" })}>
      <span className="side-limit-line"><span>{t("5s", "5h")}</span>{bar(sum.fivePct)}<span className="mono">{formatPct(sum.fivePct)}</span></span>
      <span className="side-limit-line"><span>{t("Hft", "Wk")}</span>{bar(sum.weekPct)}<span className="mono">{formatPct(sum.weekPct)}</span></span>
    </button>
  );
}

/** Gezinme düğmeleriyle Ayarlar arasındaki dolgu: ajanlar, görevler, son projeler, limit, kısayollar. */
export function SideSections() {
  return (
    <div className="side-sections">
      <SideSection id="agents" title={t("Aktif ajanlar", "Active agents")}><ActiveAgents /></SideSection>
      <SideSection id="tasks" title={t("Görevler", "Tasks")}><TaskSummary /></SideSection>
      <SideSection id="projects" title={t("Son projeler", "Recent projects")}><QuickProjects /></SideSection>
      <SideSection id="limit" title="Limit"><LimitMini /></SideSection>
      <div className="side-shortcuts">
        <ObsidianButton variant="side" label={t("Obsidian'da aç", "Open in Obsidian")} />
      </div>
    </div>
  );
}
