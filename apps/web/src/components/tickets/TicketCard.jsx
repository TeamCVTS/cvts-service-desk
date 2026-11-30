import { useDraggable } from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { PriorityTag } from "../ui";
import { ticketRef, timeAgo } from "../../lib/format";

export default function TicketCard({ ticket, onClick }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: ticket.ticket_id,
    data: { ticket },
  });

  return (
    <div
      ref={setNodeRef}
      style={{
        transform: CSS.Translate.toString(transform),
        opacity: isDragging ? 0.4 : 1,
      }}
      {...listeners}
      {...attributes}
      onClick={onClick}
      className="cursor-grab rounded-lg border border-slate-200 bg-white p-3 shadow-sm transition hover:shadow active:cursor-grabbing"
    >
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
