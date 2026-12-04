import { useDroppable } from "@dnd-kit/core";
import TicketCard from "./TicketCard";

/**
 * `dragging` - a card is being dragged right now.
 * `accepts`  - the dragged card may be dropped here (or this is its own column).
 */
export default function StatusColumn({ column, tickets, savingIds, dragging, accepts, onCardClick }) {
  const { setNodeRef, isOver } = useDroppable({ id: column.key });
  const blocked = dragging && !accepts;

  return (
    <div
      ref={setNodeRef}
      className={`flex min-h-[200px] flex-col rounded-xl border p-2 transition ${
        blocked
          ? "border-slate-200 bg-slate-50 opacity-50"
          : isOver && accepts
            ? "border-[#1686c7] bg-sky-50"
            : "border-slate-200 bg-slate-50"
      }`}
    >
      <div className="mb-2 flex items-center justify-between px-1">
        <h3 className="text-sm font-semibold text-[#26384a]">{column.label}</h3>
        <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs text-slate-600">
          {tickets.length}
        </span>
      </div>
      <div className="flex flex-1 flex-col gap-2 overflow-y-auto">
        {tickets.map((t) => (
          <TicketCard
            key={t.ticket_id}
            ticket={t}
            saving={savingIds.has(t.ticket_id)}
            onClick={() => onCardClick(t)}
          />
        ))}
        {tickets.length === 0 && (
          <p className="px-2 py-6 text-center text-xs text-slate-400">Drop tickets here</p>
        )}
      </div>
    </div>
  );
}