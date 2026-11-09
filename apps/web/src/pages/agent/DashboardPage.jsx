import { Link } from "react-router-dom";
import { api } from "../../lib/api";
import { useAsync } from "../../lib/useAsync";
import { useAuth } from "../../state/useAuth";
import { humanize } from "../../lib/format";
import { TICKET_STATUS_LABEL, SR_STATUS_LABEL } from "../../lib/workflow";
import { Card, ErrorNote, PageHeader, Spinner, Stat } from "../../components/ui";

function Bars({ rows, color = "bg-[#1686c7]", empty = "Nothing to show." }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  if (!rows.length) return <p className="text-sm text-slate-400">{empty}</p>;
  return (
    <ul className="space-y-2">
      {rows.map((r) => (
        <li key={r.label} className="flex items-center gap-3 text-sm">
          <span className="w-36 shrink-0 truncate text-slate-600">{r.label}</span>
          <span className="h-2.5 flex-1 overflow-hidden rounded-full bg-slate-100">
            <span className={`block h-full rounded-full ${color}`} style={{ width: `${(r.value / max) * 100}%` }} />
          </span>
          <span className="w-8 text-right font-semibold tabular-nums text-[#26384a]">{r.value}</span>
        </li>
      ))}
    </ul>
  );
}

/** Shared by the agent dashboard and the admin overview. */
export function DashboardView() {
  const { data: d, loading, error, reload } = useAsync(() => api.dashboard(), []);
  if (loading && !d) return <Spinner />;
  if (error && !d) return <div className="p-6"><ErrorNote onRetry={reload}>{error}</ErrorNote></div>;
  const t = d.tickets, q = d.requests;
  const statusRows = Object.entries(t.by_status).map(([k, v]) => ({ label: TICKET_STATUS_LABEL[k] ?? humanize(k), value: v }));
  const prioRows = ["urgent", "high", "normal", "low"].filter((p) => t.by_priority[p]).map((p) => ({ label: humanize(p), value: t.by_priority[p] }));

  return (
    <div className="mx-auto w-full max-w-6xl space-y-5 p-4 sm:p-6">
      <div>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Tickets</h3>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <Stat label="Open" value={t.open} />
          <Stat label="Unassigned" value={t.unassigned} tone={t.unassigned ? "warn" : "default"} />
          <Stat label="Assigned to me" value={t.mine} />
          <Stat label="SLA breached" value={t.breached} tone={t.breached ? "bad" : "good"} />
          <Stat label="Resolution SLA met" value={t.sla_resolution_met_pct == null ? "-" : `${t.sla_resolution_met_pct}%`} hint="finished tickets" />
        </div>
        <p className="mt-2 text-xs text-slate-400">{t.created_7d} created and {t.resolved_7d} resolved in the last 7 days. <Link to="/agent/tickets" className="font-semibold text-[#1686c7]">Open the queue</Link></p>
      </div>

      <div>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Service requests</h3>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Open" value={q.open} />
          <Stat label="Awaiting approval" value={q.awaiting_approval} tone={q.awaiting_approval ? "warn" : "default"} />
          <Stat label="Ready to start" value={q.to_start} />
          <Stat label="In fulfilment" value={q.in_fulfilment} />
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Tickets by status"><Bars rows={statusRows} /></Card>
        <Card title="Open tickets by priority"><Bars rows={prioRows} color="bg-amber-500" /></Card>
        <Card title="How old are the open tickets?"><Bars rows={t.age_bands.map((b) => ({ label: b.label, value: b.count }))} color="bg-violet-500" /></Card>
        <Card title="Open work by agent"><Bars rows={t.by_agent.map((a) => ({ label: a.name, value: a.open }))} color="bg-teal-500" /></Card>
        <Card title="Open work by group"><Bars rows={t.by_group.map((g) => ({ label: g.name, value: g.open }))} color="bg-sky-500" /></Card>
        <Card title="Requests by status"><Bars rows={Object.entries(q.by_status).map(([k, v]) => ({ label: SR_STATUS_LABEL[k] ?? humanize(k), value: v }))} color="bg-indigo-500" /></Card>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const { me } = useAuth();
  return (
    <>
      <PageHeader title={`Hello, ${(me?.full_name ?? "").split(" ")[0] || "there"}`} subtitle="Where the service desk stands right now." />
      <DashboardView />
    </>
  );
}
