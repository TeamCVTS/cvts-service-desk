import { useMemo, useState } from "react";
import { DndContext, PointerSensor, useSensor, useSensors, closestCenter } from "@dnd-kit/core";
import { api } from "../../lib/api";
import { useAction } from "../../lib/useAsync";
import { TICKET_COLUMNS, resolveDropStatus, isTransitionAllowed } from "../../lib/workflow";
import StatusColumn from "./StatusColumn";
import ReasonModal from "../ui/ReasonModal";
import { Button, ErrorNote, Modal } from "../ui";

function WaitingModal({ onConfirm, onClose }) {
  const [choice, setChoice] = useState(null);

  if (!choice) {
    return (
      <Modal title="Move to Waiting" onClose={onClose}
        footer={
          <>
            <Button onClick={onClose}>Cancel</Button>
            <Button tone="primary" onClick={() => setChoice("waiting_on_requester")}>Requester</Button>
            <Button tone="primary" onClick={() => setChoice("waiting_on_third_party")}>Third party</Button>
          </>
        }>
        <p className="text-sm text-slate-600">Who is this ticket waiting on?</p>
      </Modal>
    );
  }

  return (
    <ReasonModal
      title={choice === "waiting_on_requester" ? "Waiting on requester" : "Waiting on third party"}
      label="Reason"
      hint="What are we waiting for?"
      confirmLabel="Confirm"
      onClose={onClose}
      onConfirm={(reason) => onConfirm(choice, reason)}
    />
  );
}

export default function TicketBoard({ tickets, onChanged, onCardClick }) {
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));
  const act = useAction();
  const [pending, setPending] = useState(null);

  const byColumn = useMemo(() => {
    const map = Object.fromEntries(TICKET_COLUMNS.map((c) => [c.key, []]));
    for (const t of tickets) {
      const col = TICKET_COLUMNS.find((c) => c.statuses.includes(t.status)) ?? TICKET_COLUMNS[0];
      map[col.key].push(t);
    }
    return map;
  }, [tickets]);

  async function commitMove(ticket, targetStatus, extra = {}) {
    const res = await act.run(() => api.changeTicketStatus(ticket.ticket_id, targetStatus, extra));
    if (res) {
      onChanged?.();
      setPending(null);
    }
  }

  function handleDragEnd({ active, over }) {
    if (!over) return;
    const ticket = active.data.current?.ticket;
    if (!ticket) return;

    const from = ticket.status;
    const targetColumn = over.id;
    const target = targetColumn === "waiting" ? null : resolveDropStatus(targetColumn, from);

    if (target === from) return;
    if (target && !isTransitionAllowed(from, target)) return;

    if (targetColumn === "resolved") { setPending({ kind: "resolve", ticket }); return; }
    if (targetColumn === "waiting")  { setPending({ kind: "waiting", ticket }); return; }
    if (target === "cancelled")      { setPending({ kind: "cancel",  ticket }); return; }

    commitMove(ticket, target);
  }

  return (
    <>
      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
        <div className="grid grid-cols-5 gap-3">
          {TICKET_COLUMNS.map((col) => (
            <StatusColumn
              key={col.key}
              column={col}
              tickets={byColumn[col.key]}
              onCardClick={onCardClick}
            />
          ))}
        </div>
      </DndContext>

      <ErrorNote>{act.error}</ErrorNote>

      {pending?.kind === "resolve" && (
        <ReasonModal
          title="Resolve ticket"
          label="Resolution summary"
          hint="What fixed it? The customer sees this."
          confirmLabel="Resolve"
          onClose={() => setPending(null)}
          onConfirm={(summary) => commitMove(pending.ticket, "resolved", { resolution_summary: summary })}
        />
      )}

      {pending?.kind === "cancel" && (
        <ReasonModal
          title="Cancel ticket"
          label="Reason for cancellation"
          confirmLabel="Cancel ticket"
          tone="danger"
          onClose={() => setPending(null)}
          onConfirm={(reason) => commitMove(pending.ticket, "cancelled", { status_reason: reason })}
        />
      )}

      {pending?.kind === "waiting" && (
        <WaitingModal
          onClose={() => setPending(null)}
          onConfirm={(choice, reason) => commitMove(pending.ticket, choice, { status_reason: reason })}
        />
      )}
    </>
  );
}