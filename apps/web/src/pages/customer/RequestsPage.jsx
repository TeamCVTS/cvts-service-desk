import { useNavigate } from "react-router-dom";
import { api } from "../../lib/api";
import { useAsync } from "../../lib/useAsync";
import { requestRef, timeAgo } from "../../lib/format";
import { Empty, ErrorNote, Page, PageHeader, RequestStatus, Spinner, Table } from "../../components/ui";

export default function RequestsPage() {
  const navigate = useNavigate();
  const { data, loading, error, reload } = useAsync(() => api.listRequests(), []);
  const cols = [
    { key: "ref", label: "Ref", render: (r) => <span className="font-semibold text-[#1686c7]">{requestRef(r)}</span> },
    { key: "title", label: "Request", render: (r) => <span className="font-medium text-[#26384a]">{r.title}</span> },
    { key: "status", label: "Status", render: (r) => <RequestStatus status={r.status} /> },
    { key: "appr", label: "Approval", render: (r) => !r.needs_approval ? <span className="text-xs text-slate-400">Not needed</span>
      : r.approval ? <span className={`text-xs font-semibold ${r.approval.decision === "approved" ? "text-emerald-700" : "text-rose-600"}`}>{r.approval.decision === "approved" ? "Approved" : "Rejected"}</span>
      : ["cancelled"].includes(r.status) ? <span className="text-xs text-slate-400">-</span> : <span className="text-xs font-semibold text-amber-700">Awaiting approval</span> },
    { key: "age", label: "Submitted", render: (r) => <span className="text-xs text-slate-500">{timeAgo(r.created_at)}</span> },
  ];
  return (
    <>
      <PageHeader title="My requests" subtitle="Things you've asked for from the service catalogue." />
      <Page>
        <ErrorNote onRetry={reload}>{error}</ErrorNote>
        {loading && !data ? <Spinner /> : <Table columns={cols} rows={(data ?? []).map((r) => ({ ...r, id: r.request_id }))}
          onRowClick={(r) => navigate(`/portal/requests/${r.request_id}`)} empty={<Empty title="No requests yet">Pick something from the portal home page.</Empty>} />}
      </Page>
    </>
  );
}
