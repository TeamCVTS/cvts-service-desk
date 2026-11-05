import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Send } from "lucide-react";
import { api } from "../../lib/api";

export default function PortalNewTicketPage() {
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState("normal");
  const [type, setType] = useState("incident");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const created = await api.createTicket({
        title: title.trim(),
        description: description.trim(),
        priority,
        type,
      });
      navigate(`/portal/tickets/${created.ticket_id}`);
    } catch (err) {
      setError(err.message ?? "Create failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-2xl">
        <button
          type="button"
          onClick={() => navigate("/portal")}
          className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#1686c7] hover:underline"
        >
          <ArrowLeft size={14} /> Back to portal
        </button>

        <form
          onSubmit={submit}
          className="rounded-xl border border-[#e1e9ef] bg-white p-5 shadow-sm sm:p-6"
        >
          <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
            Need something fixed?
          </p>
          <h1 className="mt-1 text-lg font-semibold text-[#344554]">
            Report an incident
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Tell us what happened. Your request goes to the CVTS service desk.
          </p>

          {error && (
            <div className="mt-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div className="mt-5 space-y-4">
            <label className="block text-xs font-semibold text-slate-600">
              What's the problem?
              <input
                required
                autoFocus
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Briefly describe the issue"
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
              What happened?
              <textarea
                required
                rows={6}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Include what you were doing, any error messages, and when it started."
                className="mt-1.5 w-full rounded border border-slate-300 px-3 py-2 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
              />
            </label>
          </div>

          <div className="mt-5 flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={() => navigate("/portal")}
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
              {submitting ? "Submitting…" : "Submit incident"}
            </button>
          </div>
        </form>
      </div>
    </main>
  );
}