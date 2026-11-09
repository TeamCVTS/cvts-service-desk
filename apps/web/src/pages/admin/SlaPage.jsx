import { useState } from "react";
import { Plus } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { minutesLabel } from "../../lib/format";
import { PRIORITIES } from "../../lib/workflow";
import { Button, ErrorNote, Field, Input, Modal, Page, PageHeader, Pill, Select, Spinner, Table } from "../../components/ui";

export default function SlaPage() {
  const slas = useAsync(() => api.listSla(), []);
  const customers = useAsync(() => api.listCustomers(), []);
  const [editing, setEditing] = useState(null);

  const cols = [
    { key: "name", label: "Policy", render: (p) => <span className={`font-medium ${p.is_active ? "text-[#26384a]" : "text-slate-400"}`}>{p.name}</span> },
    { key: "scope", label: "Applies to", render: (p) => <span className="text-sm text-slate-600">{[p.customer_name ?? "All customers", p.ticket_type ? p.ticket_type.replace("_", " ") : "all types", p.priority ? `${p.priority} priority` : "any priority"].join(" - ")}</span> },
    { key: "resp", label: "First response", render: (p) => minutesLabel(p.response_minutes) },
    { key: "reso", label: "Resolution", render: (p) => minutesLabel(p.resolution_minutes) },
    { key: "state", label: "", render: (p) => (p.is_active ? <Pill className="border-emerald-200 bg-emerald-50 text-emerald-700">Active</Pill> : <Pill className="border-slate-200 bg-slate-100 text-slate-500">Off</Pill>) },
  ];
  return (
    <>
      <PageHeader title="SLA policies" subtitle="Targets are picked per ticket: customer-specific rules beat general ones, then type, then priority. Clock time (24/7) for now."
        actions={<Button tone="primary" onClick={() => setEditing("new")}><Plus size={15} /> New policy</Button>} />
      <Page>
        <ErrorNote onRetry={slas.reload}>{slas.error}</ErrorNote>
        {slas.loading && !slas.data ? <Spinner /> : <Table columns={cols} rows={(slas.data ?? []).map((p) => ({ ...p, id: p.policy_id }))} onRowClick={setEditing} />}
        <p className="text-xs text-slate-400">A ticket's SLA is fixed when it is created and re-timed if its priority changes. Editing a policy affects new tickets only.</p>
      </Page>
      {editing && <PolicyModal policy={editing === "new" ? null : editing} customers={customers.data ?? []} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); slas.reload(); }} />}
    </>
  );
}

function PolicyModal({ policy, customers, onClose, onSaved }) {
  const act = useAction();
  const [v, setV] = useState({ name: policy?.name ?? "", customer_id: policy?.customer_id ?? "", priority: policy?.priority ?? "", resp: policy?.response_minutes ?? 60, reso: policy?.resolution_minutes ?? 480, active: policy?.is_active ?? true });
  async function save() {
    const out = await act.run(() => policy
      ? api.updateSla(policy.policy_id, { name: v.name, response_minutes: Number(v.resp), resolution_minutes: Number(v.reso), is_active: v.active })
      : api.createSla({ name: v.name, customer_id: v.customer_id || null, priority: v.priority || null, response_minutes: Number(v.resp), resolution_minutes: Number(v.reso) }));
    if (out) onSaved();
  }
  return (
    <Modal title={policy ? `Edit ${policy.name}` : "New SLA policy"} onClose={onClose}
      footer={<><Button onClick={onClose}>Cancel</Button><Button tone="primary" busy={act.busy} disabled={!v.name.trim() || !(Number(v.resp) > 0) || !(Number(v.reso) > 0)} onClick={save}>Save</Button></>}>
      <Field label="Name"><Input value={v.name} onChange={(e) => setV({ ...v, name: e.target.value })} /></Field>
      {!policy && (
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Customer"><Select value={v.customer_id} onChange={(e) => setV({ ...v, customer_id: e.target.value })}><option value="">All customers</option>{customers.map((c) => <option key={c.customer_id} value={c.customer_id}>{c.name}</option>)}</Select></Field>
          <Field label="Priority"><Select value={v.priority} onChange={(e) => setV({ ...v, priority: e.target.value })}><option value="">Any priority</option>{PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}</Select></Field>
        </div>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="First response (minutes)"><Input type="number" min="1" value={v.resp} onChange={(e) => setV({ ...v, resp: e.target.value })} /></Field>
        <Field label="Resolution (minutes)"><Input type="number" min="1" value={v.reso} onChange={(e) => setV({ ...v, reso: e.target.value })} /></Field>
      </div>
      <p className="text-xs text-slate-400">{minutesLabel(Number(v.resp) || 0)} to respond, {minutesLabel(Number(v.reso) || 0)} to resolve.</p>
      {policy && <label className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" className="accent-[#1686c7]" checked={v.active} onChange={(e) => setV({ ...v, active: e.target.checked })} /> Policy is active</label>}
      <ErrorNote>{act.error}</ErrorNote>
    </Modal>
  );
}
