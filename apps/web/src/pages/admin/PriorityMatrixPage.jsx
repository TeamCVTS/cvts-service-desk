import { useEffect, useState } from "react";
import { Check, Info } from "lucide-react";
import { api } from "../../lib/api";
import { useAuth } from "../../state/useAuth";

const IMPACTS = ["low", "medium", "high"];
const URGENCIES = ["low", "medium", "high"];
const PRIORITIES = ["low", "normal", "high", "urgent"];

const PRIORITY_STYLES = {
  low: "bg-slate-100 text-slate-700 border-slate-300",
  normal: "bg-emerald-50 text-emerald-700 border-emerald-300",
  high: "bg-orange-50 text-orange-700 border-orange-300",
  urgent: "bg-rose-50 text-rose-700 border-rose-300",
};

function cellKey(impact, urgency) {
  return `${impact}:${urgency}`;
}

export default function PriorityMatrixPage() {
  const { hasRole } = useAuth();
  const isAdmin = hasRole("tenant_admin") || hasRole("platform_admin");

  const [cells, setCells] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    load();
  }, []);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const rows = await api.getPriorityMatrix();
      const next = {
        "high:high": "urgent", "high:medium": "high", "high:low": "normal",
        "medium:high": "high", "medium:medium": "normal", "medium:low": "low",
        "low:high": "normal", "low:medium": "low", "low:low": "low",
      };
      for (const r of rows) next[cellKey(r.impact, r.urgency)] = r.priority;
      setCells(next);
      setDirty(false);
    } catch (e) {
      setError(e.message ?? "Failed to load matrix");
    } finally {
      setLoading(false);
    }
  }

  function setCell(impact, urgency, priority) {
    if (!isAdmin) return;
    setCells((prev) => ({ ...prev, [cellKey(impact, urgency)]: priority }));
    setDirty(true);
    setSaved(false);
  }

  async function save() {
    setSaving(true);
    setError("");
    try {
      const rows = [];
      for (const impact of IMPACTS) {
        for (const urgency of URGENCIES) {
          rows.push({
            impact,
            urgency,
            priority: cells[cellKey(impact, urgency)] || "normal",
          });
        }
      }
      await api.updatePriorityMatrix(rows);
      setDirty(false);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (e) {
      setError(e.message ?? "Save failed");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <main className="p-8 text-sm text-slate-500">Loading…</main>;
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-4xl">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
            Configuration
          </p>
          <h1 className="mt-1 text-xl font-semibold text-[#344554]">
            Priority matrix
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Define which priority is assigned for each impact × urgency combination.
          </p>
        </div>

        <div className="mt-4 flex items-start gap-2 rounded border border-sky-200 bg-sky-50 px-3 py-2 text-xs text-sky-900">
          <Info size={14} className="mt-0.5 shrink-0" />
          <p>
            When an agent sets impact and urgency on a ticket, the priority is
            computed automatically from this matrix. This is the same logic in
            ITIL practice and CVTS ITSM policy.
          </p>
        </div>

        {error && (
          <div className="mt-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="mt-4 overflow-x-auto rounded-lg border border-[#dce5ec] bg-white p-4">
          <table className="w-full border-collapse">
            <thead>
              <tr>
                <th className="border border-[#e8edf1] bg-[#f7f9fa] px-3 py-2 text-[10px] font-bold uppercase text-slate-500">
                  Impact ↓ / Urgency →
                </th>
                {URGENCIES.map((u) => (
                  <th
                    key={u}
                    className="border border-[#e8edf1] bg-[#f7f9fa] px-3 py-2 text-[10px] font-bold uppercase text-slate-500"
                  >
                    {u}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {IMPACTS.map((impact) => (
                <tr key={impact}>
                  <th className="border border-[#e8edf1] bg-[#f7f9fa] px-3 py-2 text-left text-[10px] font-bold uppercase text-slate-500">
                    {impact}
                  </th>
                  {URGENCIES.map((urgency) => {
                    const value = cells[cellKey(impact, urgency)] || "normal";
                    return (
                      <td
                        key={urgency}
                        className="border border-[#e8edf1] p-1"
                      >
                        <select
                          value={value}
                          disabled={!isAdmin}
                          onChange={(e) =>
                            setCell(impact, urgency, e.target.value)
                          }
                          className={`h-9 w-full cursor-pointer rounded border px-2 text-xs font-semibold outline-none ${PRIORITY_STYLES[value]} disabled:cursor-not-allowed disabled:opacity-70`}
                        >
                          {PRIORITIES.map((p) => (
                            <option key={p} value={p}>
                              {p}
                            </option>
                          ))}
                        </select>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex items-center justify-end gap-3">
          {saved && (
            <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
              <Check size={13} />
              Saved
            </span>
          )}
          {dirty && !saved && (
            <span className="text-xs text-slate-500">Unsaved changes</span>
          )}
          <button
            type="button"
            onClick={load}
            disabled={saving}
            className="h-9 rounded border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-60"
          >
            Reset
          </button>
          <button
            type="button"
            onClick={save}
            disabled={!dirty || saving || !isAdmin}
            className="inline-flex h-9 items-center gap-1.5 rounded bg-[#087df0] px-3 text-xs font-semibold text-white hover:bg-[#086fd3] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {saving ? "Saving…" : "Save matrix"}
          </button>
        </div>

        {!isAdmin && (
          <p className="mt-3 text-[11px] text-amber-700">
            Only tenant administrators can edit the priority matrix.
          </p>
        )}
      </div>
    </main>
  );
}