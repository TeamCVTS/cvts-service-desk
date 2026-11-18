import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { api } from "../../lib/api";

const STATUS_LABEL = {
  new: "New",
  in_progress: "In Progress",
  received: "Received",
  closed: "Closed",
  cancelled: "Cancelled",
};

const STATUS_STYLES = {
  new: "bg-sky-50 text-sky-700 border-sky-200",
  in_progress: "bg-amber-50 text-amber-700 border-amber-200",
  received: "bg-violet-50 text-violet-700 border-violet-200",
  closed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  cancelled: "bg-slate-100 text-slate-500 border-slate-200",
};

const PRIORITY_DOT = {
  urgent: "bg-red-500",
  high: "bg-orange-500",
  normal: "bg-emerald-500",
  low: "bg-slate-400",
};

export default function ChangesPage() {
  const [changes, setChanges] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  useEffect(() => {
    setLoading(true);
    setError("");
    api
      .listChanges(statusFilter || undefined)
      .then(setChanges)
      .catch((e) => setError(e.message ?? "Failed to load changes"))
      .finally(() => setLoading(false));
  }, [statusFilter]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return changes;
    return changes.filter((c) =>
      [`#${c.reference}`, c.title, c.status].join(" ").toLowerCase().includes(q),
    );
  }, [changes, query]);

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-5xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              Change management
            </p>
            <h1 className="mt-1 text-xl font-semibold text-[#344554]">
              Changes
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Planned alterations to services and infrastructure.
            </p>
          </div>
          <Link
            to="/admin/changes/new"
            className="inline-flex h-9 items-center gap-2 rounded-lg bg-gradient-to-r from-[#087ec4] to-[#1268d5] px-3.5 text-xs font-semibold text-white shadow-sm"
          >
            <Plus size={14} />
            New change
          </Link>
        </div>

        {error && (
          <div className="mt-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="mt-4 flex flex-wrap gap-2">
          <label className="flex h-9 min-w-[200px] flex-1 items-center gap-2 rounded border border-[#dce5ec] bg-white px-3">
            <Search size={14} className="text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search changes…"
              className="min-w-0 flex-1 bg-transparent text-xs outline-none"
            />
          </label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded border border-[#dce5ec] bg-white px-2 text-xs text-slate-600"
          >
            <option value="">All statuses</option>
            {Object.entries(STATUS_LABEL).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-4 space-y-2">
          {loading && <p className="text-xs text-slate-500">Loading…</p>}
          {!loading && visible.length === 0 && (
            <div className="rounded border border-dashed border-slate-300 bg-white py-12 text-center">
              <p className="text-sm font-semibold text-slate-700">No changes</p>
              <p className="mt-1 text-xs text-slate-500">
                Create a change request to plan your first alteration.
              </p>
            </div>
          )}
          {visible.map((c) => (
            <Link
              key={c.ticket_id}
              to={`/admin/changes/${c.ticket_id}`}
              className="block rounded-lg border border-[#e2eaf0] bg-white p-4 transition hover:border-[#c7d9e8] hover:shadow-sm"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-[#1686c7]">
                      #{c.reference}
                    </span>
                    <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                      <span
                        className={`h-2 w-2 rounded-sm ${PRIORITY_DOT[c.priority] ?? "bg-slate-400"}`}
                      />
                      {c.priority}
                    </span>
                    {c.change_detail?.risk && (
                      <span className="rounded border border-slate-200 px-1.5 py-0.5 text-[10px] text-slate-500">
                        Risk: {c.change_detail.risk}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 truncate text-sm font-semibold text-[#394754]">
                    {c.title}
                  </p>
                </div>
                <span
                  className={`shrink-0 rounded border px-2 py-0.5 text-[10px] font-semibold ${STATUS_STYLES[c.status]}`}
                >
                  {STATUS_LABEL[c.status]}
                </span>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </main>
  );
}