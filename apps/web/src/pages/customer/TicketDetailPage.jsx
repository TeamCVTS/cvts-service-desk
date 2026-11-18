import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2 } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { formatDateTime, ticketRef } from "../../lib/format";
import { Button, Card, ErrorNote, Page, PriorityTag, Spinner, Textarea, TicketStatus } from "../../components/ui";
import Timeline from "../../components/ui/Timeline";
import TicketAttachments from "../../components/ui/TicketAttachments";
import ReasonModal from "../../components/ui/ReasonModal";

export default function TicketDetailPage() {
  const { id } = useParams();
  const t = useAsync(() => api.getTicket(id), [id]);
  const acts = useAsync(() => api.listActivities(id), [id]);
  const act = useAction();
  const [reply, setReply] = useState("");
  const [reopen, setReopen] = useState(false);

  if (t.loading && !t.data) return <Spinner />;
  if (t.error && !t.data) return <Page><ErrorNote>{t.error}</ErrorNote><Link to="/portal/tickets" className="text-sm text-[#1686c7]">Back</Link></Page>;
  const tk = t.data;
  if (!tk) return null;

  const events = (acts.data ?? []).map((a) => ({ id: a.activity_id, kind: a.kind, author: a.author_name, at: a.created_at, body: a.body }));
  const done = ["closed", "cancelled"].includes(tk.status);
  const reload = () => Promise.all([t.reload(), acts.reload()]);

  async function send() {
    await act.run(async () => { await api.addActivity(id, "public", reply.trim()); setReply(""); });
    reload();
  }
  async function confirm() {
    const out = await act.run(() => api.changeTicketStatus(id, "closed"));
    if (out) { t.setData(out); acts.reload(); }
  }

  return (
    <Page>
      <Link to="/portal/tickets" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-[#1686c7]"><ArrowLeft size={14} /> Back to my tickets</Link>
      <div>
        <p className="text-xs font-semibold text-slate-400">{ticketRef(tk)} - opened {formatDateTime(tk.created_at)}</p>
        <h2 className="text-xl font-semibold tracking-[-0.02em] text-[#26384a]">{tk.title}</h2>
        <div className="mt-2 flex items-center gap-3"><TicketStatus status={tk.status} /><PriorityTag priority={tk.priority} />
          {tk.assignee_name && <span className="text-xs text-slate-500">Handled by {tk.assignee_name}</span>}</div>
      </div>
      <ErrorNote>{act.error}</ErrorNote>

      {tk.status === "resolved" && (
        <Card className="border-emerald-200 bg-emerald-50/40">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div><p className="flex items-center gap-2 text-sm font-semibold text-emerald-800"><CheckCircle2 size={16} /> We've marked this as resolved</p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-700">{tk.resolution_summary}</p></div>
            <div className="flex gap-2"><Button tone="primary" busy={act.busy} onClick={confirm}>Yes, it's fixed</Button><Button onClick={() => setReopen(true)}>Not fixed</Button></div>
          </div>
        </Card>
      )}
      {["waiting_on_requester"].includes(tk.status) && (
        <p className="rounded-lg border border-orange-200 bg-orange-50 px-3 py-2 text-sm text-orange-800">We're waiting for a reply from you{tk.status_reason ? `: ${tk.status_reason}` : "."}</p>
      )}

      <Card title="What you reported"><p className="whitespace-pre-wrap text-sm text-slate-700">{tk.description}</p></Card>
      <TicketAttachments ticketId={id} />
      <Card title="Conversation">
        <Timeline items={events} />
        {!done && (
          <div className="mt-4 space-y-2 border-t border-[#eef2f5] pt-4">
            <Textarea value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Add more information or reply to the service desk" />
            <div className="flex justify-end"><Button tone="primary" busy={act.busy} disabled={!reply.trim()} onClick={send}>Send</Button></div>
          </div>
        )}
      </Card>

      {reopen && <ReasonModal title="Reopen this ticket" label="What's still wrong?" confirmLabel="Reopen" onClose={() => setReopen(false)}
        onConfirm={async (s) => { t.setData(await api.changeTicketStatus(id, "in_progress", { status_reason: s })); acts.reload(); }} />}
    </Page>
  );
}
