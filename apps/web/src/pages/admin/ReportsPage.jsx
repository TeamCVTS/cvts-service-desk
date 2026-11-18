import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  BarChart3,
  CheckCircle2,
  Clock3,
  Download,
  Filter,
  TrendingUp,
  Users,
  X,
} from "lucide-react";
import { api } from "../../lib/api";

const STATUS_LABEL = {
  new: "New",
  triage: "Triage",
  pending_approval: "Pending approval",
  in_progress: "In Progress",
  waiting_on_requester: "Waiting on Requester",
  waiting_on_third_party: "Waiting on 3rd Party",
  resolved: "Resolved",
  closed: "Closed",
  cancelled: "Cancelled",
};

const PRIORITY_DOT = {
  urgent: "bg-red-500",
  high: "bg-orange-500",
  normal: "bg-emerald-500",
  low: "bg-slate-400",
};

const PERIOD_OPTIONS = [
  { value: "", label: "All time" },
  { value: "7", label: "Last 7 days" },
  { value: "30", label: "Last 30 days" },
  { value: "90", label: "Last 90 days" },
];

function fmtHours(h) {
  if (h === null || h === undefined) return "—";
  if (h < 1) return `${Math.round(h * 60)} min`;
  if (h < 24) return `${h.toFixed(1)} h`;
  return `${(h / 24).toFixed(1)} days`;
}

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [period, setPeriod] = useState("");
  const [customerId, setCustomerId] = useState("");
  const [groupId, setGroupId] = useState("");
  const [serviceId, setServiceId] = useState("");

  const hasActiveFilter = period || customerId || groupId || serviceId;

  const [exporting, setExporting] = useState(false);

  async function handleExport() {
    setExporting(true);
    try {
      const { csv } = await api.downloadTicketCsv({
        customer_id: customerId || undefined,
        group_id: groupId || undefined,
        service_id: serviceId || undefined,
        period_days: period ? Number(period) : undefined,
      });
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `cvts-tickets-${new Date().toISOString().slice(0, 10)}.csv`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 0);
    } catch (err) {
      setError(err.message ?? "Export failed");
    } finally {
      setExporting(false);
    }
  }

  function buildFilters() {
    return {
      period_days: period ? Number(period) : undefined,
      customer_id: customerId || undefined,
      group_id: groupId || undefined,
      service_id: serviceId || undefined,
    };
  }

  useEffect(() => {
    setLoading(true);
    setError("");
    api
      .getDashboardSummary(buildFilters())
      .then(setData)
      .catch((e) => setError(e.message ?? "Failed to load dashboard"))
      .finally(() => setLoading(false));
  }, [period, customerId, groupId, serviceId]);

  function resetFilters() {
    setPeriod("");
    setCustomerId("");
    setGroupId("");
    setServiceId("");
  }

  if (loading && !data) {
    return <main className="p-8 text-sm text-slate-500">Loading dashboard…</main>;
  }
  if (error) {
    return (
      <main className="p-8">
        <p className="text-sm text-rose-700">{error}</p>
      </main>
    );
  }
  if (!data) return null;

  const {
    volume,
    sla,
    age_bands,
    group_workload,
    needs_attention,
    knowledge,
    filter_options,
    applied_filters,
    computed_at,
  } = data;

  const maxAge = Math.max(1, ...age_bands.map((b) => b.count));
  const slaResponseTotal =
    sla.response_met + sla.response_breached + sla.response_running;
  const slaResolutionTotal =
    sla.resolution_met + sla.resolution_breached + sla.resolution_running;

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-7xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              Service operations
            </p>
            <h1 className="mt-1 text-xl font-semibold text-[#344554]">
              Manager dashboard
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Live metrics from the ticket database.
            </p>
          </div>
          <span className="text-[11px] text-slate-500">
            {loading ? (
              "Refreshing…"
            ) : (
              <>Computed {new Date(computed_at).toLocaleString()}</>
            )}
          </span>
        </div>

        {/* Filter bar */}
        <div className="mt-4 rounded-lg border border-[#e1e9ef] bg-white p-3">
          <div className="flex flex-wrap items-center gap-2">
            <Filter size={14} className="text-slate-400" />
            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="h-8 rounded border border-slate-200 bg-white px-2 text-xs text-slate-700"
            >
              {PERIOD_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            <select
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              className="h-8 rounded border border-slate-200 bg-white px-2 text-xs text-slate-700"
            >
              <option value="">All customers</option>
              {filter_options.customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <select
              value={groupId}
              onChange={(e) => setGroupId(e.target.value)}
              className="h-8 rounded border border-slate-200 bg-white px-2 text-xs text-slate-700"
            >
              <option value="">All groups</option>
              {filter_options.groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
            <select
              value={serviceId}
              onChange={(e) => setServiceId(e.target.value)}
              className="h-8 rounded border border-slate-200 bg-white px-2 text-xs text-slate-700"
            >
              <option value="">All services</option>
              {filter_options.services.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            {hasActiveFilter && (
              <button
                type="button"
                onClick={resetFilters}
                className="inline-flex h-8 items-center gap-1 rounded border border-slate-200 px-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                <X size={12} />
                Clear
              </button>
            )}
            {hasActiveFilter && (
              <span className="ml-auto text-[11px] font-medium text-[#1686c7]">
                Filters applied
              </span>
            )}
          </div>
        </div>

        {/* Reopened + KB summary + CSV export */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#e1e9ef] bg-white px-3 py-2">
          <div className="text-xs text-slate-500">
            <span className="font-semibold text-slate-700">
              Reopened this week:
            </span>{" "}
            {volume.reopened_this_week}
            {" · "}
            <span className="font-semibold text-slate-700">KB:</span>{" "}
            {knowledge.published_articles} published
            {knowledge.in_review_articles > 0 && (
              <> · {knowledge.in_review_articles} in review</>
            )}
            {" · "}
            <span className="font-semibold text-slate-700">Feedback:</span>{" "}
            {knowledge.total_feedback_helpful}👍 {knowledge.total_feedback_not_helpful}👎
          </div>
          <button
            type="button"
            onClick={handleExport}
            disabled={exporting}
            className="inline-flex h-8 items-center gap-1.5 rounded border border-slate-200 bg-white px-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <Download size={12} />
            {exporting ? "Exporting…" : "Export filtered tickets (CSV)"}
          </button>
        </div>

        {/* Row 1 — volume cards */}
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <MetricCard
            title="Open tickets"
            value={volume.open_total}
            detail="Unresolved right now"
            icon={BarChart3}
            tone="blue"
            tooltip="Tickets in status new, triage, pending_approval, in_progress, waiting_on_requester, or waiting_on_third_party."
          />
          <MetricCard
            title="New this week"
            value={volume.new_this_week}
            detail="Created in last 7 days"
            icon={TrendingUp}
            tone="violet"
            tooltip="Tickets created in the last 7 days, regardless of current status."
          />
          <MetricCard
            title="Resolved this week"
            value={volume.resolved_this_week}
            detail="Resolved in last 7 days"
            icon={CheckCircle2}
            tone="emerald"
            tooltip="Tickets whose first resolution timestamp falls in the last 7 days. Reopened tickets still count."
          />
          <MetricCard
            title="Avg. resolution"
            value={fmtHours(volume.avg_resolution_hours)}
            detail={
              volume.median_resolution_hours != null
                ? `Median ${fmtHours(volume.median_resolution_hours)}`
                : "No data yet"
            }
            icon={Clock3}
            tone="amber"
            tooltip="Time from ticket creation to first resolution, averaged across resolved tickets. Median shown as secondary."
          />
        </div>

        {/* Row 2 — age bands + SLA */}
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <section className="rounded-xl border border-[#e1e9ef] bg-white p-4 sm:p-5">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-sm font-semibold text-[#3f4f5c]">
                  Backlog by age
                </h2>
                <p className="mt-1 text-[10px] text-slate-400">
                  Open tickets grouped by elapsed age
                </p>
              </div>
              <Clock3 size={16} className="text-slate-400" />
            </div>
            <div className="mt-5 space-y-3">
              {age_bands.map((band) => (
                <div key={band.label}>
                  <div className="mb-1 flex justify-between text-[11px]">
                    <span className="text-slate-600">{band.label}</span>
                    <span className="font-semibold tabular-nums text-slate-700">
                      {band.count}
                    </span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded bg-[#edf2f5]">
                    <div
                      className="h-full rounded bg-[#55a9d8]"
                      style={{
                        width: `${(band.count / maxAge) * 100}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-xl border border-[#e1e9ef] bg-white p-4 sm:p-5">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-sm font-semibold text-[#3f4f5c]">
                  SLA performance
                </h2>
                <p className="mt-1 text-[10px] text-slate-400">
                  Response and resolution outcomes across all tickets
                </p>
              </div>
              <AlertCircle size={16} className="text-slate-400" />
            </div>

            {slaResponseTotal === 0 && slaResolutionTotal === 0 ? (
              <p className="mt-5 text-xs text-slate-500">
                No SLA-tracked tickets yet. Create a ticket to start collecting
                data.
              </p>
            ) : (
              <div className="mt-4 space-y-4">
                <SlaBar
                  title="First response"
                  met={sla.response_met}
                  breached={sla.response_breached}
                  running={sla.response_running}
                />
                <SlaBar
                  title="Resolution"
                  met={sla.resolution_met}
                  breached={sla.resolution_breached}
                  running={sla.resolution_running}
                />
              </div>
            )}
          </section>
        </div>

        {/* Row 3 — groups + attention */}
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <section className="overflow-hidden rounded-xl border border-[#e1e9ef] bg-white">
            <div className="flex items-center justify-between border-b border-[#e8edf1] px-4 py-3">
              <div>
                <h2 className="text-sm font-semibold text-[#3f4f5c]">
                  Group workload
                </h2>
                <p className="mt-1 text-[10px] text-slate-400">
                  Open and unassigned work per resolver group
                </p>
              </div>
              <Users size={16} className="text-slate-400" />
            </div>
            <div className="divide-y divide-[#edf1f4]">
              {group_workload.length === 0 && (
                <p className="px-4 py-6 text-center text-xs text-slate-500">
                  No resolver groups in this filter.
                </p>
              )}
              {group_workload.map((g) => (
                <div key={g.group_id} className="px-4 py-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-[#4c5b67]">
                      {g.group_name}
                    </span>
                    <span className="text-[11px] text-slate-500">
                      {g.open_count} open
                      {g.unassigned_count > 0 && (
                        <span className="ml-2 rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700">
                          {g.unassigned_count} unassigned
                        </span>
                      )}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="overflow-hidden rounded-xl border border-[#e1e9ef] bg-white">
            <div className="flex items-center justify-between border-b border-[#e8edf1] px-4 py-3">
              <div>
                <h2 className="text-sm font-semibold text-[#3f4f5c]">
                  Needs attention
                </h2>
                <p className="mt-1 text-[10px] text-slate-400">
                  Unassigned or high-priority open tickets
                </p>
              </div>
              <AlertCircle size={16} className="text-slate-400" />
            </div>
            <div className="divide-y divide-[#edf1f4]">
              {needs_attention.length === 0 && (
                <p className="px-4 py-6 text-center text-xs text-slate-500">
                  Nothing needs attention in this filter.
                </p>
              )}
              {needs_attention.map((t) => (
                <Link
                  key={t.ticket_id}
                  to={`/agent/tickets/${t.ticket_id}`}
                  className="flex items-start gap-3 px-4 py-3 transition hover:bg-[#fbfcfd]"
                >
                  <span
                    className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                      PRIORITY_DOT[t.priority] ?? "bg-slate-400"
                    }`}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-semibold text-[#4c5b67]">
                      #{t.reference} {t.title}
                    </p>
                    <p className="mt-0.5 text-[10px] text-slate-400">
                      {STATUS_LABEL[t.status] ?? t.status} · created{" "}
                      {new Date(t.created_at).toLocaleString()}
                    </p>
                  </div>
                </Link>
              ))}
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}

function MetricTooltip({ text }) {
  return (
    <span className="group relative ml-1 inline-flex cursor-help">
      <span className="flex h-3.5 w-3.5 items-center justify-center rounded-full bg-slate-200 text-[8px] font-bold text-slate-600">
        i
      </span>
      <span className="pointer-events-none absolute left-1/2 top-full z-10 mt-1 w-56 -translate-x-1/2 rounded bg-slate-900 px-2 py-1.5 text-[10px] font-normal leading-4 text-white opacity-0 shadow-lg transition group-hover:opacity-100">
        {text}
      </span>
    </span>
  );
}

function MetricCard({ title, value, detail, icon: Icon, tone, tooltip }) {
  const toneStyles = {
    blue: "bg-[#eaf5fc] text-[#1686c7]",
    violet: "bg-violet-50 text-violet-700",
    emerald: "bg-emerald-50 text-emerald-700",
    amber: "bg-amber-50 text-amber-700",
  };
  return (
    <section className="rounded-xl border border-[#e1e9ef] bg-white p-4 sm:p-5">
      <div className="flex items-start justify-between">
        <p className="text-xs font-medium text-slate-500">
          {title}
          {tooltip && <MetricTooltip text={tooltip} />}
        </p>
        <span
          className={`flex h-7 w-7 items-center justify-center rounded ${toneStyles[tone]}`}
        >
          <Icon size={14} />
        </span>
      </div>
      <p className="mt-2 text-2xl font-semibold tracking-tight text-[#344554]">
        {value}
      </p>
      <p className="mt-1 text-[10px] text-slate-400">{detail}</p>
    </section>
  );
}

function SlaBar({ title, met, breached, running }) {
  const total = met + breached + running;
  if (total === 0) {
    return (
      <div>
        <div className="mb-1 flex justify-between text-[11px]">
          <span className="text-slate-600">{title}</span>
          <span className="text-slate-400">no data</span>
        </div>
        <div className="h-2 overflow-hidden rounded bg-[#edf2f5]" />
      </div>
    );
  }
  const pct = (n) => (n / total) * 100;
  return (
    <div>
      <div className="mb-1 flex justify-between text-[11px]">
        <span className="text-slate-600">{title}</span>
        <span className="tabular-nums text-slate-500">
          {met} met · {breached} breached · {running} running
        </span>
      </div>
      <div className="flex h-2 overflow-hidden rounded bg-[#edf2f5]">
        <div
          className="bg-emerald-500"
          style={{ width: `${pct(met)}%` }}
          title={`${met} met`}
        />
        <div
          className="bg-rose-500"
          style={{ width: `${pct(breached)}%` }}
          title={`${breached} breached`}
        />
        <div
          className="bg-sky-400"
          style={{ width: `${pct(running)}%` }}
          title={`${running} running`}
        />
      </div>
    </div>
  );
}