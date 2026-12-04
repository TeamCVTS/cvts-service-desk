import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, LayoutList, Columns3 } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { ticketRef, timeAgo } from "../../lib/format";
import { LEVELS } from "../../lib/workflow";
import { Button, ErrorNote, Field, Input, Modal, Page, PageHeader, PriorityTag, Select, Spinner, Table, Textarea, TicketStatus, Empty } from "../../components/ui";
import SlaBadge from "../../components/ui/SlaBadge";
import TicketFilters from "../../components/ui/TicketFilters";
import TicketBoard from "../../components/tickets/TicketBoard";

const DEFAULTS = { q: "", status: "open", assignment: "", priority: "", group_id: "", customer_id: "" };

export default function TicketsPage() {
  const navigate = useNavigate();
  const [f, setF] = useState(DEFAULTS);
  const [debounced, setDebounced] = useState(f);
  const [creating, setCreating] = useState(false);
  const [view, setView] = useState("list"); // "list" | "board"

  useEffect(() => { const t = setTimeout(() => setDebounced(f), 250); return () => clearTimeout(t); }, [f]);

  const params = {
    q: debounced.q, status: view === "board" && debounced.status === "open" ? "" : debounced.status, priority: debounced.priority,
    group_id: debounced.group_id, customer_id: debounced.customer_id,
    mine: debounced.assignment === "mine", unassigned: debounced.assignment === "unassigned",
  };
  const tickets = useAsync(() => api.listTickets(params), [JSON.stringify(params)]);
  const groups = useAsync(() => api.listGroups(), []);
  const customers = useAsync(() => api.listCustomers(), []);

  const cols = [
    { key: "ref", label: "Ref", render: (t) => <span className="font-semibold text-[#1686c7]">{ticketRef(t)}</span> },
    { key: "title", label: "Ticket", render: (t) => (
      <div className="max-w-[320px]"><p className="truncate font-medium text-[#26384a]">{t.title}</p>
        <p className="truncate text-xs text-slate-400">{t.requester_name ?? "-"}{t.customer_name ? ` - ${t.customer_name}` : ""}</p></div>) },
    { key: "priority", label: "Priority", render: (t) => <PriorityTag priority={t.priority} /> },
    { key: "status", label: "Status", render: (t) => <TicketStatus status={t.status} /> },
    { key: "sla", label: "Resolution SLA", render: (t) => <SlaBadge dueAt={t.resolution_due_at} result={t.resolution_result} label="Resolve" /> },
    { key: "assignee", label: "Assignee", render: (t) => t.assignee_name ?? <span className="text-slate-400">Unassigned</span> },
    { key: "group", label: "Group", render: (t) => t.group_name ?? <span className="text-slate-400">-</span> },
    { key: "age", label: "Opened", render: (t) => <span className="text-xs text-slate-500">{timeAgo(t.created_at)}</span> },
  ];

  return (
    <>
      <PageHeader title="Tickets" subtitle="Incidents reported by customers and logged by the service desk."
        actions={
          <div className="flex items-center gap-2">
            <div className="flex items-center rounded-lg border border-slate-200 p-0.5">
              <button
                type="button"
                onClick={() => setView("list")}
                className={`flex items-center gap-1 rounded px-2 py-1 text-xs font-medium transition ${view === "list" ? "bg-[#1686c7] text-white" : "text-slate-500 hover:bg-slate-100"}`}
              >
                <LayoutList size={13} /> List
              </button>
              <button
                type="button"
                onClick={() => setView("board")}
                className={`flex items-center gap-1 rounded px-2 py-1 text-xs font-medium transition ${view === "board" ? "bg-[#1686c7] text-white" : "text-slate-500 hover:bg-slate-100"}`}
              >
                <Columns3 size={13} /> Board
              </button>
            </div>
            <Button tone="primary" onClick={() => setCreating(true)}><Plus size={15} /> New ticket</Button>
          </div>
        } />
      <Page>
        <TicketFilters f={f} set={setF} groups={groups.data} customers={customers.data} />
        <ErrorNote onRetry={tickets.reload}>{tickets.error}</ErrorNote>
        {tickets.loading && !tickets.data ? <Spinner /> : view === "board" ? (
          <TicketBoard
            tickets={tickets.data ?? []}
            onChanged={tickets.reload}
            onCardClick={(t) => navigate(`/agent/tickets/${t.ticket_id}`)}
          />
        ) : (
          <Table columns={cols} rows={(tickets.data ?? []).map((t) => ({ ...t, id: t.ticket_id }))}
            onRowClick={(t) => navigate(`/agent/tickets/${t.ticket_id}`)}
            empty={<Empty title="No tickets match" >Try clearing a filter.</Empty>} />
        )}
        <p className="text-xs text-slate-400">{tickets.data?.length ?? 0} ticket(s)</p>
      </Page>
      {creating && <NewTicketModal groups={groups.data ?? []} onClose={() => setCreating(false)}
        onCreated={(t) => navigate(`/agent/tickets/${t.ticket_id}`)} />}
    </>
  );
}

function NewTicketModal({ groups, onClose, onCreated }) {
  const contacts = useAsync(() => api.listContacts(), []);
  const act = useAction();
  const [v, setV] = useState({ contact: "", title: "", description: "", impact: "", urgency: "", group_id: "" });
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });

  async function create() {
    const t = await act.run(() => api.createTicket({
      title: v.title, description: v.description,
      requester_contact_id: v.contact || undefined,
      impact: v.impact || undefined, urgency: v.urgency || undefined,
      group_id: v.group_id || undefined,
    }));
    if (t) onCreated(t);
  }
  return (
    <Modal title="New ticket" wide onClose={onClose}
      footer={<><Button onClick={onClose}>Cancel</Button><Button tone="primary" busy={act.busy} disabled={!v.title.trim() || !v.description.trim()} onClick={create}>Create ticket</Button></>}>
      <Field label="Requester" hint="The customer contact this ticket is for.">
        <Select value={v.contact} onChange={set("contact")}>
          <option value="">Choose a contact...</option>
          {(contacts.data ?? []).map((c) => <option key={c.contact_id} value={c.contact_id}>{c.name} - {c.customer_name}</option>)}
        </Select>
      </Field>
      <Field label="Title"><Input value={v.title} onChange={set("title")} /></Field>
      <Field label="Description"><Textarea rows={4} value={v.description} onChange={set("description")} /></Field>
      <div className="grid grid-cols-3 gap-3">
        <Field label="Impact"><Select value={v.impact} onChange={set("impact")}><option value="">-</option>{LEVELS.map((l) => <option key={l}>{l}</option>)}</Select></Field>
        <Field label="Urgency"><Select value={v.urgency} onChange={set("urgency")}><option value="">-</option>{LEVELS.map((l) => <option key={l}>{l}</option>)}</Select></Field>
        <Field label="Group"><Select value={v.group_id} onChange={set("group_id")}><option value="">Triage</option>{groups.map((g) => <option key={g.group_id} value={g.group_id}>{g.name}</option>)}</Select></Field>
      </div>
      <p className="text-xs text-slate-400">Priority is worked out from impact and urgency; you can change it afterwards.</p>
      <ErrorNote>{act.error}</ErrorNote>
    </Modal>
  );
}