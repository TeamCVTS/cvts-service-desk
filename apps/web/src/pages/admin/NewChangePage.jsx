import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Send } from "lucide-react";
import { api } from "../../lib/api";

export default function NewChangePage() {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    title: "",
    description: "",
    reason: "",
    priority: "normal",
    risk: "",
    impact: "",
    planned_window_start: "",
    planned_window_end: "",
    implementation_plan: "",
    backout_plan: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  function set(key, value) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  async function submit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const payload = {
        title: form.title.trim(),
        description: form.description.trim(),
        reason: form.reason.trim(),
        priority: form.priority,
        risk: form.risk || undefined,
        impact: form.impact || undefined,
        planned_window_start: form.planned_window_start || undefined,
        planned_window_end: form.planned_window_end || undefined,
        implementation_plan: form.implementation_plan.trim() || undefined,
        backout_plan: form.backout_plan.trim() || undefined,
      };
      const change = await api.createChange(payload);
      navigate(`/admin/changes/${change.ticket_id}`);
    } catch (err) {
      setError(err.message ?? "Create failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-3xl">
        <button
          type="button"
          onClick={() => navigate("/admin/changes")}
          className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#1686c7] hover:underline"
        >
          <ArrowLeft size={14} /> Back to changes
        </button>

        <form
          onSubmit={submit}
          className="rounded-xl border border-[#e1e9ef] bg-white p-5 shadow-sm"
        >
          <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
            Change management
          </p>
          <h1 className="mt-1 text-lg font-semibold text-[#344554]">
            New change request
          </h1>

          {error && (
            <div className="mt-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div className="mt-5 space-y-4">
            <label className="block text-xs font-semibold text-slate-600">
              Title <span className="text-rose-600">*</span>
              <input
                required
                autoFocus
                value={form.title}
                onChange={(e) => set("title", e.target.value)}
                placeholder="Brief summary of the change"
                className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7]"
              />
            </label>

            <label className="block text-xs font-semibold text-slate-600">
              Description <span className="text-rose-600">*</span>
              <textarea
                required
                rows={3}
                value={form.description}
                onChange={(e) => set("description", e.target.value)}
                placeholder="What will change?"
                className="mt-1.5 w-full rounded border border-slate-300 px-3 py-2 text-sm font-normal outline-none focus:border-[#1686c7]"
              />
            </label>

            <label className="block text-xs font-semibold text-slate-600">
              Reason <span className="text-rose-600">*</span>
              <textarea
                required
                rows={3}
                value={form.reason}
                onChange={(e) => set("reason", e.target.value)}
                placeholder="Why is this change needed?"
                className="mt-1.5 w-full rounded border border-slate-300 px-3 py-2 text-sm font-normal outline-none focus:border-[#1686c7]"
              />
            </label>

            <div className="grid grid-cols-3 gap-3">
              <label className="block text-xs font-semibold text-slate-600">
                Priority
                <select
                  value={form.priority}
                  onChange={(e) => set("priority", e.target.value)}
                  className="mt-1.5 h-10 w-full rounded border border-slate-300 px-2 text-sm font-normal"
                >
                  <option value="low">Low</option>
                  <option value="normal">Normal</option>
                  <option value="high">High</option>
                  <option value="urgent">Urgent</option>
                </select>
              </label>
              <label className="block text-xs font-semibold text-slate-600">
                Risk
                <select
                  value={form.risk}
                  onChange={(e) => set("risk", e.target.value)}
                  className="mt-1.5 h-10 w-full rounded border border-slate-300 px-2 text-sm font-normal"
                >
                  <option value="">—</option>
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </select>
              </label>
              <label className="block text-xs font-semibold text-slate-600">
                Impact
                <select
                  value={form.impact}
                  onChange={(e) => set("impact", e.target.value)}
                  className="mt-1.5 h-10 w-full rounded border border-slate-300 px-2 text-sm font-normal"
                >
                  <option value="">—</option>
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </select>
              </label>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <label className="block text-xs font-semibold text-slate-600">
                Planned window start
                <input
                  type="datetime-local"
                  value={form.planned_window_start}
                  onChange={(e) => set("planned_window_start", e.target.value)}
                  className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal"
                />
              </label>
              <label className="block text-xs font-semibold text-slate-600">
                Planned window end
                <input
                  type="datetime-local"
                  value={form.planned_window_end}
                  onChange={(e) => set("planned_window_end", e.target.value)}
                  className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal"
                />
              </label>
            </div>

            <label className="block text-xs font-semibold text-slate-600">
              Implementation plan
              <textarea
                rows={4}
                value={form.implementation_plan}
                onChange={(e) => set("implementation_plan", e.target.value)}
                placeholder="Step-by-step plan to implement this change"
                className="mt-1.5 w-full rounded border border-slate-300 px-3 py-2 font-mono text-xs leading-5 outline-none focus:border-[#1686c7]"
              />
            </label>

            <label className="block text-xs font-semibold text-slate-600">
              Backout plan
              <textarea
                rows={3}
                value={form.backout_plan}
                onChange={(e) => set("backout_plan", e.target.value)}
                placeholder="How to undo this change if something goes wrong"
                className="mt-1.5 w-full rounded border border-slate-300 px-3 py-2 font-mono text-xs leading-5 outline-none focus:border-[#1686c7]"
              />
            </label>
          </div>

          <div className="mt-5 flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={() => navigate("/admin/changes")}
              className="h-9 rounded border border-slate-200 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex h-9 items-center gap-1.5 rounded bg-[#087df0] px-3 text-xs font-semibold text-white hover:bg-[#086fd3] disabled:opacity-60"
            >
              <Send size={13} />
              {submitting ? "Creating…" : "Create change"}
            </button>
          </div>
        </form>
      </div>
    </main>
  );
}