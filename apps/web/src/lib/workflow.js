// Labels and colours for ticket and service-request statuses.
// The rules themselves (what may move where, and who may do it) live on the
// server; the UI only shows the `allowed_next` list the API returns.

export const TICKET_STATUS_LABEL = {
  new: "New", triage: "Triage", in_progress: "In progress",
  waiting_on_requester: "Waiting on requester", waiting_on_third_party: "Waiting on third party",
  resolved: "Resolved", closed: "Closed", cancelled: "Cancelled",
};
export const TICKET_STATUS_STYLE = {
  new: "bg-sky-50 text-sky-700 border-sky-200",
  triage: "bg-violet-50 text-violet-700 border-violet-200",
  in_progress: "bg-amber-50 text-amber-700 border-amber-200",
  waiting_on_requester: "bg-orange-50 text-orange-700 border-orange-200",
  waiting_on_third_party: "bg-orange-50 text-orange-700 border-orange-200",
  resolved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  closed: "bg-slate-100 text-slate-600 border-slate-200",
  cancelled: "bg-slate-100 text-slate-500 border-slate-200",
};
export const TICKET_OPEN = ["new", "triage", "in_progress", "waiting_on_requester", "waiting_on_third_party"];
export const REASON_REQUIRED = ["waiting_on_requester", "waiting_on_third_party", "cancelled"];

export const PRIORITIES = ["low", "normal", "high", "urgent"];
export const PRIORITY_DOT = { urgent: "bg-red-500", high: "bg-orange-500", normal: "bg-emerald-500", low: "bg-slate-400" };
export const LEVELS = ["low", "medium", "high"];

export const SR_STATUS_LABEL = {
  submitted: "Submitted", pending_approval: "Pending approval", approved: "Approved",
  in_fulfilment: "In fulfilment", fulfilled: "Fulfilled", closed: "Closed",
  rejected: "Rejected", cancelled: "Cancelled",
};
export const SR_STATUS_STYLE = {
  submitted: "bg-amber-50 text-amber-700 border-amber-200",
  pending_approval: "bg-violet-50 text-violet-700 border-violet-200",
  approved: "bg-teal-50 text-teal-700 border-teal-200",
  in_fulfilment: "bg-sky-50 text-sky-700 border-sky-200",
  fulfilled: "bg-emerald-50 text-emerald-700 border-emerald-200",
  closed: "bg-slate-100 text-slate-600 border-slate-200",
  rejected: "bg-rose-50 text-rose-700 border-rose-200",
  cancelled: "bg-slate-100 text-slate-500 border-slate-200",
};
export const SR_STEPS = ["submitted", "pending_approval", "approved", "in_fulfilment", "fulfilled", "closed"];
export const SR_OPEN = ["submitted", "pending_approval", "approved", "in_fulfilment", "fulfilled"];

// Button text for each service-request move.
export const SR_ACTION = {
  pending_approval: { label: "Send for approval", tone: "primary" },
  in_fulfilment: { label: "Start fulfilment", tone: "primary" },
  fulfilled: { label: "Mark fulfilled", tone: "primary" },
  closed: { label: "Close request", tone: "primary" },
  cancelled: { label: "Cancel request", tone: "danger" },
};
export const TICKET_ACTION = {
  triage: "Start triage", in_progress: "Start / resume work", waiting_on_requester: "Wait on requester",
  waiting_on_third_party: "Wait on third party", resolved: "Resolve", closed: "Close", cancelled: "Cancel ticket",
};

// ---- Ticket board: columns + transition rules -----------------------------
export const TICKET_COLUMNS = [
  { key: "triage",      label: "Triage",      statuses: ["new", "triage"] },
  { key: "in_progress", label: "In Progress", statuses: ["in_progress"] },
  { key: "waiting",     label: "Waiting",     statuses: ["waiting_on_requester", "waiting_on_third_party"] },
  { key: "resolved",    label: "Resolved",    statuses: ["resolved"] },
  { key: "closed",      label: "Closed",      statuses: ["closed", "cancelled"] },
];

export function resolveDropStatus(columnKey, fromStatus) {
  switch (columnKey) {
    case "triage":      return "triage";
    case "in_progress": return "in_progress";
    case "waiting":     return null;
    case "resolved":    return "resolved";
    case "closed":      return fromStatus === "cancelled" ? "cancelled" : "closed";
    default:            return null;
  }
}

const TICKET_TRANSITIONS = {
  new:                    ["triage", "in_progress", "waiting_on_requester", "waiting_on_third_party", "cancelled"],
  triage:                 ["in_progress", "waiting_on_requester", "waiting_on_third_party", "cancelled"],
  in_progress:            ["waiting_on_requester", "waiting_on_third_party", "resolved", "cancelled"],
  waiting_on_requester:   ["in_progress", "resolved", "cancelled"],
  waiting_on_third_party: ["in_progress", "resolved", "cancelled"],
  resolved:               ["closed", "in_progress"],
  closed:                 ["in_progress"],
  cancelled:              [],
};

export function isTransitionAllowed(from, to) {
  if (from === to) return true;
  return (TICKET_TRANSITIONS[from] ?? []).includes(to);
}
