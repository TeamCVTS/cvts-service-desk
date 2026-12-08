import { useState } from "react";
import { Link } from "react-router-dom";
import { Sparkles, Loader2 } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync, useAction } from "../../lib/useAsync";
import { ticketRef } from "../../lib/format";
import { Button, Card, ErrorNote, Field, Page, PageHeader, Select, Spinner } from "../../components/ui";

export default function AssistantPage() {
  const [ticketId, setTicketId] = useState("");
  const act = useAction();
  const [result, setResult] = useState(null);

  // Load tickets for the selector (open + recent, newest first)
  const tickets = useAsync(() => api.listTickets({}), []);

  async function ask() {
    if (!ticketId) return;
    setResult(null);
    const data = await act.run(() => api.suggestTicket(ticketId));
    if (data) setResult(data);
  }

  const selected = (tickets.data ?? []).find((t) => t.ticket_id === ticketId);

  return (
    <>
      <PageHeader
        title="AI Assist"
        subtitle="Pick a ticket and ask the local model for a troubleshooting suggestion."
      />
      <Page>
        <Card>
          <Field label="Ticket" hint="Choose the ticket you want help with.">
            <Select
              value={ticketId}
              onChange={(e) => { setTicketId(e.target.value); setResult(null); }}
            >
              <option value="">Select a ticket…</option>
              {(tickets.data ?? []).map((t) => (
                <option key={t.ticket_id} value={t.ticket_id}>
                  {ticketRef(t)} · {t.title} · {t.priority}
                </option>
              ))}
            </Select>
          </Field>
          <div className="mt-3 flex items-center gap-2">
            <Button tone="primary" onClick={ask} busy={act.busy} disabled={!ticketId}>
              <Sparkles size={15} /> Get suggestion
            </Button>
            {tickets.loading && <Spinner />}
          </div>
          <ErrorNote>{act.error}</ErrorNote>
        </Card>

        {act.busy && (
          <Card>
            <div className="flex items-center gap-3 py-6">
              <Loader2 className="animate-spin text-[#1686c7]" size={22} />
              <div>
                <p className="font-medium text-[#26384a]">AI is thinking…</p>
                <p className="text-xs text-slate-500">Local model, usually 30–60 seconds.</p>
              </div>
            </div>
          </Card>
        )}

        {result && (
          <Card title="Suggestion">
            <div className="space-y-4">
              <div>
                <p className="text-xs uppercase tracking-wide text-slate-400">Summary</p>
                <p className="mt-1 text-sm text-[#26384a]">{result.summary}</p>
              </div>

              {result.likely_cause && (
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Likely cause</p>
                  <p className="mt-1 text-sm text-[#26384a]">{result.likely_cause}</p>
                </div>
              )}

              {result.steps?.length > 0 && (
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Steps</p>
                  <ol className="mt-1 list-decimal space-y-1 pl-5 text-sm text-[#26384a]">
                    {result.steps.map((s, i) => <li key={i}>{s}</li>)}
                  </ol>
                </div>
              )}

              {result.kb_articles?.length > 0 && (
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Related knowledge</p>
                  <ul className="mt-1 space-y-1 text-sm">
                    {result.kb_articles.map((k) => (
                      <li key={k.article_id}>
                        <Link className="text-[#1686c7] hover:underline" to={`/agent/knowledge/${k.article_id}`}>
                          {k.title}
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {result.similar_tickets?.length > 0 && (
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Similar resolved tickets</p>
                  <ul className="mt-1 space-y-1 text-sm">
                    {result.similar_tickets.map((t) => (
                      <li key={t.ticket_id}>
                        <Link className="text-[#1686c7] hover:underline" to={`/agent/tickets/${t.ticket_id}`}>
                          #{t.reference} · {t.title}
                        </Link>
                        {t.resolution_summary && (
                          <span className="text-slate-500"> — {t.resolution_summary}</span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {result.draft_reply && (
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Draft reply</p>
                  <p className="mt-1 whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-sm text-[#26384a]">
                    {result.draft_reply}
                  </p>
                  <div className="mt-2">
                    <Button
                      onClick={() => navigator.clipboard.writeText(result.draft_reply)}
                    >
                      Copy draft
                    </Button>
                  </div>
                </div>
              )}

              <p className="text-xs text-slate-400">
                Provider: {result.provider} · Model: {result.model}
              </p>
            </div>
          </Card>
        )}

        {!act.busy && !result && selected && (
          <p className="text-xs text-slate-400">
            Selected {ticketRef(selected)} — click <strong>Get suggestion</strong> to run the AI.
          </p>
        )}
      </Page>
    </>
  );
}