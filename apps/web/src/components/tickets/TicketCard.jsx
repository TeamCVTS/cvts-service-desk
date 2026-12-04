import { useDraggable } from "@dnd-kit/core";
import { PriorityTag } from "../ui";
import { ticketRef, timeAgo } from "../../lib/format";

/** The card's look only - also used for the floating copy while dragging. */
export function TicketCardBody({ ticket, className = "" }) {
  return (
    <div className={`rounded-lg border border-slate-200 bg-white p-3 shadow-sm ${className}`}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-[#1686c7]">{ticketRef(ticket)}</span>
        <PriorityTag priority={ticket.priority} />
      </div>
      <p className="mt-1 truncate text-sm font-medium text-[#26384a]">{ticket.title}</p>
      <p className="truncate text-xs text-slate-400">
        {ticket.requester_name ?? "-"}
        {ticket.customer_name ? ` · ${ticket.customer_name}` : ""}
      </p>
      <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
        <span>{ticket.assignee_name ?? "Unassigned"}</span>
        <span>{timeAgo(ticket.created_at)}</span>
      </div>
    </div>
  );
}

export default function TicketCard({ ticket, saving = false, onClick }) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: ticket.ticket_id,
    data: { ticket },
    disabled: saving, // no second drag until the first move is saved
  });

  // The card stays in place (dimmed) while a floating copy follows the pointer.
  return (
    <div
      ref={setNodeRef}
      {...listeners}
      {...attributes}
      onClick={onClick}
      className={`touch-manipulation ${
        saving ? "cursor-wait opacity-60" : isDragging ? "cursor-grabbing opacity-30" : "cursor-grab"
      }`}
    >
      <TicketCardBody ticket={ticket} className="transition hover:shadow" />
    </div>
  );
}