import { useState } from "react";
import { KeyRound, Plus } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { useAuth } from "../../state/useAuth";
import { humanize } from "../../lib/format";
import { Button, ErrorNote, Field, Input, Modal, Page, PageHeader, Pill, RolePill, Select, Spinner, Table } from "../../components/ui";

const STAFF_ROLES = [["agent", "Agent"], ["group_lead", "Group lead (can approve)"], ["tenant_admin", "Administrator"]];
const CUSTOMER_ROLES = [["requester", "Requester (sees own tickets)"], ["customer_manager", "Customer manager (sees organisation)"]];
const AREA_STYLE = { admin: "border-violet-200 bg-violet-50 text-violet-700", agent: "border-sky-200 bg-sky-50 text-sky-700", customer: "border-emerald-200 bg-emerald-50 text-emerald-700" };

export default function UsersPage() {
  const { me } = useAuth();
  const users = useAsync(() => api.listUsers(), []);
  const customers = useAsync(() => api.listCustomers(), []);
  const groups = useAsync(() => api.listGroups(), []);
  const [editing, setEditing] = useState(null);   // user | "new"
  const [pw, setPw] = useState(null);
  const [filter, setFilter] = useState("");

  const rows = (users.data ?? []).filter((u) => !filter || u.area === filter);
  const cols = [
    { key: "name", label: "Name", render: (u) => <div><p className="font-medium text-[#26384a]">{u.full_name}</p><p className="text-xs text-slate-400">{u.email}</p></div> },
    { key: "area", label: "Area", render: (u) => <Pill className={AREA_STYLE[u.area] ?? ""}>{humanize(u.area ?? "none")}</Pill> },
    { key: "roles", label: "Roles", render: (u) => <div className="flex flex-wrap gap-1">{u.roles.map((r) => <RolePill key={r} role={r} />)}</div> },
    { key: "org", label: "Organisation / groups", render: (u) => u.customer_name ?? (u.group_ids.length ? `${u.group_ids.length} group(s)` : "-") },
    { key: "state", label: "Status", render: (u) => u.is_active ? <span className="text-xs font-semibold text-emerald-700">Active</span> : <span className="text-xs font-semibold text-slate-400">Deactivated</span> },
    { key: "act", label: "", className: "text-right", render: (u) => <div className="flex justify-end gap-1.5">
      <Button size="sm" onClick={(e) => { e.stopPropagation(); setPw(u); }}><KeyRound size={13} /></Button>
      <Button size="sm" onClick={(e) => { e.stopPropagation(); setEditing(u); }}>Edit</Button></div> },
  ];
  return (
    <>
      <PageHeader title="Users" subtitle="Everyone who can sign in: administrators, agents and customer users. Roles take effect immediately."
        actions={<Button tone="primary" onClick={() => setEditing("new")}><Plus size={15} /> New user</Button>} />
      <Page>
        <div className="flex gap-1.5 text-xs">
          {[["", "Everyone"], ["admin", "Administrators"], ["agent", "Agents"], ["customer", "Customers"]].map(([k, l]) => (
            <button key={k} onClick={() => setFilter(k)} className={`rounded-md px-3 py-1.5 font-semibold ${filter === k ? "bg-[#1686c7] text-white" : "border border-slate-200 bg-white text-slate-600"}`}>{l}</button>
          ))}
        </div>
        <ErrorNote onRetry={users.reload}>{users.error}</ErrorNote>
        {users.loading && !users.data ? <Spinner /> : <Table columns={cols} rows={rows.map((u) => ({ ...u, id: u.user_id }))} />}
      </Page>
      {editing && <UserModal user={editing === "new" ? null : editing} self={me?.user_id} customers={customers.data ?? []} groups={groups.data ?? []}
        onClose={() => setEditing(null)} onSaved={() => { setEditing(null); users.reload(); }} />}
      {pw && <PasswordModal user={pw} onClose={() => setPw(null)} />}
    </>
  );
}

function UserModal({ user, self, customers, groups, onClose, onSaved }) {
  const act = useAction();
  const isNew = !user;
  const [kind, setKind] = useState(user ? (user.area === "customer" ? "customer" : "staff") : "staff");
  const [v, setV] = useState({
    email: user?.email ?? "", full_name: user?.full_name ?? "", password: "",
    role: user?.roles?.[0] ?? "agent", customer_id: user?.customer_id ?? "", group_ids: user?.group_ids ?? [], is_active: user?.is_active ?? true,
  });
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });
  const roleOptions = kind === "staff" ? STAFF_ROLES : CUSTOMER_ROLES;
  const role = roleOptions.some(([r]) => r === v.role) ? v.role : roleOptions[0][0];
  const toggleGroup = (id) => setV({ ...v, group_ids: v.group_ids.includes(id) ? v.group_ids.filter((g) => g !== id) : [...v.group_ids, id] });

  async function save() {
    const body = isNew
      ? { email: v.email, full_name: v.full_name, password: v.password, roles: [role],
          customer_id: kind === "customer" ? v.customer_id || undefined : undefined,
          group_ids: kind === "staff" ? v.group_ids : [] }
      : { full_name: v.full_name, roles: [role], is_active: v.is_active,
          customer_id: kind === "customer" ? v.customer_id || undefined : undefined,
          group_ids: kind === "staff" ? v.group_ids : undefined };
    const out = await act.run(() => (isNew ? api.createUser(body) : api.updateUser(user.user_id, body)));
    if (out) onSaved();
  }
  const isSelf = user?.user_id === self;
  return (
    <Modal title={isNew ? "New user" : `Edit ${user.full_name}`} wide onClose={onClose}
      footer={<><Button onClick={onClose}>Cancel</Button><Button tone="primary" busy={act.busy} onClick={save}
        disabled={!v.full_name.trim() || (isNew && (!v.email.trim() || v.password.length < 8)) || (kind === "customer" && !v.customer_id)}>{isNew ? "Create user" : "Save"}</Button></>}>
      {isNew && (
        <div className="flex gap-1.5 text-xs">
          {[["staff", "Service desk staff"], ["customer", "Customer user"]].map(([k, l]) => (
            <button key={k} onClick={() => setKind(k)} className={`rounded-md px-3 py-1.5 font-semibold ${kind === k ? "bg-[#1686c7] text-white" : "border border-slate-200 text-slate-600"}`}>{l}</button>
          ))}
        </div>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Full name"><Input value={v.full_name} onChange={set("full_name")} /></Field>
        <Field label="Email"><Input type="email" disabled={!isNew} value={v.email} onChange={set("email")} /></Field>
      </div>
      {isNew && <Field label="Temporary password" hint="At least 8 characters. Share it securely; the user can change it later."><Input type="text" autoComplete="off" value={v.password} onChange={set("password")} /></Field>}
      <Field label="Role"><Select value={role} onChange={set("role")} disabled={isSelf}>{roleOptions.map(([r, l]) => <option key={r} value={r}>{l}</option>)}</Select></Field>
      {kind === "customer" && (
        <Field label="Customer organisation" hint="The user is linked to the contact with this email (created if missing).">
          <Select value={v.customer_id} onChange={set("customer_id")}><option value="">Choose...</option>{customers.map((c) => <option key={c.customer_id} value={c.customer_id}>{c.name}</option>)}</Select>
        </Field>
      )}
      {kind === "staff" && groups.length > 0 && (
        <Field label="Resolver groups">
          <div className="flex flex-wrap gap-2">{groups.map((g) => (
            <label key={g.group_id} className="flex items-center gap-1.5 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs text-slate-700">
              <input type="checkbox" className="accent-[#1686c7]" checked={v.group_ids.includes(g.group_id)} onChange={() => toggleGroup(g.group_id)} />{g.name}</label>))}</div>
        </Field>
      )}
      {!isNew && (
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" className="accent-[#1686c7]" checked={v.is_active} disabled={isSelf} onChange={(e) => setV({ ...v, is_active: e.target.checked })} />
          Account is active {isSelf && <span className="text-xs text-slate-400">(you can't deactivate yourself)</span>}
        </label>
      )}
      <ErrorNote>{act.error}</ErrorNote>
    </Modal>
  );
}

function PasswordModal({ user, onClose }) {
  const act = useAction();
  const [pw, setPw] = useState("");
  const [done, setDone] = useState(false);
  return (
    <Modal title={`Reset password for ${user.full_name}`} onClose={onClose}
      footer={<><Button onClick={onClose}>{done ? "Close" : "Cancel"}</Button>{!done && <Button tone="primary" busy={act.busy} disabled={pw.length < 8}
        onClick={async () => { await act.run(async () => { await api.resetPassword(user.user_id, pw); setDone(true); }); }}>Set password</Button>}</>}>
      {done ? <p className="text-sm text-emerald-700">Password updated. Share it with {user.full_name} securely.</p>
        : <Field label="New password" hint="At least 8 characters."><Input autoFocus autoComplete="off" value={pw} onChange={(e) => setPw(e.target.value)} /></Field>}
      <ErrorNote>{act.error}</ErrorNote>
    </Modal>
  );
}
