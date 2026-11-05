import { useEffect, useState } from "react";
import { AlertCircle, Check, Clock3 } from "lucide-react";

function formatRemaining(ms) {
  if (ms <= 0) {
    const ago = Math.abs(ms);
    const h = Math.floor(ago / 3600000);
    const m = Math.floor((ago % 3600000) / 60000);
    if (h > 0) return `Breached ${h}h ${m}m ago`;
    return `Breached ${m}m ago`;
  }
  const h = Math.floor(ms / 3600000);
  const m = Math.floor((ms % 3600000) / 60000);
  if (h > 24) {
    const d = Math.floor(h / 24);
    return `Due in ${d}d ${h % 24}h`;
  }
  if (h > 0) return `Due in ${h}h ${m}m`;
  return `Due in ${m}m`;
}

export default function SlaBadge({ dueAt, result, label }) {
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    const interval = setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(interval);
  }, []);

  if (!dueAt) return null;

  const dueMs = new Date(dueAt).getTime();
  const remaining = dueMs - now;

  // Final state: met or breached (target already crossed, result recorded)
  if (result === "met") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-emerald-200 bg-emerald-50 px-2 py-1 text-[11px] font-semibold text-emerald-700">
        <Check size={12} />
        <span className="text-[9px] uppercase tracking-wide opacity-70">
          {label}
        </span>
        Met
      </span>
    );
  }
  if (result === "breached") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-rose-200 bg-rose-50 px-2 py-1 text-[11px] font-semibold text-rose-700">
        <AlertCircle size={12} />
        <span className="text-[9px] uppercase tracking-wide opacity-70">
          {label}
        </span>
        Breached
      </span>
    );
  }

  // Running: show countdown. Colour turns amber near due, rose if overdue.
  const hoursLeft = remaining / 3600000;
  const tone =
    remaining <= 0
      ? "border-rose-200 bg-rose-50 text-rose-700"
      : hoursLeft <= 1
        ? "border-amber-200 bg-amber-50 text-amber-800"
        : hoursLeft <= 4
          ? "border-sky-200 bg-sky-50 text-sky-700"
          : "border-slate-200 bg-slate-50 text-slate-600";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border px-2 py-1 text-[11px] font-semibold tabular-nums ${tone}`}
    >
      <Clock3 size={12} />
      <span className="text-[9px] uppercase tracking-wide opacity-70">
        {label}
      </span>
      {formatRemaining(remaining)}
    </span>
  );
}