import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { formatDateTime, ticketRef } from "../../lib/format";
import { LEVELS, PRIORITIES, REASON_REQUIRED, TICKET_ACTION } from "../../lib/workflow";
import { Button, Card, ErrorNote, Field, Page, PriorityTag, Select, Spinner, Textarea, TicketStatus } from "../../components/ui";
import SlaBadge from "../../components/ui/SlaBadge";
import Timeline from "../../components/ui/Timeline";
import TicketAttachments from "../../components/ui/TicketAttachments";
import ReasonModal from "../../components/ui/ReasonModal";

export default function TicketDetailPage() {
  const { id } = useParams();
  const t = useAsync(() => api.getTicket(id), [id]);
  const acts = useAsync(() => api.listActivities(id), [id]);
  const team = useAsync(() => api.staff(), []);
  const groups = useAsync(() => api.listGroups(), []);
  const services = useAsync(() => api.listServices(true), []);
  const act = useAction();
  const [modal, setModal] = useState(null);   // {to}  | {group}
  const [reply, setReply] = useState("");
  const [kind, setKind] = useState("public");

  if (t.loading && !t.data) return <Spinner />;
  if (t.error && !t.data) return <Page><ErrorNote>{t.error}</ErrorNote><Link to="/agent/tickets" className="text-sm text-[#1686c7]">Back</Link></Page>;
  const tk = t.data;
  if (!tk) return null;

  const refresh = async (fn) => {
    const out = await act.run(fn);
    if (out !== undefined) { t.setData(out && out.ticket_id ? out : tk); await Promise.all([t.reload(), acts.reload()]); }
  };
  const events = (acts.data ?? []).map((a) => ({ id: a.activity_id, kind: a.kind, author: a.author_name, at: a.created_at, body: a.body }));
  const closedLike = ["closed", "cancelled"].includes(tk.status);

  async function send() {
    if (!reply.trim()) return;
    await act.run(async () => { await api.addActivity(id, kind, reply.trim()); setReply(""); });
    await Promise.all([t.reload(), acts.reload()]);
  }

  return (
    <Page>
      <Link to="/agent/tickets" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-[#1686c7]"><ArrowLeft size={14} /> Back to tickets</Link>

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-slate-400">{ticketRef(tk)} - opened {formatDateTime(tk.created_at)} via {tk.channel}</p>
          <h2 className="text-xl font-semibold tracking-[-0.02em] text-[#26384a]">{tk.title}</h2>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <TicketStatus status={tk.status} /><PriorityTag priority={tk.priority} />
            <SlaBadge dueAt={tk.response_due_at} result={tk.response_result} label="Respond" />
            <SlaBadge dueAt={tk.resolution_due_at} result={tk.resolution_result} label="Resolve" />
          </div>
          {tk.status_reason && ["waiting_on_requester", "waiting_on_third_party", "cancelled"].includes(tk.status) &&
            <p className="mt-2 text-xs text-slate-500">Reason: {tk.status_reason}</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          {tk.allowed_next.map((to) => (
            <Button key={to} tone={to === "cancelled" ? "danger" : to === "resolved" ? "primary" : "secondary"} busy={act.busy}
              onClick={() => (to === "resolved" || REASON_REQUIRED.includes(to) || (tk.status === "resolved" || tk.status === "closed") ? setModal({ to }) : refresh(() => api.changeTicketStatus(id, to)))}>
              {tk.status === "resolved" && to === "in_progress" ? "Reopen" : tk.status === "closed" && to === "in_progress" ? "Reopen" : TICKET_ACTION[to]}
            </Button>
          ))}
        </div>
      </div>
      <ErrorNote>{act.error}</ErrorNote>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card title="Description"><p className="whitespace-pre-wrap text-sm text-slate-700">{tk.description}</p></Card>
          <TicketAttachments ticketId={id} />
          {tk.resolution_summary && <Card title="Resolution" className="border-emerald-200"><p className="whitespace-pre-wrap text-sm text-slate-700">{tk.resolution_summary}</p></Card>}
          <Card title="Conversation">
            <Timeline items={events} />
            {!closedLike && (
              <div className="mt-4 space-y-2 border-t border-[#eef2f5] pt-4">
                <div className="flex gap-1.5 text-xs">
                  {["public", "internal"].map((k) => (
                    <button key={k} onClick={() => setKind(k)} className={`rounded-md px-2.5 py-1 font-semibold ${kind === k ? "bg-[#1686c7] text-white" : "bg-slate-100 text-slate-600"}`}>
                      {k === "public" ? "Reply to customer" : "Internal note"}
                    </button>
                  ))}
                </div>
                <Textarea value={reply} onChange={(e) => setReply(e.target.value)} placeholder={kind === "internal" ? "Only the service desk sees this" : "Write to the customer"} />
                <div className="flex justify-end"><Button tone="primary" busy={act.busy} disabled={!reply.trim()} onClick={send}>Send</Button></div>
              </div>
            )}
          </Card>
        </div>

        <div className="space-y-4">
          <Card title="Requester">
            <p className="text-sm font-semibold text-[#26384a]">{tk.requester_name ?? "-"}</p>
            {tk.requester_email && <p className="text-xs text-slate-500">{tk.requester_email}</p>}
            {tk.customer_name && <p className="mt-1 text-xs text-slate-500">{tk.customer_name}</p>}
          </Card>
          <Card title="Handling">
            <div className="space-y-3">
              <Field label="Assigned to">
                <Select value={tk.assignee_user_id ?? ""} disabled={act.busy} onChange={(e) => refresh(() => api.assignTicket(id, e.target.value || null))}>
                  <option value="">Unassigned</option>
                  {(team.data ?? []).map((u) => <option key={u.user_id} value={u.user_id}>{u.full_name}</option>)}
                </Select>
              </Field>
              <Field label="Group">
                <Select value={tk.group_id ?? ""} disabled={act.busy}
                  onChange={(e) => {
                    const g = e.target.value;
                    if (!g) return;
                    if (tk.group_id) setModal({ group: g }); else refresh(() => api.patchTicket(id, { group_id: g }));
                  }}>
                  <option value="">Not routed</option>
                  {(groups.data ?? []).filter((g) => g.is_active).map((g) => <option key={g.group_id} value={g.group_id}>{g.name}</option>)}
                </Select>
              </Field>
              <Field label="Service">
                <Select value={tk.service_id ?? ""} disabled={act.busy} onChange={(e) => refresh(() => api.patchTicket(id, { service_id: e.target.value || null }))}>
                  <option value="">Not specified</option>
                  {(services.data ?? []).map((service) => <option key={service.service_id} value={service.service_id}>{service.name}</option>)}
                </Select>
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Impact">
                  <Select value={tk.impact ?? ""} disabled={act.busy} onChange={(e) => refresh(() => api.patchTicket(id, { impact: e.target.value || null }))}>
                    <option value="">-</option>{LEVELS.map((l) => <option key={l}>{l}</option>)}
                  </Select>
                </Field>
                <Field label="Urgency">
                  <Select value={tk.urgency ?? ""} disabled={act.busy} onChange={(e) => refresh(() => api.patchTicket(id, { urgency: e.target.value || null }))}>
                    <option value="">-</option>{LEVELS.map((l) => <option key={l}>{l}</option>)}
                  </Select>
                </Field>
              </div>
              <Field label="Priority" hint="Changing impact or urgency recalculates this. Changing priority re-times the SLA.">
                <Select value={tk.priority} disabled={act.busy} onChange={(e) => refresh(() => api.patchTicket(id, { priority: e.target.value }))}>
                  {PRIORITIES.map((p) => <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)}</option>)}
                </Select>
              </Field>
            </div>
          </Card>
          <Card title="Timeline facts">
            <dl className="space-y-1.5 text-xs text-slate-500">
              <div className="flex justify-between"><dt>First response</dt><dd>{formatDateTime(tk.first_response_at)}</dd></div>
              <div className="flex justify-between"><dt>Resolved</dt><dd>{formatDateTime(tk.resolved_at)}</dd></div>
              <div className="flex justify-between"><dt>Reopened</dt><dd>{tk.reopened_count}x</dd></div>
            </dl>
          </Card>
        </div>
      </div>

      {modal?.to && (
        modal.to === "resolved" ? (
          <ReasonModal title="Resolve ticket" label="Resolution summary" hint="What fixed it? The customer sees this." confirmLabel="Resolve"
            onClose={() => setModal(null)} onConfirm={async (s) => { t.setData(await api.changeTicketStatus(id, "resolved", { resolution_summary: s })); acts.reload(); }} />
        ) : (tk.status === "resolved" || tk.status === "closed") ? (
          <ReasonModal title="Reopen ticket" label="Reason for reopening" confirmLabel="Reopen"
            onClose={() => setModal(null)} onConfirm={async (s) => { t.setData(await api.changeTicketStatus(id, "in_progress", { status_reason: s })); acts.reload(); }} />
        ) : (
          <ReasonModal title={TICKET_ACTION[modal.to]} label="Reason" confirmLabel="Confirm" tone={modal.to === "cancelled" ? "danger" : "primary"}
            onClose={() => setModal(null)} onConfirm={async (s) => { t.setData(await api.changeTicketStatus(id, modal.to, { status_reason: s })); acts.reload(); }} />
        )
      )}
      {modal?.group && (
        <ReasonModal title="Transfer to another group" label="Reason for transfer" confirmLabel="Transfer"
          onClose={() => setModal(null)} onConfirm={async (s) => { t.setData(await api.patchTicket(id, { group_id: modal.group, group_reason: s })); acts.reload(); }} />
      )}
    </Page>
  );
}
