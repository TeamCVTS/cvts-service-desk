import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { Button, Card, ErrorNote, Field, Input, Modal, Page, PageHeader, Pill, Select, Spinner, Textarea } from "../../components/ui";

const KINDS = [["text", "Short text"], ["longtext", "Long text"], ["select", "Choice list"], ["date", "Date"], ["number", "Number"]];
const STATUS_STYLE = { published: "border-emerald-200 bg-emerald-50 text-emerald-700", draft: "border-amber-200 bg-amber-50 text-amber-700", retired: "border-slate-200 bg-slate-100 text-slate-500" };
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").replace(/^(\d)/, "f$1").slice(0, 40);

export default function CataloguePage() {
  const items = useAsync(() => api.listCatalogue(true), []);
  const groups = useAsync(() => api.listGroups(), []);
  const [editing, setEditing] = useState(null);

  return (
    <>
      <PageHeader title="Service catalogue" subtitle="What customers can ask for: the form they fill in, whether it needs approval, and the fulfilment checklist."
        actions={<Button tone="primary" onClick={() => setEditing("new")}><Plus size={15} /> New service</Button>} />
      <Page>
        <ErrorNote onRetry={items.reload}>{items.error}</ErrorNote>
        {items.loading && !items.data ? <Spinner /> : (
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
            {(items.data ?? []).map((i) => (
              <Card key={i.item_id} title={i.name} actions={<Pill className={STATUS_STYLE[i.status]}>{i.status}</Pill>}>
                <p className="text-sm text-slate-500">{i.blurb || "No description"}</p>
                <p className="mt-3 text-xs text-slate-500">{i.fields.length} field(s) - {i.tasks.length} task(s) - {i.needs_approval ? "needs approval" : "no approval"} - v{i.version}</p>
                <div className="mt-3"><Button size="sm" onClick={() => setEditing(i)}>Edit</Button></div>
              </Card>
            ))}
          </div>
        )}
      </Page>
      {editing && <ItemModal item={editing === "new" ? null : editing} groups={groups.data ?? []} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); items.reload(); }} />}
    </>
  );
}

function ItemModal({ item, groups, onClose, onSaved }) {
  const act = useAction();
  const [v, setV] = useState({ name: item?.name ?? "", blurb: item?.blurb ?? "", needs_approval: item?.needs_approval ?? true,
    title_field: item?.title_field ?? "", routing_group_id: item?.routing_group_id ?? "", status: item?.status ?? "published" });
  const [fields, setFields] = useState(item?.fields ?? []);
  const [tasks, setTasks] = useState(item?.tasks ?? []);
  const setField = (i, patch) => setFields((fs) => fs.map((f, j) => (j === i ? { ...f, ...patch } : f)));

  async function save() {
    // give new fields a key from their label, keeping keys unique
    const used = new Set();
    const cleaned = fields.map((f) => {
      let key = f.key || slug(f.label) || "field";
      let n = 1;
      while (used.has(key)) key = `${slug(f.label) || "field"}_${++n}`;
      used.add(key);
      return { key, label: f.label.trim(), kind: f.kind, required: !!f.required, placeholder: f.placeholder || null,
        options: f.kind === "select" ? (typeof f.options === "string" ? f.options.split(",") : f.options).map((o) => o.trim()).filter(Boolean) : [] };
    });
    const body = { name: v.name, blurb: v.blurb, needs_approval: v.needs_approval, fields: cleaned,
      title_field: v.title_field && cleaned.some((f) => f.key === v.title_field) ? v.title_field : null,
      tasks: tasks.filter((t) => t.trim()), routing_group_id: v.routing_group_id || null, status: v.status };
    const out = await act.run(() => (item ? api.updateCatalogueItem(item.item_id, body) : api.createCatalogueItem(body)));
    if (out) onSaved();
  }

  return (
    <Modal title={item ? `Edit ${item.name}` : "New service"} wide onClose={onClose}
      footer={<><Button onClick={onClose}>Cancel</Button><Button tone="primary" busy={act.busy} disabled={!v.name.trim() || fields.some((f) => !f.label.trim())} onClick={save}>Save</Button></>}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Name"><Input value={v.name} onChange={(e) => setV({ ...v, name: e.target.value })} /></Field>
        <Field label="Status"><Select value={v.status} onChange={(e) => setV({ ...v, status: e.target.value })}><option value="published">Published (visible to customers)</option><option value="draft">Draft</option><option value="retired">Retired</option></Select></Field>
      </div>
      <Field label="Short description"><Textarea rows={2} value={v.blurb} onChange={(e) => setV({ ...v, blurb: e.target.value })} /></Field>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Routed to group"><Select value={v.routing_group_id} onChange={(e) => setV({ ...v, routing_group_id: e.target.value })}><option value="">No group</option>{groups.map((g) => <option key={g.group_id} value={g.group_id}>{g.name}</option>)}</Select></Field>
        <label className="mt-6 flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" className="accent-[#1686c7]" checked={v.needs_approval} onChange={(e) => setV({ ...v, needs_approval: e.target.checked })} /> Needs approval before fulfilment</label>
      </div>

      <div>
        <div className="mb-1.5 flex items-center justify-between"><span className="text-xs font-semibold text-slate-600">Form fields</span>
          <Button size="sm" onClick={() => setFields([...fields, { key: "", label: "", kind: "text", required: false, options: "" }])}><Plus size={13} /> Add field</Button></div>
        <div className="space-y-2">
          {fields.length === 0 && <p className="text-sm text-slate-400">No fields. Customers only add an optional note.</p>}
          {fields.map((f, i) => (
            <div key={i} className="rounded-lg border border-[#e5ebef] p-2.5">
              <div className="grid gap-2 sm:grid-cols-[1fr_150px_auto_auto]">
                <Input placeholder="Question shown to the customer" value={f.label} onChange={(e) => setField(i, { label: e.target.value })} />
                <Select value={f.kind} onChange={(e) => setField(i, { kind: e.target.value })}>{KINDS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Select>
                <label className="flex items-center gap-1.5 text-xs text-slate-600"><input type="checkbox" className="accent-[#1686c7]" checked={!!f.required} onChange={(e) => setField(i, { required: e.target.checked })} />Required</label>
                <button onClick={() => setFields(fields.filter((_, j) => j !== i))} className="rounded p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600" aria-label="Remove field"><Trash2 size={14} /></button>
              </div>
              {f.kind === "select" && <Input className="mt-2" placeholder="Choices, separated by commas" value={Array.isArray(f.options) ? f.options.join(", ") : f.options} onChange={(e) => setField(i, { options: e.target.value })} />}
            </div>
          ))}
        </div>
      </div>
      {fields.length > 0 && (
        <Field label="Use this answer in the request title" hint="e.g. 'Software install: Figma'">
          <Select value={v.title_field} onChange={(e) => setV({ ...v, title_field: e.target.value })}>
            <option value="">Just the service name</option>
            {fields.filter((f) => f.label.trim() && (f.key || slug(f.label))).map((f) => <option key={f.key || slug(f.label)} value={f.key || slug(f.label)}>{f.label}</option>)}
          </Select>
        </Field>
      )}

      <div>
        <div className="mb-1.5 flex items-center justify-between"><span className="text-xs font-semibold text-slate-600">Fulfilment checklist (copied onto each request)</span>
          <Button size="sm" onClick={() => setTasks([...tasks, ""])}><Plus size={13} /> Add task</Button></div>
        <div className="space-y-2">
          {tasks.map((t, i) => (
            <div key={i} className="flex gap-2"><Input value={t} placeholder={`Task ${i + 1}`} onChange={(e) => setTasks(tasks.map((x, j) => (j === i ? e.target.value : x)))} />
              <button onClick={() => setTasks(tasks.filter((_, j) => j !== i))} className="rounded p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600" aria-label="Remove task"><Trash2 size={14} /></button></div>
          ))}
        </div>
      </div>
      {item && <p className="text-xs text-slate-400">Changing fields, tasks or the approval rule saves a new version. Requests already submitted keep the answers they were given.</p>}
      <ErrorNote>{act.error}</ErrorNote>
    </Modal>
  );
}
