import { supabase } from "./supabase";

const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function authHeader(): Promise<Record<string, string>> {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (!token) {
    throw new ApiError(401, "Not authenticated");
  }
  return { Authorization: `Bearer ${token}` };
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(await authHeader()),
  };
  const res = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    let message = res.statusText;
    try {
      const json = await res.json();
      message = json.detail ?? json.message ?? message;
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, message);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

// =========================================================
// Existing types (unchanged)
// =========================================================
export interface Customer {
  customer_id: string;
  code: string;
  name: string;
  status: "active" | "inactive";
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ContactLink {
  contact_id: string;
  name: string;
  email: string;
  customer_id: string;
  customer_name: string;
  customer_code: string;
}

export interface MeResponse {
  user_id: string;
  tenant_id: string;
  email: string | null;
  roles: string[];
  contact: ContactLink | null;
}

// =========================================================
// NEW — ticket types (added above `export const api`)
// =========================================================
export interface Ticket {
  ticket_id: string;
  reference: number;
  type: "incident" | "service_request" | "change";
  title: string;
  description: string;
  status:
    | "new" | "triage" | "in_progress" | "waiting_on_requester"
    | "waiting_on_third_party" | "resolved" | "closed" | "cancelled";
  priority: "low" | "normal" | "high" | "urgent";
  channel: string;
  customer_id: string | null;
  requester_contact_id: string | null;
  requester_name: string | null;
  requester_email: string | null;
  requester_phone: string | null;
  assignee_user_id: string | null;
  resolution_summary: string | null;
  status_reason: string | null;
  first_response_at: string | null;
  resolved_at: string | null;
  closed_at: string | null;
  reopened_count: number;
  created_at: string;
  updated_at: string;
  response_due_at: string | null;
  resolution_due_at: string | null;
  response_result: "running" | "met" | "breached" | "excluded" | null;
  resolution_result: "running" | "met" | "breached" | "excluded" | null;
}

export interface TicketActivity {
  activity_id: string;
  kind: "system" | "public" | "internal";
  author_id: string | null;
  author_name: string | null;
  body: string | null;
  before_value: string | null;
  after_value: string | null;
  created_at: string;
}

// =========================================================
// REPLACED — expanded api object with ticket methods
// =========================================================
export const api = {
  me: () => request<MeResponse>("GET", "/me"),

  listCustomers: () => request<Customer[]>("GET", "/customers"),
  createCustomer: (payload: { code: string; name: string; notes?: string }) =>
    request<Customer>("POST", "/customers", payload),
  updateCustomerStatus: (customerId: string, status: "active" | "inactive") =>
    request<Customer>("PATCH", `/customers/${customerId}/status`, { status }),

  listTickets: (opts: { mine?: boolean; status?: string } = {}) => {
    const params = new URLSearchParams();
    if (opts.mine) params.set("mine", "true");
    if (opts.status) params.set("status", opts.status);
    const qs = params.toString();
    return request<Ticket[]>("GET", `/tickets${qs ? `?${qs}` : ""}`);
  },
  getTicket: (id: string) => request<Ticket>("GET", `/tickets/${id}`),
  createTicket: (payload: {
    title: string;
    description: string;
    type?: string;
    priority?: string;
    customer_id?: string;
    requester_contact_id?: string;
  }) => request<Ticket>("POST", "/tickets", payload),
    changeTicketStatus: (
    id: string,
    status: string,
    resolution_summary?: string,
    status_reason?: string,
  ) =>
    request<Ticket>("PATCH", `/tickets/${id}/status`, {
      status,
      resolution_summary,
      status_reason,
    }),
  assignTicket: (id: string, assignee_user_id: string | null) =>
    request<Ticket>("PATCH", `/tickets/${id}/assignee`, { assignee_user_id }),
  listActivities: (id: string) =>
    request<TicketActivity[]>("GET", `/tickets/${id}/activities`),
  addActivity: (id: string, kind: "public" | "internal", body: string) =>
    request<TicketActivity>("POST", `/tickets/${id}/activities`, {
      kind,
      body,
    }),
};