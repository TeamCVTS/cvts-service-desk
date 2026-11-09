import { Search } from "lucide-react";
import { Input, Select } from ".";
import { PRIORITIES, TICKET_STATUS_LABEL } from "../../lib/workflow";

export default function TicketFilters({ f, set, groups, customers }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="relative min-w-[200px] flex-1">
        <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <Input className="pl-8" placeholder="Search title, requester or reference" value={f.q} onChange={(e) => set({ ...f, q: e.target.value })} />
      </div>
      <Select className="!w-auto" value={f.status} onChange={(e) => set({ ...f, status: e.target.value })}>
        <option value="open">Open tickets</option>
        <option value="">All statuses</option>
        {Object.entries(TICKET_STATUS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </Select>
      <Select className="!w-auto" value={f.assignment} onChange={(e) => set({ ...f, assignment: e.target.value })}>
        <option value="">Anyone</option>
        <option value="mine">Assigned to me</option>
        <option value="unassigned">Unassigned</option>
      </Select>
      <Select className="!w-auto" value={f.priority} onChange={(e) => set({ ...f, priority: e.target.value })}>
        <option value="">Any priority</option>
        {PRIORITIES.map((p) => <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)}</option>)}
      </Select>
      <Select className="!w-auto" value={f.group_id} onChange={(e) => set({ ...f, group_id: e.target.value })}>
        <option value="">Any group</option>
        {(groups ?? []).map((g) => <option key={g.group_id} value={g.group_id}>{g.name}</option>)}
      </Select>
      <Select className="!w-auto" value={f.customer_id} onChange={(e) => set({ ...f, customer_id: e.target.value })}>
        <option value="">Any customer</option>
        {(customers ?? []).map((c) => <option key={c.customer_id} value={c.customer_id}>{c.name}</option>)}
      </Select>
    </div>
  );
}
