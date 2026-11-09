import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  Bold,
  Check,
  ChevronDown,
  Clock3,
  FileText,
  Italic,
  Link2,
  List,
  Paperclip,
  Send,
  UserRound,
} from "lucide-react";

const STATUS_OPTIONS = ["New", "Triage", "InProgress", "Resolved", "Closed"];
const IMPACT_OPTIONS = ["Low", "Medium", "High"];
const URGENCY_OPTIONS = ["Low", "Medium", "High"];
const ASSIGNEES = [
  "Jordan Davis",
  "Morgan Chen",
  "Avery Patel",
  "Riley Thompson",
  "Unassigned",
];
const GROUPS = ["Support", "Refunds", "Logistics", "Sales"];

const DEFAULT_TICKET = {
  id: "#1048",
  title: "Unable to connect to the company VPN",
  status: "Triage",
  requester: "Olivia Rhye",
  requesterEmail: "olivia.rhye@northstar.example",
  requesterRole: "Finance Operations",
  organization: "Northstar Health",
  site: "Seattle - South Lake Union",
  submittedAt: "Today at 9:14 AM",
  description:
    "I can't connect to the company VPN from my laptop this morning. I have restarted the VPN client and my computer, but the connection still times out. I need access to the finance shared drive before the end of the day.",
  group: "Support",
  agent: "Jordan Davis",
  impact: "Medium",
  urgency: "High",
  slaDueAt: new Date(
    Date.now() + 2 * 60 * 60 * 1000 + 34 * 60 * 1000,
  ).toISOString(),
  timeline: [
    {
      id: "created",
      kind: "system",
      text: "Ticket created via the CVTS Service Portal",
      time: "Today at 9:14 AM",
    },
    {
      id: "triaged",
      kind: "system",
      text: "Status changed from New to Triage",
      time: "Today at 9:22 AM",
    },
    {
      id: "public-1",
      kind: "public",
      author: "Jordan Davis",
      text: "Hi Olivia, I’m checking the VPN gateway and your account access now. I’ll update you shortly.",
      time: "Today at 9:31 AM",
    },
    {
      id: "note-1",
      kind: "note",
      author: "Jordan Davis",
      text: "Check the identity provider sign-in logs for repeated MFA challenges.",
      time: "Today at 9:36 AM",
    },
  ],
  recentTickets: [
    {
      id: "#1021",
      title: "VPN access for new finance team member",
      status: "Resolved",
    },
    {
      id: "#987",
      title: "Finance shared drive permission request",
      status: "Closed",
    },
    {
      id: "#904",
      title: "MFA prompt repeats when signing in",
      status: "Resolved",
    },
  ],
  articles: [
    {
      id: "KB-204",
      title: "Troubleshoot CVTS VPN connection and sign-in issues",
      category: "Network access",
      readTime: "4 min read",
    },
    {
      id: "KB-118",
      title: "Reset your multi-factor authentication session",
      category: "Account security",
      readTime: "3 min read",
    },
  ],
};

const selectClass =
  "h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-700 outline-none transition hover:border-slate-300 focus:border-blue-500 focus:ring-2 focus:ring-blue-100";

const statusStyles = {
  New: "bg-sky-50 text-sky-700 ring-sky-200",
  Triage: "bg-violet-50 text-violet-700 ring-violet-200",
  InProgress: "bg-blue-50 text-blue-700 ring-blue-200",
  Resolved: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  Closed: "bg-slate-100 text-slate-600 ring-slate-200",
};

function priorityFromMatrix(impact, urgency) {
  const score =
    (impact === "High" ? 3 : impact === "Medium" ? 2 : 1) *
    (urgency === "High" ? 3 : urgency === "Medium" ? 2 : 1);
  if (score >= 6) return "High";
  if (score >= 3) return "Medium";
  return "Low";
}

function formatSlaTime(milliseconds) {
  const seconds = Math.max(0, Math.floor(milliseconds / 1000));
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remainingSeconds = seconds % 60;
  const pad = (value) => String(value).padStart(2, "0");
  return days > 0
    ? `${days}d ${pad(hours)}:${pad(minutes)}:${pad(remainingSeconds)}`
    : `${pad(hours)}:${pad(minutes)}:${pad(remainingSeconds)}`;
}

function Field({ label, children }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-semibold text-slate-600">
        {label}
      </span>
      {children}
    </label>
  );
}

function Avatar({ name, className = "" }) {
  const initials = name
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
  return (
    <span
      aria-hidden="true"
      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-xs font-semibold text-indigo-700 ${className}`}
    >
      {initials}
    </span>
  );
}

function SelectField({ label, value, options, onChange }) {
  return (
    <Field label={label}>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={selectClass}
      >
        {options.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    </Field>
  );
}

export default function TicketDetail({
  ticket: ticketProp,
  actor = "Jordan Davis",
  onBack,
  onTicketChange = () => {},
  onSendReply = () => {},
}) {
  const [ticket, setTicket] = useState(() => ({
    ...DEFAULT_TICKET,
    ...ticketProp,
    timeline: ticketProp?.timeline ?? DEFAULT_TICKET.timeline,
    recentTickets: ticketProp?.recentTickets ?? DEFAULT_TICKET.recentTickets,
    articles: ticketProp?.articles ?? DEFAULT_TICKET.articles,
  }));
  const [status, setStatus] = useState(ticket.status);
  const [group, setGroup] = useState(ticket.group);
  const [agent, setAgent] = useState(ticket.agent);
  const [impact, setImpact] = useState(ticket.impact);
  const [urgency, setUrgency] = useState(ticket.urgency);
  const [replyMode, setReplyMode] = useState("public");
  const [message, setMessage] = useState("");
  const [attachments, setAttachments] = useState([]);
  const [clockNow, setClockNow] = useState(Date.now());
  const editorRef = useRef(null);
  const attachmentInputRef = useRef(null);

  useEffect(() => {
    const interval = window.setInterval(() => setClockNow(Date.now()), 1000);
    return () => window.clearInterval(interval);
  }, []);

  useEffect(() => {
    if (!ticketProp) return;
    const nextTicket = {
      ...DEFAULT_TICKET,
      ...ticketProp,
      timeline: ticketProp.timeline ?? DEFAULT_TICKET.timeline,
      recentTickets: ticketProp.recentTickets ?? DEFAULT_TICKET.recentTickets,
      articles: ticketProp.articles ?? DEFAULT_TICKET.articles,
    };
    setTicket(nextTicket);
    setStatus(nextTicket.status);
    setGroup(nextTicket.group);
    setAgent(nextTicket.agent);
    setImpact(nextTicket.impact);
    setUrgency(nextTicket.urgency);
  }, [ticketProp]);

  const priority = priorityFromMatrix(impact, urgency);
  const slaRemaining = new Date(ticket.slaDueAt).getTime() - clockNow;
  const slaExpired = slaRemaining <= 0;
  const slaCritical = slaRemaining <= 60 * 60 * 1000;

  const timeline = useMemo(
    () => [...ticket.timeline].reverse(),
    [ticket.timeline],
  );

  function updateTicket(patch) {
    const nextTicket = { ...ticket, ...patch };
    setTicket(nextTicket);
    onTicketChange(nextTicket);
  }

  function updateStatus(value) {
    const previousStatus = status;
    setStatus(value);
    updateTicket({
      status: value,
      timeline: [
        ...ticket.timeline,
        {
          id: `status-${Date.now()}`,
          kind: "system",
          text: `Status changed from ${previousStatus} to ${value}`,
          time: new Date().toLocaleString(),
        },
      ],
    });
  }

  function applyFormatting(format) {
    const editor = editorRef.current;
    if (!editor) return;
    const start = editor.selectionStart;
    const end = editor.selectionEnd;
    const selectedText = message.slice(start, end);
    const wrappers = {
      bold: ["**", "**"],
      italic: ["*", "*"],
      link: ["[", "](https://)"],
      list: ["\n- ", ""],
    };
    const [before, after] = wrappers[format];
    const inserted = `${before}${selectedText || "text"}${after}`;
    const nextMessage = message.slice(0, start) + inserted + message.slice(end);
    setMessage(nextMessage);
    requestAnimationFrame(() => {
      editor.focus();
      const caret = start + inserted.length;
      editor.setSelectionRange(caret, caret);
    });
  }

  function handleAttachments(event) {
    const files = Array.from(event.target.files ?? []);
    setAttachments((current) => [
      ...current,
      ...files.map((file) => ({
        id: `${file.name}-${file.lastModified}-${file.size}`,
        name: file.name,
        size: file.size,
      })),
    ]);
    event.target.value = "";
  }

  function removeAttachment(attachmentId) {
    setAttachments((current) =>
      current.filter((file) => file.id !== attachmentId),
    );
  }

  function submitReply(event) {
    event.preventDefault();
    const text = message.trim();
    if (!text) return;
    const entry = {
      id: `reply-${Date.now()}`,
      kind: replyMode === "public" ? "public" : "note",
      author: "Jordan Davis",
      text,
      time: new Date().toLocaleString(),
      attachments: attachments.map((file) => file.name),
    };
    const nextTicket = {
      ...ticket,
      timeline: [...ticket.timeline, entry],
    };
    setTicket(nextTicket);
    onSendReply({
      ticket: nextTicket,
      visibility: replyMode,
      message: text,
      attachments,
    });
    onTicketChange(nextTicket);
    setMessage("");
    setAttachments([]);
  }

  return (
    <main className="flex min-h-screen flex-col bg-[#F8FAFC] text-slate-900">
      <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3 shadow-sm sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          {onBack && (
            <button
              type="button"
              onClick={onBack}
              aria-label="Back to tickets"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
            >
              <ArrowLeft size={18} />
            </button>
          )}
          <span className="shrink-0 text-sm font-semibold text-blue-700">
            {ticket.id}
          </span>
          <span className="h-5 border-l border-slate-200" />
          <h1 className="min-w-0 truncate text-base font-semibold text-slate-900 sm:text-lg">
            {ticket.title}
          </h1>
        </div>
        <div className="flex items-center gap-2 sm:gap-3">
          <div
            role="status"
            aria-label={
              slaExpired
                ? "SLA deadline passed"
                : `SLA due in ${formatSlaTime(slaRemaining)}`
            }
            className={`inline-flex items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-semibold tabular-nums sm:px-3 sm:text-sm ${
              slaExpired
                ? "bg-rose-50 text-rose-700"
                : slaCritical
                  ? "bg-amber-50 text-amber-800"
                  : "bg-emerald-50 text-emerald-700"
            }`}
          >
            {slaExpired ? <AlertCircle size={15} /> : <Clock3 size={15} />}
            <span className="hidden sm:inline">SLA</span>
            {slaExpired ? "Overdue" : formatSlaTime(slaRemaining)}
          </div>
          <label className="relative">
            <span className="sr-only">Ticket status</span>
            <select
              value={status}
              onChange={(event) => updateStatus(event.target.value)}
              className={`h-9 appearance-none rounded-lg px-3 pr-8 text-xs font-semibold ring-1 ring-inset outline-none focus:ring-2 focus:ring-blue-200 sm:text-sm ${statusStyles[status] ?? statusStyles.New}`}
            >
              {STATUS_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
            <ChevronDown
              size={14}
              className="pointer-events-none absolute right-2 top-3 text-current"
            />
          </label>
        </div>
      </header>

      <div className="grid flex-1 grid-cols-1 items-start xl:grid-cols-[minmax(0,1fr)_360px]">
        <section className="min-w-0 space-y-5 p-4 sm:p-6 lg:p-8">
          <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="flex items-center gap-3">
                <Avatar name={ticket.requester} className="h-11 w-11" />
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-slate-900">
                    {ticket.requester}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {ticket.requesterRole} · {ticket.organization}
                  </p>
                </div>
              </div>
              <p className="text-xs text-slate-400">
                Submitted {ticket.submittedAt}
              </p>
            </div>
            <div className="mt-5 border-t border-slate-100 pt-4">
              <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Issue description
              </h2>
              <p className="whitespace-pre-wrap text-sm leading-6 text-slate-700">
                {ticket.description}
              </p>
            </div>
          </article>

          <section aria-labelledby="timeline-heading">
            <div className="mb-4 flex items-center justify-between">
              <h2
                id="timeline-heading"
                className="text-sm font-semibold text-slate-900"
              >
                Activity
              </h2>
              <span className="text-xs text-slate-400">
                {ticket.timeline.length} updates
              </span>
            </div>
            <ol className="space-y-3">
              {timeline.map((item) =>
                item.kind === "system" ? (
                  <li
                    key={item.id}
                    className="flex items-center gap-3 px-1 py-2 text-xs text-slate-500"
                  >
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-500">
                      <Check size={14} />
                    </span>
                    <span className="flex-1">{item.text}</span>
                    <time className="shrink-0 text-[11px] text-slate-400">
                      {item.time}
                    </time>
                  </li>
                ) : (
                  <li
                    key={item.id}
                    className={`rounded-xl border p-4 shadow-sm ${
                      item.kind === "note"
                        ? "border-amber-200 bg-amber-50/80"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    <div className="flex items-start gap-3">
                      <Avatar
                        name={item.author}
                        className={
                          item.kind === "note"
                            ? "bg-amber-200 text-amber-800"
                            : ""
                        }
                      />
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold text-slate-800">
                            {item.author}
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                              item.kind === "note"
                                ? "bg-amber-200 text-amber-900"
                                : "bg-blue-50 text-blue-700"
                            }`}
                          >
                            {item.kind === "note"
                              ? "Internal note"
                              : "Public reply"}
                          </span>
                          <time className="ml-auto text-[11px] text-slate-400">
                            {item.time}
                          </time>
                        </div>
                        <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-700">
                          {item.text}
                        </p>
                        {item.attachments?.length > 0 && (
                          <ul className="mt-3 flex flex-wrap gap-2">
                            {item.attachments.map((file) => (
                              <li
                                key={file}
                                className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white/80 px-2 py-1 text-xs text-slate-600"
                              >
                                <FileText size={13} />
                                {file}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </div>
                  </li>
                ),
              )}
            </ol>
          </section>

          <form
            onSubmit={submitReply}
            className={`overflow-hidden rounded-xl border shadow-sm ${
              replyMode === "note"
                ? "border-amber-300 bg-amber-50"
                : "border-slate-200 bg-white"
            }`}
          >
            <div
              className={`flex items-center gap-1 border-b px-4 pt-3 ${
                replyMode === "note" ? "border-amber-200" : "border-slate-100"
              }`}
            >
              <button
                type="button"
                onClick={() => setReplyMode("public")}
                aria-pressed={replyMode === "public"}
                className={`-mb-px border-b-2 px-2 py-2 text-xs font-semibold transition ${
                  replyMode === "public"
                    ? "border-blue-600 text-blue-700"
                    : "border-transparent text-slate-500 hover:text-slate-800"
                }`}
              >
                Public Reply
              </button>
              <button
                type="button"
                onClick={() => setReplyMode("note")}
                aria-pressed={replyMode === "note"}
                className={`-mb-px border-b-2 px-2 py-2 text-xs font-semibold transition ${
                  replyMode === "note"
                    ? "border-amber-500 text-amber-900"
                    : "border-transparent text-slate-500 hover:text-slate-800"
                }`}
              >
                Internal Note
              </button>
              {replyMode === "note" && (
                <span className="ml-auto text-[11px] font-medium text-amber-800">
                  Visible to agents only
                </span>
              )}
            </div>
            <div className="flex items-center gap-1 px-3 pt-2">
              {[
                { label: "Bold", icon: Bold, format: "bold" },
                { label: "Italic", icon: Italic, format: "italic" },
                { label: "Insert link", icon: Link2, format: "link" },
                { label: "Bulleted list", icon: List, format: "list" },
              ].map(({ label, icon: Icon, format }) => (
                <button
                  key={format}
                  type="button"
                  aria-label={label}
                  onClick={() => applyFormatting(format)}
                  className="flex h-8 w-8 items-center justify-center rounded-md text-slate-500 transition hover:bg-white/80 hover:text-slate-800"
                >
                  <Icon size={15} />
                </button>
              ))}
            </div>
            <label className="sr-only" htmlFor="ticket-reply-message">
              {replyMode === "note" ? "Internal note" : "Public reply"}
            </label>
            <textarea
              ref={editorRef}
              id="ticket-reply-message"
              rows={5}
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder={
                replyMode === "note"
                  ? "Add an internal note for your team..."
                  : "Write a reply to the requester..."
              }
              className={`w-full resize-y bg-transparent px-4 py-3 text-sm leading-6 text-slate-700 outline-none placeholder:text-slate-400 ${
                replyMode === "note" ? "placeholder:text-amber-700/60" : ""
              }`}
            />
            {attachments.length > 0 && (
              <ul className="flex flex-wrap gap-2 px-4 pb-3">
                {attachments.map((file) => (
                  <li
                    key={file.id}
                    className="inline-flex items-center gap-2 rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-slate-600"
                  >
                    <Paperclip size={12} />
                    <span className="max-w-48 truncate">{file.name}</span>
                    <button
                      type="button"
                      onClick={() => removeAttachment(file.id)}
                      aria-label={`Remove ${file.name}`}
                      className="font-semibold text-slate-400 hover:text-rose-600"
                    >
                      ×
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <div
              className={`flex items-center justify-between gap-3 border-t px-4 py-3 ${
                replyMode === "note" ? "border-amber-200" : "border-slate-100"
              }`}
            >
              <div className="flex items-center gap-2">
                <input
                  ref={attachmentInputRef}
                  type="file"
                  multiple
                  onChange={handleAttachments}
                  className="sr-only"
                  aria-label="Choose attachments"
                />
                <button
                  type="button"
                  onClick={() => attachmentInputRef.current?.click()}
                  className="inline-flex h-8 items-center gap-1.5 rounded-md px-2 text-xs font-medium text-slate-600 transition hover:bg-white/80"
                >
                  <Paperclip size={14} />
                  Attach file
                </button>
                <span className="hidden text-[11px] text-slate-400 sm:inline">
                  {replyMode === "note"
                    ? "Private note"
                    : `To ${ticket.requester}`}
                </span>
              </div>
              <button
                type="submit"
                disabled={!message.trim()}
                className={`inline-flex h-9 items-center gap-2 rounded-lg px-3 text-sm font-semibold text-white shadow-sm transition disabled:cursor-not-allowed disabled:opacity-50 ${
                  replyMode === "note"
                    ? "bg-amber-600 hover:bg-amber-700"
                    : "bg-blue-600 hover:bg-blue-700"
                }`}
              >
                <Send size={14} />
                {replyMode === "note" ? "Add note" : "Send reply"}
              </button>
            </div>
          </form>
        </section>

        <aside className="space-y-4 border-t border-slate-200 bg-white p-4 sm:p-6 xl:sticky xl:top-[61px] xl:h-[calc(100vh-61px)] xl:overflow-y-auto xl:border-l xl:border-t-0">
          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="mb-4 flex items-center gap-2">
              <UserRound size={16} className="text-slate-500" />
              <h2 className="text-sm font-semibold text-slate-900">
                Customer context
              </h2>
            </div>
            <div className="flex items-center gap-3">
              <Avatar name={ticket.requester} className="h-10 w-10" />
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-slate-800">
                  {ticket.requester}
                </p>
                <p className="truncate text-xs text-slate-500">
                  {ticket.organization}
                </p>
              </div>
            </div>
            <dl className="mt-4 space-y-3 border-t border-slate-100 pt-4 text-xs">
              <div>
                <dt className="font-medium text-slate-400">Contact email</dt>
                <dd className="mt-1 break-all font-medium text-slate-700">
                  {ticket.requesterEmail}
                </dd>
              </div>
              <div>
                <dt className="font-medium text-slate-400">Site location</dt>
                <dd className="mt-1 font-medium text-slate-700">
                  {ticket.site}
                </dd>
              </div>
            </dl>
            <div className="mt-4 border-t border-slate-100 pt-4">
              <h3 className="mb-2 text-xs font-semibold text-slate-600">
                Recent tickets
              </h3>
              <ul className="space-y-2">
                {ticket.recentTickets.map((recentTicket) => (
                  <li
                    key={recentTicket.id}
                    className="flex min-w-0 items-start gap-2"
                  >
                    <span className="shrink-0 text-[10px] font-semibold text-slate-400">
                      {recentTicket.id}
                    </span>
                    <span className="min-w-0 flex-1 truncate text-xs text-slate-600">
                      {recentTicket.title}
                    </span>
                    <span className="shrink-0 rounded-full bg-slate-100 px-1.5 py-0.5 text-[9px] font-medium text-slate-500">
                      {recentTicket.status}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h2 className="mb-4 text-sm font-semibold text-slate-900">
              Assignment
            </h2>
            <div className="space-y-3">
              <SelectField
                label="Resolver group"
                value={group}
                options={GROUPS}
                onChange={(value) => {
                  setGroup(value);
                  updateTicket({ group: value });
                }}
              />
              <SelectField
                label="Assigned agent"
                value={agent}
                options={ASSIGNEES}
                onChange={(value) => {
                  const previousAgent = agent;
                  setAgent(value);
                  updateTicket({
                    agent: value,
                    timeline: [
                      ...ticket.timeline,
                      {
                        id: `assignment-${Date.now()}`,
                        kind: "system",
                        text: `${actor} assigned this ticket from ${previousAgent} to ${value}.`,
                        time: new Date().toLocaleString(),
                      },
                    ],
                  });
                }}
              />
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">
                Impact &amp; urgency
              </h2>
              <span className="text-[10px] font-medium text-slate-400">
                Priority matrix
              </span>
            </div>
            <div className="space-y-3">
              <SelectField
                label="Impact"
                value={impact}
                options={IMPACT_OPTIONS}
                onChange={(value) => {
                  setImpact(value);
                  const nextPriority = priorityFromMatrix(value, urgency);
                  updateTicket({ impact: value, priority: nextPriority });
                }}
              />
              <SelectField
                label="Urgency"
                value={urgency}
                options={URGENCY_OPTIONS}
                onChange={(value) => {
                  setUrgency(value);
                  const nextPriority = priorityFromMatrix(impact, value);
                  updateTicket({ urgency: value, priority: nextPriority });
                }}
              />
              <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2.5">
                <span className="text-xs font-medium text-slate-600">
                  Calculated priority
                </span>
                <span
                  className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                    priority === "High"
                      ? "bg-rose-50 text-rose-700"
                      : priority === "Medium"
                        ? "bg-blue-50 text-blue-700"
                        : "bg-emerald-50 text-emerald-700"
                  }`}
                >
                  {priority}
                </span>
              </div>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-900">
                Linked knowledge articles
              </h2>
              <FileText size={16} className="shrink-0 text-slate-400" />
            </div>
            <ul className="space-y-2">
              {ticket.articles.map((article) => (
                <li key={article.id}>
                  <a
                    href={`#${article.id}`}
                    className="group block rounded-lg border border-slate-100 p-3 transition hover:border-blue-200 hover:bg-blue-50/50"
                  >
                    <span className="text-[10px] font-semibold uppercase tracking-wide text-blue-600">
                      {article.id} · {article.category}
                    </span>
                    <span className="mt-1 block text-xs font-semibold leading-5 text-slate-700 group-hover:text-blue-700">
                      {article.title}
                    </span>
                    <span className="mt-1 block text-[10px] text-slate-400">
                      {article.readTime}
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          </section>
        </aside>
      </div>
    </main>
  );
}
