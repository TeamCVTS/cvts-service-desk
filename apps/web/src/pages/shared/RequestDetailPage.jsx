import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Check, ShieldCheck } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { useAuth } from "../../state/useAuth";
import { requestRef, formatDateTime } from "../../lib/format";
import { SR_ACTION } from "../../lib/workflow";
import { Button, Card, ErrorNote, Field, Page, PriorityTag, RequestStatus, Select, Spinner, Textarea } from "../../components/ui";
import StatusStepper from "../../components/ui/StatusStepper";
import Timeline from "../../components/ui/Timeline";
import ReasonModal from "../../components/ui/ReasonModal";

/** One screen for both sides. mode = "staff" (admin/agent) | "customer". */
export default function RequestDetailPage({ mode }) {
  const { id } = useParams();
  const staff = mode === "staff";
  const { me } = useAuth();
  const { data: r, loading, error, setData } = useAsync(() => api.getRequest(id), [id]);
  const { data: team } = useAsync(() => (staff ? api.staff() : Promise.resolve([])), [staff]);
  const act = useAction();
  const [modal, setModal] = useState(null);
  const [note, setNote] = useState("");
  const [noteKind, setNoteKind] = useState("public");

  const back = staff ? "/agent/requests" : "/portal/requests";
  if (loading && !r) return <Spinner />;
  if (error && !r) return <Page><ErrorNote>{error}</ErrorNote><Link to={back} className="text-sm text-[#1686c7]">Back</Link></Page>;
  if (!r) return null;

  const apply = (fn) => act.run(async () => setData(await fn()));
  const allDone = r.tasks.every((t) => t.done);
  const events = r.activities.map((a) => ({
    id: a.activity_id,
    kind: a.kind === "status" ? "system" : a.kind,
    author: a.author_name,
    at: a.created_at,
    body: a.kind === "status"
      ? `${a.author_name ?? "Someone"} moved this to ${a.to_status.replace(/_/g, " ")}${a.body ? `. ${a.body}` : ""}`
      : a.body,
  }));
  const own = r.requester_user_id === me?.user_id;

  async function sendNote() {
    if (!note.trim()) return;
    await apply(async () => { const out = await api.addRequestNote(r.request_id, staff ? noteKind : "public", note.trim()); setNote(""); return out; });
  }

  return (
    <Page>
      <Link to={back} className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-[#1686c7]"><ArrowLeft size={14} /> Back to requests</Link>

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-slate-400">{requestRef(r)} - {r.item_name}</p>
          <h2 className="text-xl font-semibold tracking-[-0.02em] text-[#26384a]">{r.title}</h2>
          <div className="mt-2 flex flex-wrap items-center gap-3"><RequestStatus status={r.status} /><PriorityTag priority={r.priority} /></div>
        </div>
        <div className="flex flex-wrap gap-2">
          {r.allowed_next.map((to) => {
            const a = SR_ACTION[to];
            const blocked = to === "fulfilled" && !allDone;
            return (
              <Button key={to} tone={a.tone} busy={act.busy} disabled={blocked} title={blocked ? "Tick every task first." : undefined}
                onClick={() => (to === "cancelled" ? setModal("cancel") : apply(() => api.transitionRequest(r.request_id, to)))}>
                {a.label}
              </Button>
            );
          })}
        </div>
      </div>
      <ErrorNote>{act.error}</ErrorNote>

      <Card><StatusStepper request={r} /></Card>

      {staff && r.can_decide && (
        <Card title="Approval needed" className="border-violet-200">
          <p className="mb-3 text-sm text-slate-600">Review the request below, then approve or reject it.</p>
          <div className="flex gap-2">
            <Button tone="primary" busy={act.busy} onClick={() => apply(() => api.decideRequest(r.request_id, "approved"))}><Check size={14} /> Approve</Button>
            <Button tone="danger" onClick={() => setModal("reject")}>Reject</Button>
          </div>
        </Card>
      )}
      {staff && r.status === "pending_approval" && !r.can_decide && (
        <p className="rounded-lg border border-violet-200 bg-violet-50 px-3 py-2 text-sm text-violet-800">
          Waiting for an administrator or group lead to approve.{own ? " You raised this request, so someone else has to approve it." : ""}
        </p>
      )}
      {r.approval && (
        <p className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm ${r.approval.decision === "approved" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-rose-200 bg-rose-50 text-rose-800"}`}>
          <ShieldCheck size={15} />
          {r.approval.decision === "approved" ? "Approved" : "Rejected"} by {r.approval.by} on {formatDateTime(r.approval.at)}
          {r.approval.reason ? ` - ${r.approval.reason}` : ""}
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card title="Request details">
            <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
              {r.details.map((d, i) => (
                <div key={i}><dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">{d.label}</dt><dd className="text-sm text-slate-700">{d.value}</dd></div>
              ))}
            </dl>
          </Card>

          {(staff || r.tasks.length > 0) && (
            <Card title={`Fulfilment tasks (${r.tasks.filter((t) => t.done).length}/${r.tasks.length})`}>
              <ul className="space-y-2">
                {r.tasks.map((t) => {
                  const editable = staff && r.status === "in_fulfilment";
                  return (
                    <li key={t.task_id} className="flex items-center gap-2.5 text-sm">
                      <input type="checkbox" checked={t.done} disabled={!editable || act.busy} className="h-4 w-4 accent-[#1686c7]"
                        onChange={(e) => apply(() => api.toggleTask(r.request_id, t.task_id, e.target.checked))} />
                      <span className={t.done ? "text-slate-400 line-through" : "text-slate-700"}>{t.label}</span>
                    </li>
                  );
                })}
              </ul>
              {staff && r.status !== "in_fulfilment" && r.tasks.length > 0 && <p className="mt-3 text-xs text-slate-400">Tasks unlock once fulfilment starts.</p>}
            </Card>
          )}

          <Card title="Activity">
            <Timeline items={events} />
            {r.status !== "closed" && r.status !== "cancelled" && r.status !== "rejected" && (
              <div className="mt-4 space-y-2 border-t border-[#eef2f5] pt-4">
                {staff && (
                  <div className="flex gap-1.5 text-xs">
                    {["public", "internal"].map((k) => (
                      <button key={k} onClick={() => setNoteKind(k)} className={`rounded-md px-2.5 py-1 font-semibold ${noteKind === k ? "bg-[#1686c7] text-white" : "bg-slate-100 text-slate-600"}`}>
                        {k === "public" ? "Reply to customer" : "Internal note"}
                      </button>
                    ))}
                  </div>
                )}
                <Textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder={staff && noteKind === "internal" ? "Only the service desk sees this" : "Write a message"} />
                <div className="flex justify-end"><Button tone="primary" busy={act.busy} disabled={!note.trim()} onClick={sendNote}>Send</Button></div>
              </div>
            )}
          </Card>
        </div>

        <div className="space-y-4">
          <Card title="Requester">
            <p className="text-sm font-semibold text-[#26384a]">{r.requester_name}</p>
            {r.requester_email && <p className="text-xs text-slate-500">{r.requester_email}</p>}
            {r.customer_name && <p className="mt-1 text-xs text-slate-500">{r.customer_name}</p>}
            <p className="mt-2 text-xs text-slate-400">Submitted {formatDateTime(r.created_at)}</p>
          </Card>
          {staff && (
            <Card title="Handling">
              <Field label="Assigned to">
                <Select value={r.assignee_user_id ?? ""} disabled={act.busy}
                  onChange={(e) => apply(() => api.assignRequest(r.request_id, e.target.value || null))}>
                  <option value="">Unassigned</option>
                  {(team ?? []).map((u) => <option key={u.user_id} value={u.user_id}>{u.full_name}</option>)}
                </Select>
              </Field>
              {r.group_name && <p className="mt-3 text-xs text-slate-500">Routed to <b>{r.group_name}</b></p>}
            </Card>
          )}
          {!staff && r.assignee_name && <Card title="Handled by"><p className="text-sm text-slate-700">{r.assignee_name}</p></Card>}
        </div>
      </div>

      {modal === "cancel" && (
        <ReasonModal title="Cancel this request?" label="Reason" confirmLabel="Cancel request" tone="danger"
          onClose={() => setModal(null)} onConfirm={async (reason) => setData(await api.transitionRequest(r.request_id, "cancelled", reason))} />
      )}
      {modal === "reject" && (
        <ReasonModal title="Reject this request" label="Reason for rejecting" confirmLabel="Reject" tone="danger"
          onClose={() => setModal(null)} onConfirm={async (reason) => setData(await api.decideRequest(r.request_id, "rejected", reason))} />
      )}
    </Page>
  );
}
