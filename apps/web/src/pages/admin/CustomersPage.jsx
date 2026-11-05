import { useEffect, useMemo, useState } from "react";
import { Plus, Search, X } from "lucide-react";
import { api, ApiError } from "../../lib/api";
import { formatDate } from "../../lib/format";

export default function CustomersPage() {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [createOpen, setCreateOpen] = useState(false);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return customers;
    return customers.filter((c) =>
      [c.code, c.name, c.status, c.notes ?? ""]
        .join(" ")
        .toLowerCase()
        .includes(q),
    );
  }, [customers, query]);

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const data = await api.listCustomers();
      setCustomers(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleToggle(customer) {
    const next = customer.status === "active" ? "inactive" : "active";
    const prev = customers;
    setCustomers((cs) =>
      cs.map((c) =>
        c.customer_id === customer.customer_id ? { ...c, status: next } : c,
      ),
    );
    try {
      await api.updateCustomerStatus(customer.customer_id, next);
    } catch (err) {
      setCustomers(prev);
      setError(err instanceof ApiError ? err.message : "Update failed");
    }
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-6xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              Tenant configuration
            </p>
            <h1 className="mt-1 text-xl font-semibold text-[#344554]">
              Customer organisations
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Companies or internal departments supported by this tenant.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="inline-flex h-9 items-center gap-2 rounded-lg bg-gradient-to-r from-[#087ec4] to-[#1268d5] px-3.5 text-xs font-semibold text-white shadow-[0_5px_14px_rgba(18,104,213,0.17)] transition hover:-translate-y-px"
          >
            <Plus size={14} />
            Add customer
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="mt-5 overflow-hidden rounded-md border border-[#dce5ec] bg-white">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e8edf1] px-4 py-2.5">
            <h2 className="text-sm font-semibold text-[#3f4f5c]">
              {loading ? "Loading…" : `${visible.length} customer${visible.length === 1 ? "" : "s"}`}
            </h2>
            <label className="flex h-8 items-center gap-2 rounded border border-[#dce5ec] px-2.5">
              <Search size={13} className="text-slate-400" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search…"
                className="w-40 bg-transparent text-[11px] outline-none placeholder:text-slate-400 sm:w-52"
              />
            </label>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] border-collapse text-left">
              <thead className="bg-[#f7f9fa]">
                <tr>
                  {["Code", "Name", "Status", "Created", ""].map((h) => (
                    <th
                      key={h}
                      className="border-b border-[#e8edf1] px-4 py-3 text-[10px] font-bold uppercase tracking-wide text-slate-500"
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {visible.map((c) => (
                  <tr
                    key={c.customer_id}
                    className="border-b border-[#edf1f4] last:border-0 hover:bg-[#fbfcfd]"
                  >
                    <td className="px-4 py-3 text-xs font-semibold text-[#1686c7]">
                      {c.code}
                    </td>
                    <td className="px-4 py-3 text-xs text-[#52616e]">{c.name}</td>
                    <td className="px-4 py-3 text-xs">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          c.status === "active"
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {c.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {formatDate(c.created_at)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleToggle(c)}
                        className="rounded-full px-2.5 py-1 text-[10px] font-semibold text-[#1686c7] hover:bg-blue-50"
                      >
                        {c.status === "active" ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
                {!loading && visible.length === 0 && (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-4 py-10 text-center text-xs text-slate-500"
                    >
                      No customers match your search.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {createOpen && (
        <CreateCustomerModal
          onClose={() => setCreateOpen(false)}
          onCreated={(customer) => {
            setCustomers((cs) => [customer, ...cs]);
            setCreateOpen(false);
          }}
        />
      )}
    </main>
  );
}

function CreateCustomerModal({ onClose, onCreated }) {
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const created = await api.createCustomer({
        code: code.trim(),
        name: name.trim(),
        notes: notes.trim() || undefined,
      });
      onCreated(created);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Create failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4"
    >
      <form
        onSubmit={submit}
        role="dialog"
        aria-modal="true"
        className="w-full max-w-md rounded-lg border border-slate-200 bg-white shadow-2xl"
      >
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-wide text-[#1686c7]">
              Tenant administration
            </p>
            <h2 className="mt-1 text-base font-semibold text-[#394754]">
              Add customer
            </h2>
          </div>
          <button
            type="button"
            aria-label="Close"
            onClick={onClose}
            className="rounded p-1.5 text-slate-400 hover:bg-slate-100"
          >
            <X size={17} />
          </button>
        </div>
        <div className="space-y-3 p-5">
          {error && (
            <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}
          <label className="block text-xs font-semibold text-slate-600">
            Customer code
            <input
              required
              autoFocus
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="e.g. ACM-001"
              className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-600">
            Name
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Acme Corporation"
              className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-600">
            Notes <span className="font-normal text-slate-400">(optional)</span>
            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="mt-1.5 w-full rounded border border-slate-300 px-3 py-2 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
            />
          </label>
        </div>
        <div className="flex justify-end gap-2 border-t border-slate-100 px-5 py-3">
          <button
            type="button"
            onClick={onClose}
            className="h-9 rounded border border-slate-200 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex h-9 items-center gap-1.5 rounded bg-[#087df0] px-3 text-xs font-semibold text-white hover:bg-[#086fd3] disabled:opacity-60"
          >
            <Plus size={13} />
            {submitting ? "Saving…" : "Save customer"}
          </button>
        </div>
      </form>
    </div>
  );
}