import { useState } from "react";
import { Plus } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { formatDate } from "../../lib/format";
import { Button, Card, Empty, ErrorNote, Field, Input, Modal, Page, PageHeader, Pill, Spinner, Table, Textarea } from "../../components/ui";

export default function CustomersPage() {
  const customers = useAsync(() => api.listCustomers(), []);
  const [creating, setCreating] = useState(false);
  const [open, setOpen] = useState(null);

  const cols = [
    { key: "code", label: "Code", render: (c) => <span className="font-semibold text-[#26384a]">{c.code}</span> },
    { key: "name", label: "Organisation", render: (c) => c.name },
    { key: "status", label: "Status", render: (c) => <Pill className={c.status === "active" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-slate-200 bg-slate-100 text-slate-500"}>{c.status}</Pill> },
    { key: "created", label: "Added", render: (c) => <span className="text-xs text-slate-500">{formatDate(c.created_at)}</span> },
  ];
  return (
    <>
      <PageHeader title="Customers" subtitle="Organisations you support, and the people who contact the service desk."
        actions={<Button tone="primary" onClick={() => setCreating(true)}><Plus size={15} /> New customer</Button>} />
      <Page>
        <ErrorNote onRetry={customers.reload}>{customers.error}</ErrorNote>
        {customers.loading && !customers.data ? <Spinner /> : <Table columns={cols} rows={(customers.data ?? []).map((c) => ({ ...c, id: c.customer_id }))} onRowClick={setOpen} empty={<Empty title="No customers yet" />} />}
      </Page>
      {creating && <CreateModal onClose={() => setCreating(false)} onSaved={() => { setCreating(false); customers.reload(); }} />}
      {open && <DetailModal customer={open} onClose={() => setOpen(null)} onChanged={customers.reload} />}
    </>
  );
}

function CreateModal({ onClose, onSaved }) {
  const act = useAction();
  const [v, setV] = useState({ code: "", name: "", notes: "" });
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });
  return (
    <Modal title="New customer" onClose={onClose}
      footer={<><Button onClick={onClose}>Cancel</Button><Button tone="primary" busy={act.busy} disabled={!v.code.trim() || !v.name.trim()}
        onClick={async () => { (await act.run(() => api.createCustomer({ ...v, notes: v.notes || undefined }))) && onSaved(); }}>Create</Button></>}>
      <Field label="Code" hint="A short unique reference, e.g. NSH-001."><Input autoFocus value={v.code} onChange={set("code")} /></Field>
      <Field label="Name"><Input value={v.name} onChange={set("name")} /></Field>
      <Field label="Notes"><Textarea value={v.notes} onChange={set("notes")} /></Field>
      <ErrorNote>{act.error}</ErrorNote>
    </Modal>
  );
}

function DetailModal({ customer, onClose, onChanged }) {
  const contacts = useAsync(() => api.listContacts(customer.customer_id), [customer.customer_id]);
  const act = useAction();
  const [name, setName] = useState(customer.name);
  const [status, setStatus] = useState(customer.status);
  const [c, setC] = useState({ name: "", email: "", role: "", phone: "" });

  async function saveOrg() {
    await act.run(async () => {
      if (name.trim() && name !== customer.name) await api.updateCustomer(customer.customer_id, { name });
      if (status !== customer.status) await api.setCustomerStatus(customer.customer_id, status);
    });
    onChanged();
  }
  async function addContact() {
    const out = await act.run(() => api.createContact(customer.customer_id, { name: c.name, email: c.email, role: c.role || undefined, phone: c.phone || undefined }));
    if (out) { setC({ name: "", email: "", role: "", phone: "" }); contacts.reload(); }
  }
  return (
    <Modal title={`${customer.code} - ${customer.name}`} wide onClose={onClose} footer={<Button onClick={onClose}>Close</Button>}>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Name" className="sm:col-span-2"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Status"><select className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm" value={status} onChange={(e) => setStatus(e.target.value)}><option value="active">Active</option><option value="inactive">Inactive</option></select></Field>
      </div>
      <div className="flex justify-end"><Button size="sm" busy={act.busy} onClick={saveOrg} disabled={name === customer.name && status === customer.status}>Save changes</Button></div>

      <Card title="Contacts" pad={false}>
        <ul className="divide-y divide-[#f0f3f6]">
          {(contacts.data ?? []).map((k) => (
            <li key={k.contact_id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm">
              <span><span className="font-medium text-[#26384a]">{k.name}</span> <span className="text-xs text-slate-400">{k.email}{k.role ? ` - ${k.role}` : ""}</span></span>
              {k.user_id ? <Pill className="border-emerald-200 bg-emerald-50 text-emerald-700">Has login</Pill> : <Pill className="border-slate-200 bg-slate-50 text-slate-500">No login</Pill>}
            </li>
          ))}
          {contacts.data?.length === 0 && <li className="px-4 py-3 text-sm text-slate-400">No contacts yet.</li>}
        </ul>
        <div className="grid gap-2 border-t border-[#eef2f5] p-3 sm:grid-cols-4">
          <Input placeholder="Name" value={c.name} onChange={(e) => setC({ ...c, name: e.target.value })} />
          <Input placeholder="Email" value={c.email} onChange={(e) => setC({ ...c, email: e.target.value })} />
          <Input placeholder="Role (optional)" value={c.role} onChange={(e) => setC({ ...c, role: e.target.value })} />
          <Button busy={act.busy} disabled={!c.name.trim() || !c.email.trim()} onClick={addContact}>Add contact</Button>
        </div>
        <p className="px-4 pb-3 text-[11px] text-slate-400">To give a contact a login, create a customer user for this organisation on the Users page.</p>
      </Card>
      <ErrorNote>{act.error}</ErrorNote>
    </Modal>
  );
}
