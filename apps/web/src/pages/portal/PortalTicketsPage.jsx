import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { api } from "../../lib/api";

const STATUS_LABEL = {
  new: "New",
  triage: "Triage",
  in_progress: "In Progress",
  waiting_on_requester: "Waiting on You",
  waiting_on_third_party: "Waiting on Third Party",
  resolved: "Resolved",
  closed: "Closed",
  cancelled: "Cancelled",
};

const STATUS_STYLES = {
  new: "bg-amber-50 text-amber-700 border-amber-200",
  triage: "bg-violet-50 text-violet-700 border-violet-200",
  in_progress: "bg-sky-50 text-sky-700 border-sky-200",
  waiting_on_requester: "bg-orange-50 text-orange-700 border-orange-200",
  waiting_on_third_party: "bg-fuchsia-50 text-fuchsia-700 border-fuchsia-200",
  resolved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  closed: "bg-slate-100 text-slate-600 border-slate-200",
  cancelled: "bg-slate-100 text-slate-500 border-slate-200",
};

export default function PortalTicketsPage() {
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");

  useEffect(() => {
    api
      .listTickets()
      .then(setTickets)
      .catch(() => setTickets([]))
      .finally(() => setLoading(false));
  }, []);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return tickets;
    return tickets.filter((t) =>
      [`#${t.reference}`, t.title, t.status].join(" ").toLowerCase().includes(q),
    );
  }, [tickets, query]);

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-4xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              Your requests
            </p>
            <h1 className="mt-1 text-xl font-semibold text-[#344554]">
              My tickets
            </h1>
          </div>
          <Link
            to="/portal/new"
            className="inline-flex h-9 items-center gap-2 rounded-lg bg-gradient-to-r from-[#087ec4] to-[#1268d5] px-3.5 text-xs font-semibold text-white shadow-sm hover:-translate-y-px"
          >
            <Plus size={14} />
            New request
          </Link>
        </div>

        <label className="mt-4 flex h-9 items-center gap-2 rounded border border-[#dce5ec] bg-white px-3">
          <Search size={14} className="text-slate-400" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search your tickets…"
            className="min-w-0 flex-1 bg-transparent text-xs outline-none"
          />
        </label>

        <div className="mt-4 space-y-2">
          {loading && <p className="text-xs text-slate-500">Loading…</p>}
          {!loading && visible.length === 0 && (
            <div className="rounded border border-dashed border-slate-300 bg-white py-12 text-center">
              <p className="text-sm font-semibold text-slate-700">No tickets yet</p>
              <p className="mt-1 text-xs text-slate-500">
                Report an incident to get started.
              </p>
            </div>
          )}
          {visible.map((t) => (
            <Link
              key={t.ticket_id}
              to={`/portal/tickets/${t.ticket_id}`}
              className="block rounded-lg border border-[#e2eaf0] bg-white p-4 transition hover:border-[#c7d9e8] hover:shadow-sm"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <span className="text-xs font-semibold text-[#1686c7]">
                    #{t.reference}
                  </span>
                  <p className="mt-1 truncate text-sm font-semibold text-[#394754]">
                    {t.title}
                  </p>
                </div>
                <span
                  className={`shrink-0 rounded border px-2 py-0.5 text-[10px] font-semibold ${STATUS_STYLES[t.status]}`}
                >
                  {STATUS_LABEL[t.status]}
                </span>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </main>
  );
}