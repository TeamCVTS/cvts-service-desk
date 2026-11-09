import { useState } from "react";
import { Plus } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { Button, Card, Empty, ErrorNote, Field, Input, Modal, Page, PageHeader, Pill, Spinner, Textarea } from "../../components/ui";

export default function GroupsPage() {
  const groups = useAsync(() => api.listGroups(), []);
  const staff = useAsync(() => api.staff(), []);
  const [editing, setEditing] = useState(null);
  const nameOf = (id) => staff.data?.find((u) => u.user_id === id)?.full_name ?? "Unknown";

  return (
    <>
      <PageHeader title="Resolver groups" subtitle="Teams that tickets and requests are routed to."
        actions={<Button tone="primary" onClick={() => setEditing("new")}><Plus size={15} /> New group</Button>} />
      <Page>
        <ErrorNote onRetry={groups.reload}>{groups.error}</ErrorNote>
        {groups.loading && !groups.data ? <Spinner /> : (groups.data ?? []).length === 0 ? <Empty title="No groups yet" /> : (
          <div className="grid gap-3 md:grid-cols-2">
            {groups.data.map((g) => (
              <Card key={g.group_id} title={g.name} actions={<div className="flex items-center gap-2">{!g.is_active && <Pill className="border-slate-200 bg-slate-100 text-slate-500">Inactive</Pill>}<Button size="sm" onClick={() => setEditing(g)}>Edit</Button></div>}>
                <p className="text-sm text-slate-500">{g.description || "No description"}</p>
                <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-400">Members ({g.member_ids.length})</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {g.member_ids.length === 0 && <span className="text-sm text-slate-400">No members yet</span>}
                  {g.member_ids.map((id) => <Pill key={id} className="border-slate-200 bg-slate-50 text-slate-700">{nameOf(id)}{id === g.lead_user_id ? " (lead)" : ""}</Pill>)}
                </div>
              </Card>
            ))}
          </div>
        )}
      </Page>
      {editing && <GroupModal group={editing === "new" ? null : editing} staff={staff.data ?? []} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); groups.reload(); }} />}
    </>
  );
}

function GroupModal({ group, staff, onClose, onSaved }) {
  const act = useAction();
  const [v, setV] = useState({ name: group?.name ?? "", description: group?.description ?? "", lead: group?.lead_user_id ?? "", active: group?.is_active ?? true });
  const [members, setMembers] = useState(group?.member_ids ?? []);
  const toggle = (id) => setMembers((m) => (m.includes(id) ? m.filter((x) => x !== id) : [...m, id]));

  async function save() {
    const ok = await act.run(async () => {
      const body = { name: v.name, description: v.description || null, lead_user_id: v.lead || null };
      const g = group ? await api.updateGroup(group.group_id, { ...body, is_active: v.active }) : await api.createGroup(body);
      await api.setGroupMembers(g.group_id, members);
      return true;
    });
    if (ok) onSaved();
  }
  return (
    <Modal title={group ? `Edit ${group.name}` : "New group"} wide onClose={onClose}
      footer={<><Button onClick={onClose}>Cancel</Button><Button tone="primary" busy={act.busy} disabled={!v.name.trim()} onClick={save}>Save</Button></>}>
      <Field label="Name"><Input value={v.name} onChange={(e) => setV({ ...v, name: e.target.value })} /></Field>
      <Field label="Description"><Textarea rows={2} value={v.description} onChange={(e) => setV({ ...v, description: e.target.value })} /></Field>
      <Field label="Members" hint="Only active agents, group leads and administrators can be members.">
        <div className="flex flex-wrap gap-2">{staff.map((u) => (
          <label key={u.user_id} className="flex items-center gap-1.5 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs text-slate-700">
            <input type="checkbox" className="accent-[#1686c7]" checked={members.includes(u.user_id)} onChange={() => toggle(u.user_id)} />{u.full_name}</label>))}</div>
      </Field>
      <Field label="Group lead">
        <select className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm" value={v.lead} onChange={(e) => setV({ ...v, lead: e.target.value })}>
          <option value="">None</option>{staff.map((u) => <option key={u.user_id} value={u.user_id}>{u.full_name}</option>)}</select>
      </Field>
      {group && <label className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" className="accent-[#1686c7]" checked={v.active} onChange={(e) => setV({ ...v, active: e.target.checked })} /> Group is active</label>}
      <ErrorNote>{act.error}</ErrorNote>
    </Modal>
  );
}
