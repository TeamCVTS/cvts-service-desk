import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { Button, Card, ErrorNote, Field, Input, Page, Select, Textarea } from "../../components/ui";

export default function NewTicketPage() {
  const navigate = useNavigate();
  const act = useAction();
  const services = useAsync(() => api.listServices(), []);
  const [v, setV] = useState({ title: "", description: "", priority: "normal", service_id: "" });
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    const t = await act.run(() => api.createTicket({ ...v, service_id: v.service_id || null }));
    if (t) navigate(`/portal/tickets/${t.ticket_id}`, { replace: true });
  }
  return (
    <Page className="max-w-2xl">
      <Link to="/portal/tickets" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-[#1686c7]"><ArrowLeft size={14} /> Back</Link>
      <Card title="Report a problem">
        <form onSubmit={submit} className="space-y-4">
          <Field label="What's wrong? *"><Input autoFocus value={v.title} onChange={set("title")} placeholder="Short summary, e.g. Can't connect to the VPN" /></Field>
          <Field label="Tell us more *"><Textarea rows={6} value={v.description} onChange={set("description")} placeholder="What were you doing, what did you expect, and what happened instead?" /></Field>
          <Field label="Service (optional)" hint="Choose the service affected by this problem, if known.">
            <Select value={v.service_id} onChange={set("service_id")}>
              <option value="">Not specified</option>
              {(services.data ?? []).map((service) => <option key={service.service_id} value={service.service_id}>{service.name}</option>)}
            </Select>
          </Field>
          <Field label="How urgent is it?" hint="Urgent means you or your team can't work at all.">
            <Select value={v.priority} onChange={set("priority")}>
              <option value="low">Low - can wait</option><option value="normal">Normal</option>
              <option value="high">High - blocking my work</option><option value="urgent">Urgent - nobody can work</option>
            </Select>
          </Field>
          <ErrorNote>{act.error}</ErrorNote>
          <div className="flex justify-end gap-2">
            <Button onClick={() => navigate(-1)}>Cancel</Button>
            <Button type="submit" tone="primary" busy={act.busy} disabled={!v.title.trim() || !v.description.trim()}>Submit</Button>
          </div>
        </form>
      </Card>
    </Page>
  );
}
