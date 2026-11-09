import { useState } from "react";
import { api } from "../../lib/api";
import { useAsync } from "../../lib/useAsync";
import { formatDateTime, humanize } from "../../lib/format";
import { ErrorNote, Page, PageHeader, Select, Spinner, Table } from "../../components/ui";

const TYPES = ["", "ticket", "service_request", "user", "customer_organisation", "customer_contact", "resolver_group", "catalogue_item", "sla_policy"];

function summary(e) {
  const a = e.after_data ?? {};
  const bits = Object.entries(a).filter(([, v]) => v !== null && v !== undefined && typeof v !== "object").slice(0, 3).map(([k, v]) => `${humanize(k)}: ${v}`);
  return bits.join(" - ") || "-";
}

export default function AuditPage() {
  const [type, setType] = useState("");
  const { data, loading, error, reload } = useAsync(() => api.listAudit({ entity_type: type, limit: 200 }), [type]);
  const cols = [
    { key: "when", label: "When", render: (e) => <span className="whitespace-nowrap text-xs text-slate-500">{formatDateTime(e.occurred_at)}</span> },
    { key: "who", label: "Who", render: (e) => e.actor_name ?? <span className="text-slate-400">System</span> },
    { key: "what", label: "Action", render: (e) => <span className="font-medium text-[#26384a]">{humanize(e.entity_type)} - {humanize(e.action)}</span> },
    { key: "detail", label: "Detail", render: (e) => <span className="text-xs text-slate-500">{summary(e)}</span> },
  ];
  return (
    <>
      <PageHeader title="Audit log" subtitle="A permanent record of changes. Entries can't be edited or removed." />
      <Page>
        <Select className="!w-56" value={type} onChange={(e) => setType(e.target.value)}>
          {TYPES.map((t) => <option key={t} value={t}>{t ? humanize(t) : "All activity"}</option>)}
        </Select>
        <ErrorNote onRetry={reload}>{error}</ErrorNote>
        {loading && !data ? <Spinner /> : <Table columns={cols} rows={(data ?? []).map((e) => ({ ...e, id: e.audit_id }))} />}
      </Page>
    </>
  );
}
