import { Link } from "react-router-dom";
import { api } from "../../lib/api";
import { useAsync } from "../../lib/useAsync";
import { useAuth } from "../../state/useAuth";
import { humanize } from "../../lib/format";
import { Card, ErrorNote, PageHeader, Spinner, Stat } from "../../components/ui";

function Bars({ rows, color = "bg-[#1686c7]", empty = "Nothing to show." }) {
  const max = Math.max(1, ...rows.map((row) => row.value));
  if (!rows.length) return <p className="text-sm text-slate-400">{empty}</p>;

  return (
    <ul className="space-y-3">
      {rows.map((row) => (
        <li key={row.label} className="flex items-center gap-3 text-sm">
          <span className="w-36 shrink-0 truncate text-slate-600">{row.label}</span>
          <span className="h-2.5 flex-1 overflow-hidden rounded-full bg-slate-100">
            <span
              className={`block h-full rounded-full ${color}`}
              style={{ width: `${(row.value / max) * 100}%` }}
            />
          </span>
          <span className="w-8 text-right font-semibold tabular-nums text-[#26384a]">
            {row.value}
          </span>
        </li>
      ))}
    </ul>
  );
}

function fmtHours(value) {
  if (value == null) return "—";
  if (value < 1) return `${Math.round(value * 60)} min`;
  return `${value.toFixed(1)} hrs`;
}

/** Uses the tenant-scoped DashboardSummary returned by GET /dashboard/summary. */
export function DashboardView() {
  const { data: d, loading, error, reload } = useAsync(
    () => api.dashboard(),
    [],
  );

  if (loading && !d) return <Spinner />;
  if (error && !d) {
    return (
      <div className="p-6">
        <ErrorNote onRetry={reload}>{error}</ErrorNote>
      </div>
    );
  }
  if (!d) return null;

  const volume = d.volume;
  const sla = d.sla;
  const slaBreaches = sla.response_breached + sla.resolution_breached;
  const ageRows = d.age_bands.map((band) => ({
    label: band.label,
    value: band.count,
  }));
  const groupRows = d.group_workload.map((group) => ({
    label: group.group_name,
    value: group.open_count,
  }));

  return (
    <div className="mx-auto w-full max-w-6xl space-y-5 p-4 sm:p-6">
      <section>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
          Ticket overview
        </h3>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Open tickets" value={volume.open_total} />
          <Stat label="New this week" value={volume.new_this_week} />
          <Stat label="Resolved this week" value={volume.resolved_this_week} />
          <Stat
            label="SLA breaches"
            value={slaBreaches}
            tone={slaBreaches ? "bad" : "good"}
            hint="Response + resolution"
          />
        </div>
        <p className="mt-2 text-xs text-slate-400">
          {volume.closed_this_week} closed and {volume.reopened_this_week} reopened
          in the last 7 days.{" "}
          <Link to="/agent/tickets" className="font-semibold text-[#1686c7]">
            Open the queue
          </Link>
        </p>
      </section>

      <section className="grid grid-cols-2 gap-3 md:grid-cols-3">
        <Stat
          label="Average resolution"
          value={fmtHours(volume.avg_resolution_hours)}
          hint={
            volume.median_resolution_hours == null
              ? "Median unavailable"
              : `Median ${fmtHours(volume.median_resolution_hours)}`
          }
        />
        <Stat label="Tickets with SLA" value={sla.total_with_sla} />
        <Stat
          label="Knowledge articles"
          value={d.knowledge.published_articles}
          hint={`${d.knowledge.draft_articles} drafts · ${d.knowledge.in_review_articles} in review`}
        />
      </section>

      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Open tickets by age">
          <Bars rows={ageRows} color="bg-violet-500" />
        </Card>
        <Card title="Open workload by group">
          <Bars rows={groupRows} color="bg-teal-500" empty="No resolver groups yet." />
        </Card>
        <Card title="SLA response performance">
          <Bars
            rows={[
              { label: "Met", value: sla.response_met },
              { label: "Breached", value: sla.response_breached },
              { label: "Running", value: sla.response_running },
            ]}
            color="bg-sky-500"
          />
        </Card>
        <Card title="SLA resolution performance">
          <Bars
            rows={[
              { label: "Met", value: sla.resolution_met },
              { label: "Breached", value: sla.resolution_breached },
              { label: "Running", value: sla.resolution_running },
            ]}
            color="bg-amber-500"
          />
        </Card>
      </div>

      <Card title="Needs attention">
        {d.needs_attention.length ? (
          <ul className="divide-y divide-slate-100">
            {d.needs_attention.map((ticket) => (
              <li key={ticket.ticket_id} className="py-3 first:pt-0 last:pb-0">
                <Link
                  to={`/agent/tickets/${ticket.ticket_id}`}
                  className="flex flex-wrap items-center justify-between gap-2 hover:text-[#1686c7]"
                >
                  <span className="min-w-0">
                    <span className="mr-2 text-xs font-semibold text-slate-400">
                      #{ticket.reference}
                    </span>
                    <span className="text-sm font-medium text-[#344554]">
                      {ticket.title}
                    </span>
                  </span>
                  <span className="text-xs text-slate-500">
                    {humanize(ticket.priority)} · {humanize(ticket.status)}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-slate-400">No tickets currently need attention.</p>
        )}
      </Card>
    </div>
  );
}

export default function DashboardPage() {
  const { me } = useAuth();
  return (
    <>
      <PageHeader
        title={`Hello, ${(me?.full_name ?? "").split(" ")[0] || "there"}`}
        subtitle="Where the service desk stands right now."
      />
      <DashboardView />
    </>
  );
}
