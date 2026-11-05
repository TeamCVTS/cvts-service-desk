import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { api } from "../../lib/api";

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

const PRIORITY_DOT = {
  urgent: "bg-red-500",
  high: "bg-orange-500",
  normal: "bg-emerald-500",
  low: "bg-slate-400",
};

const STATUS_LABEL = {
  new: "New",
  triage: "Triage",
  in_progress: "In Progress",
  waiting_on_requester: "Waiting on Requester",
  waiting_on_third_party: "Waiting on Third Party",
  resolved: "Resolved",
  closed: "Closed",
  cancelled: "Cancelled",
};

export default function TicketsPage() {
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [filterMine, setFilterMine] = useState(false);
  const [filterStatus, setFilterStatus] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const data = await api.listTickets({
        mine: filterMine,
        status: filterStatus || undefined,
      });
      setTickets(data);
    } catch (err) {
      setError(err.message ?? "Failed to load tickets");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, [filterMine, filterStatus]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return tickets;
    return tickets.filter((t) =>
      [`#${t.reference}`, t.title, t.status, t.priority]
        .join(" ")
        .toLowerCase()
        .includes(q),
    );
  }, [tickets, query]);

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-6xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              Tickets
            </p>
            <h1 className="mt-1 text-xl font-semibold text-[#344554]">
              Ticket queue
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Incidents and service requests
            </p>
          </div>
          <CreateTicketButton onCreated={refresh} />
        </div>

        {error && (
          <div className="mt-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="mt-5 flex flex-wrap items-center gap-2">
          <label className="flex h-9 flex-1 items-center gap-2 rounded border border-[#dce5ec] bg-white px-3">
            <Search size={14} className="text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search tickets…"
              className="min-w-0 flex-1 bg-transparent text-xs outline-none"
            />
          </label>
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="h-9 rounded border border-[#dce5ec] bg-white px-2 text-xs text-slate-600"
          >
            <option value="">All statuses</option>
            {Object.entries(STATUS_LABEL).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
          <label className="inline-flex h-9 items-center gap-2 rounded border border-[#dce5ec] bg-white px-3 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={filterMine}
              onChange={(e) => setFilterMine(e.target.checked)}
              className="h-3.5 w-3.5"
            />
            My tickets
          </label>
        </div>

        <div className="mt-4 space-y-2">
          {loading && <p className="text-xs text-slate-500">Loading…</p>}
          {!loading && visible.length === 0 && (
            <div className="rounded-md border border-dashed border-slate-300 bg-white py-12 text-center">
              <p className="text-sm font-semibold text-slate-700">No tickets</p>
              <p className="mt-1 text-xs text-slate-500">
                Create a ticket to get started.
              </p>
            </div>
          )}
          {visible.map((t) => (
            <Link
              key={t.ticket_id}
              to={`/tickets/${t.ticket_id}`}
              className="block rounded-lg border border-[#e2eaf0] bg-white p-4 transition hover:border-[#c7d9e8] hover:shadow-[0_10px_28px_rgba(20,58,82,0.09)]"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-[#1686c7]">
                      #{t.reference}
                    </span>
                    <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                      <span
                        className={`h-2 w-2 rounded-sm ${PRIORITY_DOT[t.priority]}`}
                      />
                      {t.priority}
                    </span>
                  </div>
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

function CreateTicketButton({ onCreated }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-flex h-9 items-center gap-2 rounded-lg bg-gradient-to-r from-[#087ec4] to-[#1268d5] px-3.5 text-xs font-semibold text-white shadow-[0_5px_14px_rgba(18,104,213,0.17)] transition hover:-translate-y-px"
      >
        <Plus size={14} />
        Create ticket
      </button>
      {open && (
        <CreateTicketModal
          onClose={() => setOpen(false)}
          onCreated={() => {
            setOpen(false);
            onCreated();
          }}
        />
      )}
    </>
  );
}

function CreateTicketModal({ onClose, onCreated }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [type, setType] = useState("incident");
  const [priority, setPriority] = useState("normal");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      await api.createTicket({
        title: title.trim(),
        description: description.trim(),
        type,
        priority,
      });
      onCreated();
    } catch (err) {
      setError(err.message ?? "Create failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      role="presentation"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4"
    >
      <form
        onSubmit={submit}
        role="dialog"
        aria-modal="true"
        className="w-full max-w-lg rounded-lg border border-slate-200 bg-white shadow-2xl"
      >
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <h2 className="text-base font-semibold text-[#394754]">Create ticket</h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1.5 text-slate-400 hover:bg-slate-100"
          >
            ✕
          </button>
        </div>
        <div className="space-y-3 p-5">
          {error && (
            <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}
          <label className="block text-xs font-semibold text-slate-600">
            Title
            <input
              required
              autoFocus
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
            />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block text-xs font-semibold text-slate-600">
              Type
              <select
                value={type}
                onChange={(e) => setType(e.target.value)}
                className="mt-1.5 h-10 w-full rounded border border-slate-300 px-2 text-sm font-normal outline-none"
              >
                <option value="incident">Incident</option>
                <option value="service_request">Service Request</option>
                <option value="change">Change</option>
              </select>
            </label>
            <label className="block text-xs font-semibold text-slate-600">
              Priority
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="mt-1.5 h-10 w-full rounded border border-slate-300 px-2 text-sm font-normal outline-none"
              >
                <option value="low">Low</option>
                <option value="normal">Normal</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
            </label>
          </div>
          <label className="block text-xs font-semibold text-slate-600">
            Description
            <textarea
              required
              rows={5}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1.5 w-full rounded border border-slate-300 px-3 py-2 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
            />
          </label>
        </div>
        <div className="flex justify-end gap-2 border-t border-slate-100 px-5 py-3">
          <button
            type="button"
            onClick={onClose}
            className="h-9 rounded border border-slate-200 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex h-9 items-center gap-1.5 rounded bg-[#087df0] px-3 text-xs font-semibold text-white hover:bg-[#086fd3] disabled:opacity-60"
          >
            {submitting ? "Creating…" : "Create"}
          </button>
        </div>
      </form>
    </div>
  );
}