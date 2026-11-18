import { useState } from "react";
import { Plus } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { Button, Card, Empty, ErrorNote, Field, Input, Modal, Page, PageHeader, Pill, Spinner, Textarea } from "../../components/ui";

export default function ServicesPage() {
  const services = useAsync(() => api.listServices(true), []);
  const groups = useAsync(() => api.listGroups(), []);
  const [editing, setEditing] = useState(null);

  return (
    <>
      <PageHeader title="Services" subtitle="Manage the services used to classify tickets and filter operational reports."
        actions={<Button tone="primary" onClick={() => setEditing("new")}><Plus size={15} /> New service</Button>} />
      <Page>
        <ErrorNote onRetry={services.reload}>{services.error}</ErrorNote>
        {services.loading && !services.data ? <Spinner /> : (services.data ?? []).length === 0 ? (
          <Empty title="No services yet" description="Create a service to classify incoming tickets and use service-level dashboard filters." />
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {services.data.map((service) => (
              <Card key={service.service_id} title={service.name} actions={
                <div className="flex items-center gap-2">
                  {!service.is_active && <Pill className="border-slate-200 bg-slate-100 text-slate-500">Inactive</Pill>}
                  <Button size="sm" onClick={() => setEditing(service)}>Edit</Button>
                </div>
              }>
                <p className="text-sm text-slate-500">{service.description || "No description"}</p>
                <p className="mt-2 text-xs text-slate-400">Fulfilment group: {groups.data?.find((g) => g.group_id === service.fulfilment_group_id)?.name ?? "Not assigned"}</p>
              </Card>
            ))}
          </div>
        )}
      </Page>
      {editing && <ServiceModal service={editing === "new" ? null : editing} groups={groups.data ?? []}
        onClose={() => setEditing(null)} onSaved={() => { setEditing(null); services.reload(); }} />}
    </>
  );
}

function ServiceModal({ service, groups, onClose, onSaved }) {
  const act = useAction();
  const [v, setV] = useState({
    name: service?.name ?? "",
    description: service?.description ?? "",
    fulfilment_group_id: service?.fulfilment_group_id ?? "",
    is_active: service?.is_active ?? true,
  });
  async function save() {
    const body = {
      name: v.name.trim(),
      description: v.description.trim() || null,
      fulfilment_group_id: v.fulfilment_group_id || null,
    };
    const result = await act.run(() => service
      ? api.updateService(service.service_id, { ...body, is_active: v.is_active })
      : api.createService(body));
    if (result) onSaved();
  }
  return (
    <Modal title={service ? `Edit ${service.name}` : "New service"} onClose={onClose}
      footer={<><Button onClick={onClose}>Cancel</Button><Button tone="primary" busy={act.busy} disabled={!v.name.trim()} onClick={save}>Save</Button></>}>
      <Field label="Service name"><Input autoFocus value={v.name} onChange={(e) => setV({ ...v, name: e.target.value })} /></Field>
      <Field label="Description"><Textarea rows={3} value={v.description} onChange={(e) => setV({ ...v, description: e.target.value })} /></Field>
      <Field label="Default fulfilment group">
        <select className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm" value={v.fulfilment_group_id}
          onChange={(e) => setV({ ...v, fulfilment_group_id: e.target.value })}>
          <option value="">None</option>
          {groups.filter((g) => g.is_active).map((g) => <option key={g.group_id} value={g.group_id}>{g.name}</option>)}
        </select>
      </Field>
      {service && <label className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" className="accent-[#1686c7]" checked={v.is_active} onChange={(e) => setV({ ...v, is_active: e.target.checked })} /> Service is active</label>}
      <ErrorNote>{act.error}</ErrorNote>
    </Modal>
  );
}
