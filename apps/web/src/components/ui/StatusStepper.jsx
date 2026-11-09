import { Check, X } from "lucide-react";
import { SR_STATUS_LABEL, SR_STEPS } from "../../lib/workflow";

export default function StatusStepper({ request }) {
  const { status, needs_approval, activities } = request;
  const stopped = status === "rejected" || status === "cancelled";
  // for rejected/cancelled, show the furthest step the request reached
  const reached = Math.max(0, ...activities.filter((a) => a.kind === "status").map((a) => SR_STEPS.indexOf(a.to_status)));
  const cur = stopped ? reached : SR_STEPS.indexOf(status);

  return (
    <div className="overflow-x-auto">
      <ol className="flex min-w-[560px] items-start">
        {SR_STEPS.map((s, i) => {
          const skipped = !needs_approval && (s === "pending_approval" || s === "approved");
          const isStop = stopped && i === cur;
          const done = !skipped && !isStop && (i < cur || (i === cur && status === "closed"));
          const current = !skipped && !isStop && !done && i === cur;
          const circle = isStop ? "border-rose-500 bg-rose-500 text-white"
            : skipped ? "border-dashed border-slate-300 bg-white text-slate-300"
            : done ? "border-[#1686c7] bg-[#1686c7] text-white"
            : current ? "border-[#1686c7] bg-white text-[#1686c7] ring-4 ring-sky-100"
            : "border-slate-200 bg-white text-slate-300";
          const lineOn = i <= cur && !skipped && !(stopped && i === cur);
          return (
            <li key={s} className="relative flex flex-1 flex-col items-center text-center">
              {i > 0 && <span className={`absolute right-1/2 top-3 h-0.5 w-full ${lineOn ? "bg-[#1686c7]" : "bg-slate-200"}`} />}
              <span className={`relative z-10 flex h-6 w-6 items-center justify-center rounded-full border-2 text-[10px] font-bold ${circle}`}>
                {isStop ? <X size={12} strokeWidth={3} /> : done ? <Check size={12} strokeWidth={3} /> : skipped ? "" : i + 1}
              </span>
              <span className={`mt-1.5 px-1 text-[11px] font-semibold ${skipped ? "text-slate-300" : current || done ? "text-[#26384a]" : "text-slate-400"}`}>
                {SR_STATUS_LABEL[s]}
              </span>
              {skipped && <span className="text-[10px] text-slate-300">Not needed</span>}
              {isStop && <span className="text-[10px] font-semibold text-rose-600">{SR_STATUS_LABEL[status]}</span>}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
