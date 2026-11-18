import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ThumbsDown, ThumbsUp } from "lucide-react";
import { api } from "../../lib/api";

export default function KnowledgeArticlePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [article, setArticle] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [voted, setVoted] = useState(false);
  const [thanks, setThanks] = useState(false);

  useEffect(() => {
    if (!id) {
      setError("Article not found");
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setError("");
    setArticle(null);

    api
      .getArticle(id)
      .then((result) => {
        if (active) setArticle(result);
      })
      .catch((e) => {
        if (active) setError(e.message ?? "Failed to load article");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [id]);

  async function vote(helpful) {
    if (voted || !article) return;
    try {
      await api.submitArticleFeedback(article.article_id, helpful);
      setVoted(true);
      setThanks(true);
    } catch (err) {
      setError(err.message ?? "Feedback failed");
    }
  }

  if (loading) {
    return <main className="p-8 text-sm text-slate-500">Loading…</main>;
  }
  if (error || !article) {
    return (
      <main className="p-8">
        <p className="text-sm text-rose-700">{error || "Article not found"}</p>
      </main>
    );
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-3xl">
        <button
          type="button"
          onClick={() => navigate("/portal/knowledge")}
          className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#1686c7] hover:underline"
        >
          <ArrowLeft size={14} /> Back to knowledge base
        </button>

        <article className="rounded-lg border border-[#e2eaf0] bg-white p-6">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-[#1686c7]">
            {article.category ?? "General"} · v{article.current_version}
          </p>
          <h1 className="mt-2 text-xl font-semibold text-[#26384a]">
            {article.title}
          </h1>
          {article.summary && (
            <p className="mt-2 text-sm text-slate-600">{article.summary}</p>
          )}
          {article.published_at && (
            <p className="mt-2 text-[11px] text-slate-400">
              Published {new Date(article.published_at).toLocaleString()}
            </p>
          )}

          <div className="mt-5 whitespace-pre-wrap border-t border-slate-100 pt-5 font-mono text-sm leading-6 text-slate-700">
            {article.body ?? "(no content)"}
          </div>
        </article>

        <section className="mt-4 rounded-lg border border-[#e2eaf0] bg-white p-4">
          <h3 className="text-sm font-semibold text-[#3f4f5c]">
            Was this article helpful?
          </h3>
          {thanks ? (
            <p className="mt-2 text-xs text-emerald-700">Thanks for the feedback.</p>
          ) : (
            <div className="mt-2 flex gap-2">
              <button
                type="button"
                onClick={() => vote(true)}
                disabled={voted}
                className="inline-flex h-8 items-center gap-1.5 rounded border border-emerald-200 bg-emerald-50 px-2.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-100 disabled:opacity-50"
              >
                <ThumbsUp size={12} /> Helpful ({article.feedback_helpful})
              </button>
              <button
                type="button"
                onClick={() => vote(false)}
                disabled={voted}
                className="inline-flex h-8 items-center gap-1.5 rounded border border-slate-200 bg-white px-2.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50"
              >
                <ThumbsDown size={12} /> Not helpful ({article.feedback_not_helpful})
              </button>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}