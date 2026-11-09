import { supabase } from "./supabase";

const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request(method, path, body) {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (!token) throw new ApiError(401, "Not signed in");

  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Can't reach the server. Is the API running?");
  }
  if (res.status === 401) {
    // token rejected by the API: end the session; the route guards send the user to /login
    await supabase.auth.signOut();
    throw new ApiError(401, "Your session has expired. Please sign in again.");
  }
  if (!res.ok) {
    let message = res.statusText;
    try {
      const json = await res.json();
      const d = json.detail;
      // FastAPI validation errors arrive as a list of {loc, msg}
      message = Array.isArray(d) ? d.map((e) => `${e.loc?.slice(1).join(".")}: ${e.msg}`).join("; ") : (d ?? json.message ?? message);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, message);
  }
  return res.status === 204 ? undefined : res.json();
}

const qs = (params = {}) => {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "" && v !== false) p.set(k, v === true ? "true" : v);
  });
  const s = p.toString();
  return s ? `?${s}` : "";
};

export const api = {
  me: () => request("GET", "/me"),
  dashboard: () => request("GET", "/dashboard"),
  staff: () => request("GET", "/staff"),

  // tickets
  listTickets: (params) => request("GET", `/tickets${qs(params)}`),
  getTicket: (id) => request("GET", `/tickets/${id}`),
  createTicket: (body) => request("POST", "/tickets", body),
  changeTicketStatus: (id, status, extra = {}) => request("PATCH", `/tickets/${id}/status`, { status, ...extra }),
  assignTicket: (id, assignee_user_id) => request("PATCH", `/tickets/${id}/assignee`, { assignee_user_id }),
  patchTicket: (id, body) => request("PATCH", `/tickets/${id}`, body),
  listActivities: (id) => request("GET", `/tickets/${id}/activities`),
  addActivity: (id, kind, body) => request("POST", `/tickets/${id}/activities`, { kind, body }),

  // service requests
  listRequests: (params) => request("GET", `/service-requests${qs(params)}`),
  getRequest: (id) => request("GET", `/service-requests/${id}`),
  createRequest: (body) => request("POST", "/service-requests", body),
  transitionRequest: (id, to, reason) => request("POST", `/service-requests/${id}/transition`, { to, reason }),
  decideRequest: (id, decision, reason) => request("POST", `/service-requests/${id}/decision`, { decision, reason }),
  toggleTask: (id, taskId, done) => request("PATCH", `/service-requests/${id}/tasks/${taskId}`, { done }),
  assignRequest: (id, assignee_user_id) => request("PATCH", `/service-requests/${id}/assignee`, { assignee_user_id }),
  addRequestNote: (id, kind, body) => request("POST", `/service-requests/${id}/activities`, { kind, body }),

  // catalogue
  listCatalogue: (all = false) => request("GET", `/catalogue${qs({ all })}`),
  createCatalogueItem: (body) => request("POST", "/catalogue", body),
  updateCatalogueItem: (id, body) => request("PATCH", `/catalogue/${id}`, body),

  // customers
  listCustomers: () => request("GET", "/customers"),
  createCustomer: (body) => request("POST", "/customers", body),
  updateCustomer: (id, body) => request("PATCH", `/customers/${id}`, body),
  setCustomerStatus: (id, status) => request("PATCH", `/customers/${id}/status`, { status }),
  listContacts: (customerId) => request("GET", customerId ? `/customers/${customerId}/contacts` : "/contacts"),
  createContact: (customerId, body) => request("POST", `/customers/${customerId}/contacts`, body),
  updateContact: (id, body) => request("PATCH", `/contacts/${id}`, body),

  // admin
  listUsers: () => request("GET", "/users"),
  createUser: (body) => request("POST", "/users", body),
  updateUser: (id, body) => request("PATCH", `/users/${id}`, body),
  resetPassword: (id, password) => request("POST", `/users/${id}/password`, { password }),
  listGroups: () => request("GET", "/groups"),
  createGroup: (body) => request("POST", "/groups", body),
  updateGroup: (id, body) => request("PATCH", `/groups/${id}`, body),
  setGroupMembers: (id, user_ids) => request("PUT", `/groups/${id}/members`, { user_ids }),
  listSla: () => request("GET", "/sla-policies"),
  createSla: (body) => request("POST", "/sla-policies", body),
  updateSla: (id, body) => request("PATCH", `/sla-policies/${id}`, body),
  listAudit: (params) => request("GET", `/audit${qs(params)}`),
};
