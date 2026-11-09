import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync } from "../../lib/useAsync";
import { useAuth } from "../../state/useAuth";
import { ticketRef, timeAgo } from "../../lib/format";
import { TICKET_OPEN } from "../../lib/workflow";
import { Button, Empty, ErrorNote, Page, PageHeader, PriorityTag, Spinner, Table, TicketStatus } from "../../components/ui";

export default function TicketsPage() {
  const navigate = useNavigate();
  const { me } = useAuth();
  const [show, setShow] = useState("open");
  const { data, loading, error, reload } = useAsync(() => api.listTickets(), []);
  const manager = me?.roles?.includes("customer_manager");
  const rows = (data ?? []).filter((t) => show === "all" || TICKET_OPEN.includes(t.status) || t.status === "resolved");

  const cols = [
    { key: "ref", label: "Ref", render: (t) => <span className="font-semibold text-[#1686c7]">{ticketRef(t)}</span> },
    { key: "title", label: "Ticket", render: (t) => <span className="font-medium text-[#26384a]">{t.title}</span> },
    ...(manager ? [{ key: "by", label: "Raised by", render: (t) => t.requester_name }] : []),
    { key: "priority", label: "Priority", render: (t) => <PriorityTag priority={t.priority} /> },
    { key: "status", label: "Status", render: (t) => <TicketStatus status={t.status} /> },
    { key: "age", label: "Opened", render: (t) => <span className="text-xs text-slate-500">{timeAgo(t.created_at)}</span> },
  ];
  return (
    <>
      <PageHeader title={manager ? "Tickets for your organisation" : "My tickets"} subtitle="Problems you've reported to the service desk."
        actions={<Button tone="primary" onClick={() => navigate("/portal/tickets/new")}><Plus size={15} /> Report a problem</Button>} />
      <Page>
        <div className="flex gap-1.5 text-xs">
          {[["open", "Active"], ["all", "All"]].map(([k, l]) => (
            <button key={k} onClick={() => setShow(k)} className={`rounded-md px-3 py-1.5 font-semibold ${show === k ? "bg-[#1686c7] text-white" : "bg-white text-slate-600 border border-slate-200"}`}>{l}</button>
          ))}
        </div>
        <ErrorNote onRetry={reload}>{error}</ErrorNote>
        {loading && !data ? <Spinner /> : <Table columns={cols} rows={rows.map((t) => ({ ...t, id: t.ticket_id }))}
          onRowClick={(t) => navigate(`/portal/tickets/${t.ticket_id}`)} empty={<Empty title="No tickets here" >Report a problem and it will show up here.</Empty>} />}
      </Page>
    </>
  );
}
