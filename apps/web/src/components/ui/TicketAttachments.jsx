import { useEffect, useState } from "react";
import { FileText, Paperclip, Upload } from "lucide-react";
import { api } from "../../lib/api";

function formatSize(bytes) {
  if (!Number.isFinite(bytes)) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function TicketAttachments({ ticketId }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  async function reload() {
    setLoading(true);
    try {
      setItems(await api.listAttachments(ticketId));
      setError("");
    } catch (e) {
      setError(e.message || "Could not load attachments");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { reload(); }, [ticketId]);

  async function upload(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      await api.uploadAttachment(ticketId, file);
      await reload();
    } catch (e) {
      setError(e.message || "Upload failed");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  return (
    <section className="rounded-xl border border-[#e5ebef] bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-[#26384a]"><Paperclip size={15} /> Attachments</h3>
        <label className={`inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 ${uploading ? "pointer-events-none opacity-50" : ""}`}>
          <Upload size={13} /> {uploading ? "Uploading…" : "Add file"}
          <input type="file" className="hidden" disabled={uploading} onChange={upload} accept=".pdf,.png,.jpg,.jpeg,.doc,.docx,.xlsx,.txt,.csv,.zip" />
        </label>
      </div>
      <p className="mt-1 text-[11px] text-slate-400">PDF, images, Office documents, text, CSV or ZIP. Maximum 10 MB.</p>
      {error && <p className="mt-2 rounded bg-rose-50 px-2.5 py-2 text-xs text-rose-700">{error}</p>}
      {loading ? <p className="mt-3 text-xs text-slate-400">Loading attachments…</p> : items.length === 0 ? <p className="mt-3 text-xs text-slate-400">No files attached.</p> : (
        <ul className="mt-3 divide-y divide-slate-100">
          {items.map((item) => (
            <li key={item.attachment_id} className="flex items-center justify-between gap-3 py-2 first:pt-0 last:pb-0">
              <div className="flex min-w-0 items-center gap-2">
                <FileText size={15} className="shrink-0 text-slate-400" />
                <div className="min-w-0">
                  <p className="truncate text-xs font-medium text-slate-700">{item.file_name}</p>
                  <p className="text-[10px] text-slate-400">{formatSize(item.size_bytes)}</p>
                </div>
              </div>
              {item.download_url && <a href={item.download_url} target="_blank" rel="noreferrer" className="shrink-0 text-xs font-semibold text-[#1686c7] hover:underline">Download</a>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
