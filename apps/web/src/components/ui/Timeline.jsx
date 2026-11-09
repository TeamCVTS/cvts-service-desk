import { formatDateTime } from "../../lib/format";

/** Conversation + system events. `items` = [{id, kind, author, body, at}] */
export default function Timeline({ items, empty = "No activity yet." }) {
  if (!items.length) return <p className="text-sm text-slate-400">{empty}</p>;
  return (
    <ol className="space-y-3">
      {items.map((a) =>
        a.kind === "system" ? (
          <li key={a.id} className="flex items-start gap-2 text-xs text-slate-500">
            <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-300" />
            <span>{a.body}<span className="ml-2 text-slate-400">{formatDateTime(a.at)}</span></span>
          </li>
        ) : (
          <li key={a.id}
            className={`rounded-lg border px-3 py-2.5 ${a.kind === "internal" ? "border-amber-200 bg-amber-50/60" : "border-[#e5ebef] bg-white"}`}>
            <div className="mb-1 flex flex-wrap items-center gap-2 text-xs">
              <span className="font-semibold text-[#26384a]">{a.author ?? "System"}</span>
              {a.kind === "internal" && <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">Internal note</span>}
              <span className="text-slate-400">{formatDateTime(a.at)}</span>
            </div>
            <p className="whitespace-pre-wrap text-sm text-slate-700">{a.body}</p>
          </li>
        ),
      )}
    </ol>
  );
}
