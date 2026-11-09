import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { Button, Card, ErrorNote, Field, Page, Select, Spinner, Textarea } from "../../components/ui";
import DynamicForm from "../../components/ui/DynamicForm";

export default function NewRequestPage() {
  const { itemId } = useParams();
  const navigate = useNavigate();
  const { data: items, loading, error } = useAsync(() => api.listCatalogue(), []);
  const act = useAction();
  const [values, setValues] = useState({});
  const [priority, setPriority] = useState("normal");
  const [notes, setNotes] = useState("");
  const [errors, setErrors] = useState({});

  if (loading) return <Spinner />;
  const item = (items ?? []).find((i) => i.item_id === itemId);
  if (error || !item) return <Page><ErrorNote>{error ?? "That service isn't available."}</ErrorNote><Link to="/portal" className="text-sm text-[#1686c7]">Back to the portal</Link></Page>;

  async function submit(e) {
    e.preventDefault();
    const missing = {};
    item.fields.forEach((f) => { if (f.required && !(values[f.key] ?? "").trim()) missing[f.key] = "Required"; });
    setErrors(missing);
    if (Object.keys(missing).length) return;
    const r = await act.run(() => api.createRequest({ item_id: item.item_id, answers: values, priority, notes: notes || undefined }));
    if (r) navigate(`/portal/requests/${r.request_id}`, { replace: true });
  }
  return (
    <Page className="max-w-2xl">
      <Link to="/portal" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-[#1686c7]"><ArrowLeft size={14} /> Back</Link>
      <Card title={item.name}>
        <p className="mb-4 text-sm text-slate-500">{item.blurb}</p>
        <p className={`mb-4 rounded-lg px-3 py-2 text-xs ${item.needs_approval ? "bg-amber-50 text-amber-800" : "bg-emerald-50 text-emerald-800"}`}>
          {item.needs_approval ? "This request needs approval before the service desk can start." : "No approval needed. The service desk can start straight away."}
        </p>
        <form onSubmit={submit} className="space-y-4">
          <DynamicForm fields={item.fields} values={values} onChange={setValues} errors={errors} />
          <Field label="How urgent?"><Select value={priority} onChange={(e) => setPriority(e.target.value)}>
            <option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></Select></Field>
          <Field label="Anything else we should know?"><Textarea value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
          <ErrorNote>{act.error}</ErrorNote>
          <div className="flex justify-end gap-2"><Button onClick={() => navigate(-1)}>Cancel</Button><Button type="submit" tone="primary" busy={act.busy}>Submit request</Button></div>
        </form>
      </Card>
    </Page>
  );
}
