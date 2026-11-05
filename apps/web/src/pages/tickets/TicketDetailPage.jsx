import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Send } from "lucide-react";
import { api } from "../../lib/api";
import SlaBadge from "../../components/tickets/SlaBadge";

const STATUSES = [
  "new", "triage", "in_progress", "waiting_on_requester",
  "waiting_on_third_party", "resolved", "closed", "cancelled",
];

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

export default function TicketDetailPage() {
  const { ticketId } = useParams();
  const navigate = useNavigate();
  const [ticket, setTicket] = useState(null);
  const [activities, setActivities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [replyMode, setReplyMode] = useState("public");
  const [replyBody, setReplyBody] = useState("");
  const [statusBusy, setStatusBusy] = useState(false);
  const [resolveSummary, setResolveSummary] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const [t, a] = await Promise.all([
        api.getTicket(ticketId),
        api.listActivities(ticketId),
      ]);
      setTicket(t);
      setActivities(a);
    } catch (err) {
      setError(err.message ?? "Failed to load ticket");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, [ticketId]);

  async function changeStatus(target) {
    if (target === "resolved") {
      const summary = window.prompt(
        "Resolution summary (required):",
        ticket.resolution_summary ?? "",
      );
      if (!summary) return;
      setResolveSummary(summary);
    }
    setStatusBusy(true);
    try {
      await api.changeTicketStatus(
        ticketId,
        target,
        target === "resolved" ? resolveSummary || undefined : undefined,
      );
      await refresh();
    } catch (err) {
      setError(err.message ?? "Status change failed");
    } finally {
      setStatusBusy(false);
    }
  }

  async function sendReply(e) {
    e.preventDefault();
    if (!replyBody.trim()) return;
    try {
      await api.addActivity(ticketId, replyMode, replyBody.trim());
      setReplyBody("");
      await refresh();
    } catch (err) {
      setError(err.message ?? "Reply failed");
    }
  }

  if (loading) {
    return <main className="p-8 text-sm text-slate-500">Loading…</main>;
  }
  if (!ticket) {
    return (
      <main className="p-8">
        <p className="text-sm text-rose-700">{error || "Ticket not found"}</p>
      </main>
    );
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-5xl">
        <button
          type="button"
          onClick={() => navigate("/tickets")}
          className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#1686c7] hover:underline"
        >
          <ArrowLeft size={14} /> Back to queue
        </button>

        {error && (
          <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="rounded-lg border border-[#e2eaf0] bg-white p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-xs">
                <span className="font-semibold text-[#1686c7]">
                  #{ticket.reference}
                </span>
                <span className="rounded border border-slate-200 px-1.5 py-0.5 text-slate-600">
                  {ticket.type}
                </span>
                <span className="rounded border border-slate-200 px-1.5 py-0.5 text-slate-600">
                  {ticket.priority}
                </span>
              </div>
              <h1 className="mt-2 text-lg font-semibold text-[#26384a]">
                {ticket.title}
              </h1>
            </div>
            <div className="flex flex-col items-end gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <SlaBadge
                  dueAt={ticket.response_due_at}
                  result={ticket.response_result}
                  label="Response"
                />
                <SlaBadge
                  dueAt={ticket.resolution_due_at}
                  result={ticket.resolution_result}
                  label="Resolution"
                />
              </div>
              <select
                value={ticket.status}
                disabled={statusBusy}
                onChange={(e) => changeStatus(e.target.value)}
                className="h-9 rounded border border-slate-200 bg-white px-2 text-xs font-semibold text-slate-700"
              >
                {STATUSES.map((s) => (
                  <option key={s} value={s}>{STATUS_LABEL[s]}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="mt-4 whitespace-pre-wrap border-t border-slate-100 pt-4 text-sm text-slate-700">
            {ticket.description}
          </div>

          {ticket.resolution_summary && (
            <div className="mt-4 rounded border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
              <p className="text-[10px] font-bold uppercase tracking-wide">
                Resolution
              </p>
              <p className="mt-1 whitespace-pre-wrap">
                {ticket.resolution_summary}
              </p>
              {ticket.resolved_at && (
                <p className="mt-2 text-[10px] text-emerald-700/70">
                  Resolved {new Date(ticket.resolved_at).toLocaleString()}
                </p>
              )}
            </div>
          )}
        </div>

        <section className="mt-4">
          <h2 className="mb-2 text-sm font-semibold text-slate-800">Activity</h2>
          <ol className="space-y-2">
            {activities.map((a) => (
              <li
                key={a.activity_id}
                className={`rounded-lg border p-3 ${
                  a.kind === "internal"
                    ? "border-amber-200 bg-amber-50"
                    : a.kind === "public"
                    ? "border-slate-200 bg-white"
                    : "border-slate-100 bg-white"
                }`}
              >
                <div className="flex items-center gap-2 text-[11px] text-slate-500">
                  {a.kind !== "system" && (
                    <>
                      <span className="font-semibold text-slate-700">
                        {a.author_name ?? "Agent"}
                      </span>
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 uppercase">
                        {a.kind}
                      </span>
                    </>
                  )}
                  <span className="ml-auto">
                    {new Date(a.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="mt-1 whitespace-pre-wrap text-sm text-slate-700">
                  {a.body}
                </p>
              </li>
            ))}
          </ol>
        </section>

        <form onSubmit={sendReply} className="mt-4 rounded-lg border border-[#e2eaf0] bg-white">
          <div className="flex gap-1 border-b border-slate-100 px-3 pt-2">
            <button
              type="button"
              onClick={() => setReplyMode("public")}
              className={`border-b-2 px-2 py-2 text-xs font-semibold ${
                replyMode === "public"
                  ? "border-blue-600 text-blue-700"
                  : "border-transparent text-slate-500"
              }`}
            >
              Public reply
            </button>
            <button
              type="button"
              onClick={() => setReplyMode("internal")}
              className={`border-b-2 px-2 py-2 text-xs font-semibold ${
                replyMode === "internal"
                  ? "border-amber-500 text-amber-900"
                  : "border-transparent text-slate-500"
              }`}
            >
              Internal note
            </button>
          </div>
          <textarea
            rows={4}
            value={replyBody}
            onChange={(e) => setReplyBody(e.target.value)}
            placeholder={replyMode === "internal" ? "Internal note (agents only)…" : "Reply to requester…"}
            className="w-full resize-y bg-transparent px-4 py-3 text-sm outline-none"
          />
          <div className="flex justify-end border-t border-slate-100 px-4 py-2">
            <button
              type="submit"
              disabled={!replyBody.trim()}
              className="inline-flex h-8 items-center gap-1.5 rounded bg-blue-600 px-3 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <Send size={13} /> Send
            </button>
          </div>
        </form>
      </div>
    </main>
  );
}