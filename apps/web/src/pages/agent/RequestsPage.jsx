import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../lib/api";
import { useAsync } from "../../lib/useAsync";
import { requestRef, timeAgo } from "../../lib/format";
import { SR_OPEN, SR_STATUS_LABEL } from "../../lib/workflow";
import { Empty, ErrorNote, Input, Page, PageHeader, PriorityTag, RequestStatus, Select, Spinner, Table } from "../../components/ui";

export default function RequestsPage() {
  const navigate = useNavigate();
  const [status, setStatus] = useState("open");
  const [mine, setMine] = useState(false);
  const [q, setQ] = useState("");
  const { data, loading, error, reload } = useAsync(() => api.listRequests({ open_only: status === "open", status: status !== "open" ? status : "", mine }), [status, mine]);

  const rows = (data ?? []).filter((r) => !q.trim() || `${requestRef(r)} ${r.title} ${r.requester_name}`.toLowerCase().includes(q.trim().toLowerCase()));
  const cols = [
    { key: "ref", label: "Ref", render: (r) => <span className="font-semibold text-[#1686c7]">{requestRef(r)}</span> },
    { key: "title", label: "Request", render: (r) => (
      <div className="max-w-[320px]"><p className="truncate font-medium text-[#26384a]">{r.title}</p><p className="truncate text-xs text-slate-400">{r.requester_name}{r.customer_name ? ` - ${r.customer_name}` : ""}</p></div>) },
    { key: "status", label: "Status", render: (r) => <RequestStatus status={r.status} /> },
    { key: "appr", label: "Approval", render: (r) => !r.needs_approval ? <span className="text-xs text-slate-400">Not needed</span>
      : r.status === "pending_approval" ? <span className="text-xs font-semibold text-violet-700">Awaiting approval</span>
      : r.approval ? <span className={`text-xs font-semibold ${r.approval.decision === "approved" ? "text-emerald-700" : "text-rose-600"}`}>{r.approval.decision === "approved" ? "Approved" : "Rejected"}</span>
      : <span className="text-xs text-slate-400">Not yet sent</span> },
    { key: "priority", label: "Priority", render: (r) => <PriorityTag priority={r.priority} /> },
    { key: "assignee", label: "Assignee", render: (r) => r.assignee_name ?? <span className="text-slate-400">Unassigned</span> },
    { key: "age", label: "Submitted", render: (r) => <span className="text-xs text-slate-500">{timeAgo(r.created_at)}</span> },
  ];
  return (
    <>
      <PageHeader title="Service requests" subtitle="Catalogue requests from customers: approval, then fulfilment." />
      <Page>
        <div className="flex flex-wrap items-center gap-2">
          <Input className="!w-64" placeholder="Search" value={q} onChange={(e) => setQ(e.target.value)} />
          <Select className="!w-auto" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="open">Open requests</option>
            <option value="">All</option>
            {Object.entries(SR_STATUS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
          <label className="flex items-center gap-1.5 text-sm text-slate-600"><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} className="accent-[#1686c7]" /> Assigned to me</label>
        </div>
        <ErrorNote onRetry={reload}>{error}</ErrorNote>
        {loading && !data ? <Spinner /> : <Table columns={cols} rows={rows.map((r) => ({ ...r, id: r.request_id }))}
          onRowClick={(r) => navigate(`/agent/requests/${r.request_id}`)} empty={<Empty title="No requests match" />} />}
      </Page>
    </>
  );
}
