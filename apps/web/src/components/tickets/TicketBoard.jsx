import { useEffect, useMemo, useState } from "react";
import {
  DndContext, DragOverlay, MouseSensor, TouchSensor, useSensor, useSensors,
  pointerWithin, rectIntersection,
} from "@dnd-kit/core";
import { api } from "../../lib/api";
import { ticketRef } from "../../lib/format";
import { TICKET_COLUMNS, TICKET_STATUS_LABEL } from "../../lib/workflow";
import StatusColumn from "./StatusColumn";
import { TicketCardBody } from "./TicketCard";
import ReasonModal from "../ui/ReasonModal";
import { Button, ErrorNote, Modal } from "../ui";

// Which status(es) a drop on each column means. Cancelling is deliberately not a
// drop target - it stays a button on the ticket page so it can't happen by accident.
const DROP_STATUSES = {
  triage: ["triage"],
  in_progress: ["in_progress"],
  waiting: ["waiting_on_requester", "waiting_on_third_party"],
  resolved: ["resolved"],
  closed: ["closed"],
};

// Statuses this ticket may move to. The server's own `allowed_next` list is the
// rule. One shortcut: a brand-new ticket may be dropped straight on In progress or
// Waiting - the board sends the required "triage" step first (the server still
// checks every step).
function reachable(ticket) {
  const next = new Set(ticket.allowed_next ?? []);
  if (ticket.status === "new" && next.has("triage")) {
    ["in_progress", "waiting_on_requester", "waiting_on_third_party"].forEach((s) => next.add(s));
  }
  return next;
}

function dropOptions(ticket, columnKey) {
  const next = reachable(ticket);
  return (DROP_STATUSES[columnKey] ?? []).filter((s) => next.has(s) && s !== ticket.status);
}

const ownColumn = (status) => TICKET_COLUMNS.find((c) => c.statuses.includes(status)) ?? TICKET_COLUMNS[0];

// Pick the column under the pointer; fall back to overlap (helps on touch screens).
const collision = (args) => {
  const hits = pointerWithin(args);
  return hits.length ? hits : rectIntersection(args);
};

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
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    // Touch: press and hold briefly to pick a card up, so normal scrolling still works.
    useSensor(TouchSensor, { activationConstraint: { delay: 200, tolerance: 8 } }),
  );
  const [active, setActive] = useState(null);       // ticket being dragged
  const [overrides, setOverrides] = useState({});   // ticket_id -> status shown while saving
  const [savingIds, setSavingIds] = useState(() => new Set());
  const [pending, setPending] = useState(null);     // modal: { kind, ticket }
  const [notice, setNotice] = useState("");

  // Fresh data from the server replaces the optimistic positions.
  useEffect(() => {
    setOverrides((o) => (Object.keys(o).length ? {} : o));
  }, [tickets]);

  useEffect(() => {
    if (!notice) return undefined;
    const t = setTimeout(() => setNotice(""), 7000);
    return () => clearTimeout(t);
  }, [notice]);

  const byColumn = useMemo(() => {
    const map = Object.fromEntries(TICKET_COLUMNS.map((c) => [c.key, []]));
    for (const t of tickets) {
      const status = overrides[t.ticket_id] ?? t.status;
      map[ownColumn(status).key].push({ ...t, status });
    }
    return map;
  }, [tickets, overrides]);

  /** Moves a ticket: card jumps at once, and snaps back with a message if the server says no. */
  async function commitMove(ticket, target, extra = {}) {
    const id = ticket.ticket_id;
    setOverrides((o) => ({ ...o, [id]: target }));
    setSavingIds((s) => new Set(s).add(id));
    try {
      if (ticket.status === "new" && !(ticket.allowed_next ?? []).includes(target)) {
        await api.changeTicketStatus(id, "triage");
      }
      await api.changeTicketStatus(id, target, extra);
    } catch (e) {
      setOverrides((o) => { const { [id]: _drop, ...rest } = o; return rest; });
      throw e;
    } finally {
      setSavingIds((s) => { const n = new Set(s); n.delete(id); return n; });
      onChanged?.();
    }
  }

  function moveQuietly(ticket, target) {
    commitMove(ticket, target).catch((e) => setNotice(e.message || "Could not move the ticket."));
  }

  function handleDragEnd({ active: a, over }) {
    setActive(null);
    const ticket = a.data.current?.ticket;
    if (!over || !ticket) return;

    const column = TICKET_COLUMNS.find((c) => c.key === over.id);
    if (!column || column.statuses.includes(ticket.status)) return; // same column: nothing to do

    const options = dropOptions(ticket, column.key);
    if (options.length === 0) {
      const ok = TICKET_COLUMNS.filter((c) => c.key !== ownColumn(ticket.status).key && dropOptions(ticket, c.key).length)
        .map((c) => c.label).join(", ");
      setNotice(
        `${ticketRef(ticket)} can't move from ${TICKET_STATUS_LABEL[ticket.status] ?? ticket.status} to ${column.label}.` +
        (ok ? ` From here you can move it to: ${ok}.` : ""),
      );
      return;
    }

    if (column.key === "resolved") return setPending({ kind: "resolve", ticket });
    if (column.key === "waiting") return setPending({ kind: "waiting", ticket });
    moveQuietly(ticket, options[0]);
  }

  return (
    <>
      <DndContext
        sensors={sensors}
        collisionDetection={collision}
        onDragStart={({ active: a }) => { setNotice(""); setActive(a.data.current?.ticket ?? null); }}
        onDragEnd={handleDragEnd}
        onDragCancel={() => setActive(null)}
      >
        <div className="overflow-x-auto">
          <div className="grid min-w-[900px] grid-cols-5 gap-3">
            {TICKET_COLUMNS.map((col) => (
              <StatusColumn
                key={col.key}
                column={col}
                tickets={byColumn[col.key]}
                savingIds={savingIds}
                dragging={!!active}
                accepts={!active || col.statuses.includes(active.status) || dropOptions(active, col.key).length > 0}
                onCardClick={onCardClick}
              />
            ))}
          </div>
        </div>
        <DragOverlay>
          {active ? <TicketCardBody ticket={active} className="rotate-1 shadow-lg" /> : null}
        </DragOverlay>
      </DndContext>

      <ErrorNote>{notice}</ErrorNote>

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

      {pending?.kind === "waiting" && (
        <WaitingModal
          onClose={() => setPending(null)}
          onConfirm={(choice, reason) => commitMove(pending.ticket, choice, { status_reason: reason })}
        />
      )}
    </>
  );
}