import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, BookOpen, Search } from "lucide-react";
import { api } from "../../lib/api";

export default function KnowledgeBrowsePage() {
  const [articles, setArticles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");

  useEffect(() => {
    api
      .listArticles({ status: "published" })
      .then(setArticles)
      .catch((e) => setError(e.message ?? "Failed to load articles"))
      .finally(() => setLoading(false));
  }, []);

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
      <div className="mx-auto max-w-5xl">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
            Self-help
          </p>
          <h1 className="mt-1 text-xl font-semibold text-[#344554]">
            Knowledge base
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Find answers to common questions before opening a ticket.
          </p>
        </div>

        <label className="mt-4 flex h-10 items-center gap-2 rounded border border-[#dce5ec] bg-white px-3">
          <Search size={14} className="text-slate-400" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search articles…"
            className="min-w-0 flex-1 bg-transparent text-xs outline-none"
          />
        </label>

        {error && (
          <div className="mt-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {loading && (
            <p className="col-span-full text-center text-xs text-slate-500">
              Loading…
            </p>
          )}
          {!loading &&
            visible.map((a) => (
              <Link
                key={a.article_id}
                to={`/portal/knowledge/${a.article_id}`}
                className="block rounded-lg border border-[#e1e9ef] bg-white p-4 transition hover:border-[#8dd4e7] hover:shadow-sm"
              >
                <div className="flex items-start gap-2">
                  <BookOpen size={15} className="mt-0.5 shrink-0 text-[#1686c7]" />
                  <div className="min-w-0 flex-1">
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-[#1686c7]">
                      {a.category ?? "General"}
                    </p>
                    <p className="mt-1 text-sm font-semibold text-[#394b5a]">
                      {a.title}
                    </p>
                    {a.summary && (
                      <p className="mt-1 text-[11px] leading-4 text-slate-500">
                        {a.summary}
                      </p>
                    )}
                  </div>
                </div>
                <div className="mt-3 flex items-center justify-end text-[11px] font-semibold text-[#1686c7]">
                  Read article <ArrowRight size={12} className="ml-1" />
                </div>
              </Link>
            ))}
          {!loading && visible.length === 0 && (
            <div className="col-span-full rounded border border-dashed border-slate-300 bg-white py-12 text-center">
              <p className="text-sm font-semibold text-slate-700">No articles found</p>
              <p className="mt-1 text-xs text-slate-500">
                {query
                  ? "Try a different search term."
                  : "Articles will appear here once they are published."}
              </p>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}