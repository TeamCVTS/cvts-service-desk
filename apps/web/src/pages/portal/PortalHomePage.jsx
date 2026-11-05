import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Plus } from "lucide-react";
import { api } from "../../lib/api";

export default function PortalHomePage() {
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .listTickets()
      .then(setTickets)
      .catch(() => setTickets([]))
      .finally(() => setLoading(false));
  }, []);

  const open = tickets.filter(
    (t) => t.status !== "resolved" && t.status !== "closed",
  );
  const resolved = tickets.filter(
    (t) => t.status === "resolved" || t.status === "closed",
  );

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-3xl">
        <div className="rounded-2xl border border-sky-100 bg-gradient-to-br from-white to-sky-50/40 p-6 shadow-sm sm:p-8">
          <span className="inline-flex items-center gap-2 rounded-full border border-sky-100 bg-white px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.12em] text-[#1686c7]">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            CVTS service portal
          </span>
          <h1 className="mt-3 text-2xl font-semibold tracking-tight text-[#26384a]">
            How can we help?
          </h1>
          <p className="mt-1.5 max-w-md text-sm text-[#71808d]">
            Report an issue, track your requests, and stay updated on progress.
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            <Link
              to="/portal/new"
              className="inline-flex h-9 items-center gap-2 rounded-lg bg-gradient-to-r from-[#087ec4] to-[#1268d5] px-3.5 text-xs font-semibold text-white shadow-sm hover:-translate-y-px"
            >
              <Plus size={14} />
              Report an incident
            </Link>
            <Link
              to="/portal/tickets"
              className="inline-flex h-9 items-center gap-2 rounded-lg border border-[#d1dce5] bg-white px-3 text-xs font-semibold text-[#526372] hover:bg-slate-50"
            >
              My tickets
            </Link>
          </div>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <section className="rounded-lg border border-[#e1e9ef] bg-white p-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              Open
            </p>
            <p className="mt-1 text-2xl font-semibold text-[#344554]">
              {loading ? "…" : open.length}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Active tickets you're tracking
            </p>
            {!loading && open.length > 0 && (
              <ul className="mt-3 space-y-1.5 border-t border-slate-100 pt-3">
                {open.slice(0, 3).map((t) => (
                  <li key={t.ticket_id}>
                    <Link
                      to={`/portal/tickets/${t.ticket_id}`}
                      className="flex items-center justify-between gap-2 rounded px-2 py-1 text-xs text-slate-700 hover:bg-slate-50"
                    >
                      <span className="min-w-0 flex-1 truncate">
                        <span className="font-semibold text-[#1686c7]">
                          #{t.reference}
                        </span>{" "}
                        {t.title}
                      </span>
                      <ArrowRight size={12} className="shrink-0 text-slate-400" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <section className="rounded-lg border border-[#e1e9ef] bg-white p-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              Resolved
            </p>
            <p className="mt-1 text-2xl font-semibold text-[#344554]">
              {loading ? "…" : resolved.length}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Past tickets you can review or reopen
            </p>
            {!loading && resolved.length > 0 && (
              <ul className="mt-3 space-y-1.5 border-t border-slate-100 pt-3">
                {resolved.slice(0, 3).map((t) => (
                  <li key={t.ticket_id}>
                    <Link
                      to={`/portal/tickets/${t.ticket_id}`}
                      className="flex items-center justify-between gap-2 rounded px-2 py-1 text-xs text-slate-700 hover:bg-slate-50"
                    >
                      <span className="min-w-0 flex-1 truncate">
                        <span className="font-semibold text-[#1686c7]">
                          #{t.reference}
                        </span>{" "}
                        {t.title}
                      </span>
                      <ArrowRight size={12} className="shrink-0 text-slate-400" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}