import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Check, Send, Trash2, X } from "lucide-react";
import { api } from "../../lib/api";
import { useAuth } from "../../state/useAuth";

const STATUS_LABEL = {
  draft: "Draft",
  in_review: "In review",
  published: "Published",
  retired: "Retired",
};

export default function KnowledgeEditorPage() {
  const { articleId } = useParams();
  const navigate = useNavigate();
  const { isAgent, hasRole } = useAuth();
  const isNew = articleId === "new";
  const canPublish = hasRole("tenant_admin") || hasRole("platform_admin");

  const [article, setArticle] = useState(null);
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [category, setCategory] = useState("");
  const [audience, setAudience] = useState("everyone");
  const [reviewDue, setReviewDue] = useState("");
  const [body, setBody] = useState("");
  const [loading, setLoading] = useState(!isNew);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (isNew) return;
    setLoading(true);
    api
      .getArticle(articleId)
      .then((a) => {
        setArticle(a);
        setTitle(a.title);
        setSummary(a.summary ?? "");
        setCategory(a.category ?? "");
        setAudience(a.audience === "internal" ? "internal" : "everyone");
        setReviewDue(a.review_due ?? "");
        setBody(a.body ?? "");
      })
      .catch((e) => setError(e.message ?? "Failed to load article"))
      .finally(() => setLoading(false));
  }, [articleId, isNew]);

  const isDraft = isNew || article?.status === "draft";
  const isInReview = article?.status === "in_review";
  const isPublished = article?.status === "published";
  const isRetired = article?.status === "retired";
  const canEdit = isDraft || isInReview;

  async function saveDraft(e) {
    if (e) e.preventDefault();
    if (!title.trim() || !body.trim()) {
      setError("Title and body are required");
      return;
    }
    setBusy(true);
    setError("");
    try {
      if (isNew) {
        const created = await api.createArticle({
          title: title.trim(),
          summary: summary.trim() || undefined,
          category: category.trim() || undefined,
          audience,
          review_due: reviewDue || undefined,
          body: body.trim(),
        });
        navigate(`/admin/knowledge/${created.article_id}`, { replace: true });
      } else {
        await api.updateArticle(article.article_id, {
          title: title.trim(),
          summary: summary.trim(),
          category: category.trim(),
          audience,
          review_due: reviewDue || undefined,
          body: body.trim(),
        });
        // Reload
        const reloaded = await api.getArticle(article.article_id);
        setArticle(reloaded);
        setBody(reloaded.body ?? "");
      }
    } catch (err) {
      setError(err.message ?? "Save failed");
    } finally {
      setBusy(false);
    }
  }

  async function submitForReview() {
    if (!article) return;
    setBusy(true);
    setError("");
    try {
      await saveDraft();
      const updated = await api.submitArticleForReview(article.article_id);
      setArticle(updated);
    } catch (err) {
      setError(err.message ?? "Submit failed");
    } finally {
      setBusy(false);
    }
  }

  async function publish() {
    if (!article) return;
    setBusy(true);
    setError("");
    try {
      const updated = await api.publishArticle(article.article_id);
      setArticle(updated);
    } catch (err) {
      setError(err.message ?? "Publish failed");
    } finally {
      setBusy(false);
    }
  }

  async function reject() {
    if (!article) return;
    setBusy(true);
    setError("");
    try {
      const updated = await api.rejectArticle(article.article_id);
      setArticle(updated);
    } catch (err) {
      setError(err.message ?? "Reject failed");
    } finally {
      setBusy(false);
    }
  }

  async function retire() {
    if (!article) return;
    if (!window.confirm("Retire this article? It will no longer be visible in the portal.")) return;
    setBusy(true);
    setError("");
    try {
      const updated = await api.retireArticle(article.article_id);
      setArticle(updated);
    } catch (err) {
      setError(err.message ?? "Retire failed");
    } finally {
      setBusy(false);
    }
  }

  if (!isAgent) {
    return (
      <main className="p-8">
        <p className="text-sm text-rose-700">Agents only</p>
      </main>
    );
  }

  if (loading) {
    return <main className="p-8 text-sm text-slate-500">Loading…</main>;
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-3xl">
        <button
          type="button"
          onClick={() => navigate("/admin/knowledge")}
          className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#1686c7] hover:underline"
        >
          <ArrowLeft size={14} /> Back to knowledge base
        </button>

        {error && (
          <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <form onSubmit={saveDraft} className="rounded-lg border border-[#e2eaf0] bg-white p-5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
                {isNew ? "New article" : `Editing · v${article?.current_version ?? 1}`}
              </p>
              <h1 className="mt-1 text-lg font-semibold text-[#344554]">
                {isNew ? "Create knowledge article" : title || "Untitled"}
              </h1>
            </div>
            {!isNew && article && (
              <span
                className={`rounded border px-2 py-0.5 text-[10px] font-semibold ${
                  article.status === "published"
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                    : article.status === "in_review"
                    ? "bg-amber-50 text-amber-700 border-amber-200"
                    : "bg-slate-100 text-slate-600 border-slate-200"
                }`}
              >
                {STATUS_LABEL[article.status]}
              </span>
            )}
          </div>

          <div className="mt-5 space-y-4">
            <label className="block text-xs font-semibold text-slate-600">
              Title <span className="text-rose-600">*</span>
              <input
                required
                autoFocus
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                disabled={!canEdit}
                className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] disabled:bg-slate-50"
              />
            </label>

            <label className="block text-xs font-semibold text-slate-600">
              Summary
              <input
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                disabled={!canEdit}
                placeholder="One-line description shown in search results"
                className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] disabled:bg-slate-50"
              />
            </label>

            <div className="grid grid-cols-2 gap-3">
              <label className="block text-xs font-semibold text-slate-600">
                Category
                <input
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  disabled={!canEdit}
                  placeholder="e.g. Network"
                  className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] disabled:bg-slate-50"
                />
              </label>
              <label className="block text-xs font-semibold text-slate-600">
                Audience
                <select
                  value={audience}
                  onChange={(e) => setAudience(e.target.value)}
                  disabled={!canEdit}
                  className="mt-1.5 h-10 w-full rounded border border-slate-300 px-2 text-sm font-normal outline-none disabled:bg-slate-50"
                >
                  <option value="everyone">Everyone</option>
                  <option value="internal">Internal only</option>
                </select>
              </label>
            </div>

            <label className="block text-xs font-semibold text-slate-600">
              Review due
              <input
                type="date"
                value={reviewDue}
                onChange={(e) => setReviewDue(e.target.value)}
                disabled={!canEdit}
                className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] disabled:bg-slate-50"
              />
            </label>

            <label className="block text-xs font-semibold text-slate-600">
              Body <span className="text-rose-600">*</span>
              <textarea
                required
                rows={14}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                disabled={!canEdit}
                placeholder="Full article content. Use plain text or simple markdown-style formatting."
                className="mt-1.5 w-full rounded border border-slate-300 px-3 py-2 font-mono text-xs leading-6 outline-none focus:border-[#1686c7] disabled:bg-slate-50"
              />
            </label>
          </div>

          {canEdit && (
            <div className="mt-5 flex flex-wrap justify-end gap-2 border-t border-slate-100 pt-4">
              <button
                type="button"
                onClick={() => navigate("/admin/knowledge")}
                className="h-9 rounded border border-slate-200 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={busy}
                className="inline-flex h-9 items-center gap-1.5 rounded border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
              >
                <Check size={13} />
                {isNew ? "Save draft" : "Save changes"}
              </button>
              {isDraft && !isNew && (
                <button
                  type="button"
                  onClick={submitForReview}
                  disabled={busy}
                  className="inline-flex h-9 items-center gap-1.5 rounded bg-[#087df0] px-3 text-xs font-semibold text-white hover:bg-[#086fd3] disabled:opacity-60"
                >
                  <Send size={13} />
                  Submit for review
                </button>
              )}
            </div>
          )}

          {isInReview && canPublish && (
            <div className="mt-5 flex justify-end gap-2 border-t border-amber-200 pt-4">
              <span className="mr-auto text-[11px] text-amber-800">
                Awaiting your review — approve to publish, or reject to send back to draft.
              </span>
              <button
                type="button"
                onClick={reject}
                disabled={busy}
                className="inline-flex h-9 items-center gap-1.5 rounded border border-rose-300 bg-white px-3 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-60"
              >
                <X size={13} />
                Reject
              </button>
              <button
                type="button"
                onClick={publish}
                disabled={busy}
                className="inline-flex h-9 items-center gap-1.5 rounded bg-emerald-600 px-3 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
              >
                <Check size={13} />
                Publish
              </button>
            </div>
          )}

          {isInReview && !canPublish && (
            <p className="mt-4 text-[11px] text-amber-700">
              Awaiting review by a tenant administrator.
            </p>
          )}

          {isPublished && canPublish && (
            <div className="mt-5 flex justify-end border-t border-slate-100 pt-4">
              <button
                type="button"
                onClick={retire}
                disabled={busy}
                className="inline-flex h-9 items-center gap-1.5 rounded border border-rose-300 bg-white px-3 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-60"
              >
                <Trash2 size={13} />
                Retire article
              </button>
            </div>
          )}

          {isRetired && (
            <p className="mt-4 text-[11px] text-slate-500">
              This article is retired. It is no longer visible in the portal.
            </p>
          )}
        </form>
      </div>
    </main>
  );
}