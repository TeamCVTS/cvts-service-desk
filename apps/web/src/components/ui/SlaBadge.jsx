import { useEffect, useState } from "react";
import { AlertCircle, Check, Clock3 } from "lucide-react";

function remainingText(ms) {
  const abs = Math.abs(ms);
  const h = Math.floor(abs / 3600000);
  const m = Math.floor((abs % 3600000) / 60000);
  const span = h >= 24 ? `${Math.floor(h / 24)}d ${h % 24}h` : h > 0 ? `${h}h ${m}m` : `${m}m`;
  return ms <= 0 ? `Overdue ${span}` : `Due in ${span}`;
}

export default function SlaBadge({ dueAt, result, label }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(t);
  }, []);
  if (!dueAt || result === "excluded") return null;

  const base = "inline-flex items-center gap-1.5 rounded border px-2 py-1 text-[11px] font-semibold tabular-nums";
  const tag = <span className="text-[9px] uppercase tracking-wide opacity-70">{label}</span>;
  if (result === "met")
    return <span className={`${base} border-emerald-200 bg-emerald-50 text-emerald-700`}><Check size={12} />{tag}Met</span>;
  if (result === "breached")
    return <span className={`${base} border-rose-200 bg-rose-50 text-rose-700`}><AlertCircle size={12} />{tag}Breached</span>;

  const ms = new Date(dueAt).getTime() - now;
  const hours = ms / 3600000;
  const tone =
    ms <= 0 ? "border-rose-200 bg-rose-50 text-rose-700"
    : hours <= 1 ? "border-amber-200 bg-amber-50 text-amber-800"
    : hours <= 4 ? "border-sky-200 bg-sky-50 text-sky-700"
    : "border-slate-200 bg-slate-50 text-slate-600";
  return <span className={`${base} ${tone}`}><Clock3 size={12} />{tag}{remainingText(ms)}</span>;
}
