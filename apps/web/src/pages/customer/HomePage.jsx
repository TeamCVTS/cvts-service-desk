import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Plus } from "lucide-react";
import { api } from "../../lib/api";
import { useAsync } from "../../lib/useAsync";
import { useAuth } from "../../state/useAuth";
import { requestRef, ticketRef, timeAgo } from "../../lib/format";
import { Button, Card, ErrorNote, Page, PageHeader, RequestStatus, Spinner, TicketStatus } from "../../components/ui";

export default function HomePage() {
  const { me } = useAuth();
  const navigate = useNavigate();
  const cat = useAsync(() => api.listCatalogue(), []);
  const tickets = useAsync(() => api.listTickets({ limit: 5 }), []);
  const reqs = useAsync(() => api.listRequests({ limit: 5 }), []);

  return (
    <>
      <PageHeader title={`Hi ${(me?.full_name ?? "").split(" ")[0] || "there"}, how can we help?`}
        subtitle="Report a problem or ask for something from the service catalogue."
        actions={<Button tone="primary" onClick={() => navigate("/portal/tickets/new")}><Plus size={15} /> Report a problem</Button>} />
      <Page>
        {!me?.contact && <ErrorNote>Your account isn't linked to a customer contact yet, so you can't raise anything. Please contact the service desk.</ErrorNote>}

        <section>
          <h3 className="mb-2 text-sm font-semibold text-[#26384a]">Request something</h3>
          <ErrorNote onRetry={cat.reload}>{cat.error}</ErrorNote>
          {cat.loading && !cat.data ? <Spinner /> : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {(cat.data ?? []).map((i) => (
                <Link key={i.item_id} to={`/portal/requests/new/${i.item_id}`}
                  className="group rounded-xl border border-[#e5ebef] bg-white p-4 shadow-sm transition hover:border-[#1686c7] hover:shadow">
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="text-sm font-semibold text-[#26384a]">{i.name}</h4>
                    <ArrowRight size={14} className="mt-0.5 text-slate-300 transition group-hover:text-[#1686c7]" />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">{i.blurb}</p>
                  <p className={`mt-3 text-[11px] font-semibold ${i.needs_approval ? "text-amber-700" : "text-emerald-700"}`}>{i.needs_approval ? "Needs approval" : "No approval needed"}</p>
                </Link>
              ))}
            </div>
          )}
        </section>

        <div className="grid gap-4 md:grid-cols-2">
          <Card title="Your latest tickets" actions={<Link to="/portal/tickets" className="text-xs font-semibold text-[#1686c7]">See all</Link>}>
            {(tickets.data ?? []).length === 0 ? <p className="text-sm text-slate-400">Nothing reported yet.</p> : (
              <ul className="divide-y divide-[#f0f3f6]">
                {tickets.data.slice(0, 5).map((t) => (
                  <li key={t.ticket_id}><Link to={`/portal/tickets/${t.ticket_id}`} className="flex items-center justify-between gap-3 py-2.5 hover:text-[#1686c7]">
                    <span className="min-w-0"><span className="block truncate text-sm font-medium text-[#26384a]">{t.title}</span><span className="text-xs text-slate-400">{ticketRef(t)} - {timeAgo(t.created_at)}</span></span>
                    <TicketStatus status={t.status} /></Link></li>
                ))}
              </ul>
            )}
          </Card>
          <Card title="Your latest requests" actions={<Link to="/portal/requests" className="text-xs font-semibold text-[#1686c7]">See all</Link>}>
            {(reqs.data ?? []).length === 0 ? <p className="text-sm text-slate-400">No requests yet.</p> : (
              <ul className="divide-y divide-[#f0f3f6]">
                {reqs.data.slice(0, 5).map((r) => (
                  <li key={r.request_id}><Link to={`/portal/requests/${r.request_id}`} className="flex items-center justify-between gap-3 py-2.5 hover:text-[#1686c7]">
                    <span className="min-w-0"><span className="block truncate text-sm font-medium text-[#26384a]">{r.title}</span><span className="text-xs text-slate-400">{requestRef(r)} - {timeAgo(r.created_at)}</span></span>
                    <RequestStatus status={r.status} /></Link></li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </Page>
    </>
  );
}
