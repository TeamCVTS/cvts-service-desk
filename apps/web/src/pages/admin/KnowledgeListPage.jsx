import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BookOpen, Plus, Search } from "lucide-react";
import { api } from "../../lib/api";

const STATUS_LABEL = {
  draft: "Draft",
  in_review: "In review",
  published: "Published",
  retired: "Retired",
};

const STATUS_STYLES = {
  draft: "bg-slate-100 text-slate-600 border-slate-200",
  in_review: "bg-amber-50 text-amber-700 border-amber-200",
  published: "bg-emerald-50 text-emerald-700 border-emerald-200",
  retired: "bg-slate-100 text-slate-500 border-slate-200",
};

const AUDIENCE_LABEL = {
  everyone: "Everyone",
  internal: "Internal only",
  customer_specific: "Customer-specific",
};

export default function KnowledgeListPage() {
  const navigate = useNavigate();
  const [articles, setArticles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  useEffect(() => {
    setLoading(true);
    setError("");
    api
      .listArticles({ status: statusFilter || undefined })
      .then(setArticles)
      .catch((e) => setError(e.message ?? "Failed to load articles"))
      .finally(() => setLoading(false));
  }, [statusFilter]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return articles;
    return articles.filter((a) =>
      [a.title, a.category ?? "", a.summary ?? ""]
        .join(" ")
        .toLowerCase()
        .includes(q),
    );
  }, [articles, query]);

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-6xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              Knowledge
            </p>
            <h1 className="mt-1 text-xl font-semibold text-[#344554]">
              Knowledge base
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Draft, review, publish, and retire articles.
            </p>
          </div>
          <Link
            to="/admin/knowledge/new"
            className="inline-flex h-9 items-center gap-2 rounded-lg bg-gradient-to-r from-[#087ec4] to-[#1268d5] px-3.5 text-xs font-semibold text-white shadow-sm"
          >
            <Plus size={14} />
            New article
          </Link>
        </div>

        {error && (
          <div className="mt-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="mt-4 flex flex-wrap gap-2">
          <label className="flex h-9 min-w-[200px] flex-1 items-center gap-2 rounded border border-[#dce5ec] bg-white px-3">
            <Search size={14} className="text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search articles…"
              className="min-w-0 flex-1 bg-transparent text-xs outline-none"
            />
          </label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded border border-[#dce5ec] bg-white px-2 text-xs text-slate-600"
          >
            <option value="">All statuses</option>
            {Object.entries(STATUS_LABEL).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-4 overflow-hidden rounded-md border border-[#dce5ec] bg-white">
          <table className="w-full border-collapse text-left">
            <thead className="bg-[#f7f9fa]">
              <tr>
                {["Title", "Category", "Audience", "Status", "v", "Updated"].map(
                  (h) => (
                    <th
                      key={h}
                      className="border-b border-[#e8edf1] px-4 py-2.5 text-[10px] font-bold uppercase tracking-wide text-slate-500"
                    >
                      {h}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {loading && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-xs text-slate-500">
                    Loading…
                  </td>
                </tr>
              )}
              {!loading &&
                visible.map((a) => (
                  <tr
                    key={a.article_id}
                    onClick={() => navigate(`/admin/knowledge/${a.article_id}`)}
                    className="cursor-pointer border-b border-[#edf1f4] last:border-0 hover:bg-[#fbfcfd]"
                  >
                    <td className="px-4 py-3 text-xs font-semibold text-[#394754]">
                      <BookOpen size={13} className="mr-2 inline text-[#1686c7]" />
                      {a.title}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {a.category ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {AUDIENCE_LABEL[a.audience] ?? a.audience}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded border px-2 py-0.5 text-[10px] font-semibold ${STATUS_STYLES[a.status]}`}
                      >
                        {STATUS_LABEL[a.status]}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs tabular-nums text-slate-600">
                      {a.current_version}
                    </td>
                    <td className="px-4 py-3 text-[11px] text-slate-500">
                      {new Date(a.updated_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              {!loading && visible.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-xs text-slate-500">
                    No articles yet. Click "New article" to start.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </main>
  );
}