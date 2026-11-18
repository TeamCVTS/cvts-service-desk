import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, X, Play, Send } from "lucide-react";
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

export default function ChangeDetailPage() {
  const { ticketId } = useParams();
  const navigate = useNavigate();
  const [change, setChange] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const c = await api.getChange(ticketId);
      setChange(c);
    } catch (err) {
      setError(err.message ?? "Failed to load");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, [ticketId]);

  async function doTransition(newStatus) {
    let outcome;
    let statusReason;
    if (newStatus === "received") {
      const o = window.prompt("Outcome (required):", "");
      if (!o) return;
      outcome = o;
    }
    if (newStatus === "cancelled") {
      const r = window.prompt("Cancellation reason (required):", "");
      if (!r) return;
      statusReason = r;
    }
    setBusy(true);
    setError("");
    try {
      await api.changeChangeStatus(ticketId, newStatus, {
        outcome,
        status_reason: statusReason,
      });
      await refresh();
    } catch (err) {
      setError(err.message ?? "Transition failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return <main className="p-8 text-sm text-slate-500">Loading…</main>;
  }
  if (!change) {
    return (
      <main className="p-8">
        <p className="text-sm text-rose-700">{error || "Change not found"}</p>
      </main>
    );
  }

  const d = change.change_detail;
  const canStart = change.status === "new";
  const canReceive = change.status === "in_progress";
  const canClose = change.status === "received";
  const canCancel = ["new", "in_progress"].includes(change.status);

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-4xl">
        <button
          type="button"
          onClick={() => navigate("/admin/changes")}
          className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#1686c7] hover:underline"
        >
          <ArrowLeft size={14} /> Back to changes
        </button>

        {error && (
          <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="rounded-lg border border-[#e2eaf0] bg-white p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="font-semibold text-[#1686c7]">
                  #{change.reference}
                </span>
                <span className="rounded border border-slate-200 px-1.5 py-0.5 text-slate-600">
                  Change
                </span>
                <span className="rounded border border-slate-200 px-1.5 py-0.5 text-slate-600">
                  {change.priority}
                </span>
                {d?.risk && (
                  <span className="rounded border border-slate-200 px-1.5 py-0.5 text-slate-600">
                    Risk: {d.risk}
                  </span>
                )}
                {d?.impact && (
                  <span className="rounded border border-slate-200 px-1.5 py-0.5 text-slate-600">
                    Impact: {d.impact}
                  </span>
                )}
              </div>
              <h1 className="mt-2 text-lg font-semibold text-[#26384a]">
                {change.title}
              </h1>
            </div>
            <span
              className={`rounded border px-2.5 py-1 text-xs font-semibold ${STATUS_STYLES[change.status]}`}
            >
              {STATUS_LABEL[change.status]}
            </span>
          </div>

          <div className="mt-4 whitespace-pre-wrap border-t border-slate-100 pt-4 text-sm text-slate-700">
            {change.description}
          </div>

          {d?.reason && (
            <div className="mt-4 border-t border-slate-100 pt-4">
              <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">
                Reason
              </p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-700">
                {d.reason}
              </p>
            </div>
          )}

          {(d?.planned_window_start || d?.planned_window_end) && (
            <div className="mt-4 border-t border-slate-100 pt-4">
              <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">
                Planned window
              </p>
              <p className="mt-1 text-sm text-slate-700">
                {d.planned_window_start
                  ? new Date(d.planned_window_start).toLocaleString()
                  : "not set"}{" "}
                →{" "}
                {d.planned_window_end
                  ? new Date(d.planned_window_end).toLocaleString()
                  : "not set"}
              </p>
            </div>
          )}

          {d?.implementation_plan && (
            <div className="mt-4 border-t border-slate-100 pt-4">
              <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">
                Implementation plan
              </p>
              <pre className="mt-1 whitespace-pre-wrap rounded bg-slate-50 p-3 font-mono text-xs leading-5 text-slate-700">
                {d.implementation_plan}
              </pre>
            </div>
          )}

          {d?.backout_plan && (
            <div className="mt-4 border-t border-slate-100 pt-4">
              <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">
                Backout plan
              </p>
              <pre className="mt-1 whitespace-pre-wrap rounded bg-amber-50 p-3 font-mono text-xs leading-5 text-amber-900">
                {d.backout_plan}
              </pre>
            </div>
          )}

          {d?.outcome && (
            <div className="mt-4 rounded border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
              <p className="text-[10px] font-bold uppercase tracking-wide">
                Outcome
              </p>
              <p className="mt-1 whitespace-pre-wrap">{d.outcome}</p>
            </div>
          )}

          {change.status_reason && (
            <div className="mt-4 rounded border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              <strong>Reason:</strong> {change.status_reason}
            </div>
          )}

          {/* Action buttons */}
          <div className="mt-5 flex flex-wrap justify-end gap-2 border-t border-slate-100 pt-4">
            {canStart && (
              <button
                type="button"
                onClick={() => doTransition("in_progress")}
                disabled={busy}
                className="inline-flex h-9 items-center gap-1.5 rounded bg-amber-600 px-3 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
              >
                <Play size={13} />
                Start implementation
              </button>
            )}
            {canReceive && (
              <button
                type="button"
                onClick={() => doTransition("received")}
                disabled={busy}
                className="inline-flex h-9 items-center gap-1.5 rounded bg-violet-600 px-3 text-xs font-semibold text-white hover:bg-violet-700 disabled:opacity-60"
              >
                <Send size={13} />
                Mark as received
              </button>
            )}
            {canClose && (
              <button
                type="button"
                onClick={() => doTransition("closed")}
                disabled={busy}
                className="inline-flex h-9 items-center gap-1.5 rounded bg-emerald-600 px-3 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
              >
                <CheckCircle2 size={13} />
                Close change
              </button>
            )}
            {canCancel && (
              <button
                type="button"
                onClick={() => doTransition("cancelled")}
                disabled={busy}
                className="inline-flex h-9 items-center gap-1.5 rounded border border-rose-300 bg-white px-3 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-60"
              >
                <X size={13} />
                Cancel change
              </button>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}