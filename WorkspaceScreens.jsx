import { useMemo, useState } from "react";
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Building2,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Clock3,
  FileText,
  Headphones,
  Laptop,
  LifeBuoy,
  MapPin,
  MessageCircle,
  Plus,
  Search,
  Send,
  Settings2,
  ShieldCheck,
  Ticket,
  UserPlus,
  Users,
  X,
} from "lucide-react";

const services = [
  {
    title: "Request a new laptop",
    description: "Request a standard laptop for a new starter or replacement.",
    category: "Devices & equipment",
    icon: Laptop,
  },
  {
    title: "Request account access",
    description: "Get access to a CVTS application, folder, or shared mailbox.",
    category: "Accounts & access",
    icon: ShieldCheck,
  },
  {
    title: "Install approved software",
    description: "Request an approved application for your work device.",
    category: "Software & applications",
    icon: Settings2,
  },
  {
    title: "General service request",
    description: "Ask the service desk for help with another standard service.",
    category: "General assistance",
    icon: LifeBuoy,
  },
];

const knowledgeArticles = [
  {
    id: "KB-204",
    title: "Troubleshoot CVTS VPN connection and sign-in issues",
    category: "Network access",
    description:
      "Check your connection, VPN client settings, and multi-factor authentication.",
    audience: "Everyone",
  },
  {
    id: "KB-118",
    title: "Reset your multi-factor authentication session",
    category: "Account security",
    description: "Restore access when an MFA prompt repeats or expires.",
    audience: "Everyone",
  },
  {
    id: "KB-063",
    title: "Prepare a laptop for a new team member",
    category: "Devices & equipment",
    description: "A checklist for requesting and setting up starter equipment.",
    audience: "Everyone",
  },
];

const inputClass =
  "mt-1.5 h-10 w-full rounded-lg border border-[#d1dce5] bg-white px-3 text-sm text-[#394754] outline-none transition placeholder:text-[#91a0ac] focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100";

const buttonPrimary =
  "inline-flex h-9 items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-[#087ec4] to-[#1268d5] px-3.5 text-xs font-semibold text-white shadow-[0_5px_14px_rgba(18,104,213,0.17)] transition hover:-translate-y-px hover:shadow-[0_8px_18px_rgba(18,104,213,0.22)] disabled:cursor-not-allowed disabled:opacity-50";

function PortalCard({ eyebrow, title, children, className = "" }) {
  return (
    <section
      className={`rounded-xl border border-[#e1e9ef] bg-white p-4 shadow-[0_4px_16px_rgba(29,57,75,0.035)] sm:p-5 ${className}`}
    >
      {eyebrow && (
        <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
          {eyebrow}
        </p>
      )}
      {title && (
        <h2 className="mt-1 text-[15px] font-semibold text-[#344554]">
          {title}
        </h2>
      )}
      {children}
    </section>
  );
}

function RequestForm({ service, onCancel, onSubmit }) {
  const [title, setTitle] = useState(service?.title ?? "");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState("Normal");
  const [affectedService, setAffectedService] = useState(
    service?.title ?? "General assistance",
  );
  const [attachment, setAttachment] = useState("");
  const isIncident = service === null;

  function submit(event) {
    event.preventDefault();
    if (!title.trim() || !description.trim()) return;
    onSubmit({
      title: title.trim(),
      description: description.trim(),
      type: isIncident ? "Incident" : "Service Request",
      priority,
      service: affectedService,
      attachment,
    });
  }

  return (
    <div className="mx-auto max-w-3xl">
      <button
        type="button"
        onClick={onCancel}
        className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#1686c7] hover:underline"
      >
        <ArrowLeft size={14} />
        Back to service portal
      </button>
      <PortalCard
        eyebrow={isIncident ? "NEED SOMETHING FIXED?" : "SERVICE CATALOGUE"}
        title={isIncident ? "Report an incident" : service?.title}
      >
        <p className="mt-1 text-xs text-[#71808d]">
          {isIncident
            ? "Tell us what happened. Your incident will be routed to the CVTS triage team."
            : service?.description}
        </p>
        <form onSubmit={submit} className="mt-5 space-y-4">
          <label className="block text-xs font-medium text-[#556574]">
            {isIncident ? "Title" : "Request summary"}
            <input
              required
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="Briefly describe your request"
              className={inputClass}
            />
          </label>
          <label className="block text-xs font-medium text-[#556574]">
            {isIncident ? "Affected service" : "Service"}
            <select
              value={affectedService}
              onChange={(event) => setAffectedService(event.target.value)}
              className={inputClass}
            >
              <option>General assistance</option>
              <option>Accounts &amp; access</option>
              <option>Devices &amp; equipment</option>
              <option>Software &amp; applications</option>
              <option>Network &amp; connectivity</option>
              {service && <option>{service.title}</option>}
            </select>
          </label>
          {isIncident && (
            <label className="block text-xs font-medium text-[#556574]">
              Priority
              <select
                value={priority}
                onChange={(event) => setPriority(event.target.value)}
                className={inputClass}
              >
                <option>Low</option>
                <option>Normal</option>
                <option>High</option>
                <option>Urgent</option>
              </select>
            </label>
          )}
          <label className="block text-xs font-medium text-[#556574]">
            {isIncident ? "What happened?" : "Additional details"}
            <textarea
              required
              rows={5}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Include the affected device or service, what you were doing, and any error message."
              className="mt-1.5 w-full rounded border border-[#d1dce5] bg-white px-3 py-2.5 text-sm leading-6 text-[#394754] outline-none placeholder:text-[#91a0ac] focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
            />
          </label>
          <label className="block text-xs font-medium text-[#556574]">
            Attachment{" "}
            <span className="font-normal text-slate-400">(optional)</span>
            <input
              type="file"
              onChange={(event) =>
                setAttachment(event.target.files?.[0]?.name ?? "")
              }
              className="mt-1.5 block w-full rounded border border-[#d1dce5] bg-white px-3 py-2 text-xs text-slate-500 file:mr-3 file:rounded file:border-0 file:bg-[#eaf5fc] file:px-2.5 file:py-1.5 file:text-xs file:font-semibold file:text-[#087fc3]"
            />
          </label>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#edf1f4] pt-4">
            <p className="text-[11px] leading-5 text-slate-500">
              Submitting as Olivia Rhye · Northstar Health
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={onCancel}
                className="h-9 rounded border border-slate-200 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button type="submit" className={buttonPrimary}>
                Submit {isIncident ? "incident" : "request"}
                <ArrowRight size={14} />
              </button>
            </div>
          </div>
        </form>
      </PortalCard>
    </div>
  );
}

function MyTickets({ tickets, onOpen, onNewRequest }) {
  const [query, setQuery] = useState("");
  const visibleTickets = tickets.filter((ticket) =>
    `${ticket.id} ${ticket.title} ${ticket.status}`
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );

  return (
    <div className="mx-auto max-w-5xl">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
            YOUR REQUESTS
          </p>
          <h2 className="mt-1 text-xl font-semibold text-[#344554]">
            My tickets
          </h2>
          <p className="mt-1 text-xs text-[#71808d]">
            Check status and follow updates from the CVTS Service Desk.
          </p>
        </div>
        <button type="button" onClick={onNewRequest} className={buttonPrimary}>
          <Plus size={14} />
          New request
        </button>
      </div>
      <div className="mb-3 flex h-10 items-center gap-2 rounded-md border border-[#dce5ec] bg-white px-3">
        <Search size={15} className="text-slate-400" />
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search your tickets"
          className="min-w-0 flex-1 bg-transparent text-xs outline-none placeholder:text-slate-400"
        />
      </div>
      <div className="overflow-hidden rounded-md border border-[#dce5ec] bg-white">
        <div className="grid grid-cols-[1fr_auto] gap-3 border-b border-[#edf1f4] bg-[#f8fafb] px-4 py-2.5 text-[10px] font-bold uppercase tracking-wide text-slate-500 sm:grid-cols-[90px_minmax(0,1fr)_150px_140px]">
          <span>Reference</span>
          <span>Request</span>
          <span className="hidden sm:block">Updated</span>
          <span>Status</span>
        </div>
        {visibleTickets.map((ticket) => (
          <button
            key={ticket.id}
            type="button"
            onClick={() => onOpen(ticket)}
            className="grid w-full grid-cols-[1fr_auto] items-center gap-3 border-b border-[#edf1f4] px-4 py-3.5 text-left last:border-0 hover:bg-[#f8fbfd] sm:grid-cols-[90px_minmax(0,1fr)_150px_140px]"
          >
            <span className="text-xs font-semibold text-[#1686c7]">
              {ticket.id}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-xs font-semibold text-[#435260]">
                {ticket.title}
              </span>
              <span className="mt-1 block text-[10px] text-slate-500">
                {ticket.type ?? "Incident"} · {ticket.service ?? "IT Support"}
              </span>
            </span>
            <span className="hidden text-[11px] text-slate-500 sm:block">
              {ticket.updated ?? "Today"}
            </span>
            <span className="justify-self-end rounded-full border border-[#dbe7ef] bg-[#f5f9fc] px-2 py-1 text-[10px] font-semibold text-[#5b6c79]">
              {ticket.status}
            </span>
          </button>
        ))}
        {visibleTickets.length === 0 && (
          <p className="px-4 py-10 text-center text-xs text-slate-500">
            No tickets match your search.
          </p>
        )}
      </div>
    </div>
  );
}

function RequestDetail({ ticket, onBack, onReply, onReopen }) {
  const [reply, setReply] = useState("");
  const [attachment, setAttachment] = useState("");
  return (
    <div className="mx-auto max-w-4xl">
      <button
        type="button"
        onClick={onBack}
        className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#1686c7] hover:underline"
      >
        <ArrowLeft size={14} />
        Back to my tickets
      </button>
      <section className="overflow-hidden rounded-md border border-[#dce5ec] bg-white">
        <div className="border-b border-[#edf1f4] px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="text-xs font-semibold text-[#1686c7]">
                {ticket.id}
              </span>
              <h2 className="mt-1 text-lg font-semibold text-[#344554]">
                {ticket.title}
              </h2>
            </div>
            <span className="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700">
              {ticket.status}
            </span>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            {ticket.type ?? "Incident"} · {ticket.service ?? "IT Support"} ·
            Submitted {ticket.updated ?? "today"}
          </p>
        </div>
        <div className="space-y-4 bg-[#f8fafb] p-4 sm:p-5">
          {(
            ticket.publicUpdates ?? [
              {
                author: "Olivia Rhye",
                text:
                  ticket.description ??
                  "I reported this request to the CVTS Service Desk.",
                time: "Today at 9:14 AM",
              },
              {
                author: "CVTS Service Desk",
                text: "Your request has been received and routed to the support team.",
                time: "Today at 9:22 AM",
              },
            ]
          ).map((update, index) => (
            <article
              key={`${update.author}-${index}`}
              className="rounded-md border border-[#e0e8ed] bg-white p-4"
            >
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs font-semibold text-[#465664]">
                  {update.author}
                </span>
                <time className="text-[10px] text-slate-400">
                  {update.time}
                </time>
              </div>
              <p className="mt-2 whitespace-pre-wrap text-xs leading-5 text-slate-600">
                {update.text}
              </p>
              {update.attachment && (
                <span className="mt-2 inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-[10px] text-slate-500">
                  <FileText size={11} />
                  {update.attachment}
                </span>
              )}
            </article>
          ))}
        </div>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (!reply.trim()) return;
            onReply(ticket, reply.trim(), attachment);
            setReply("");
            setAttachment("");
          }}
          className="border-t border-[#edf1f4] p-4 sm:p-5"
        >
          <label className="block text-xs font-semibold text-slate-600">
            Add information to your ticket
            <textarea
              required
              rows={3}
              value={reply}
              onChange={(event) => setReply(event.target.value)}
              placeholder="Write a message for the support team..."
              className="mt-1.5 w-full rounded border border-[#d1dce5] p-3 text-xs leading-5 outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
            />
          </label>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            <label className="inline-flex items-center gap-2 text-[11px] text-slate-500">
              <FileText size={13} />
              Attach file
              <input
                type="file"
                className="max-w-44 text-[10px]"
                onChange={(event) =>
                  setAttachment(event.target.files?.[0]?.name ?? "")
                }
              />
            </label>
            <div className="flex gap-2">
              {["Resolved", "Closed"].includes(ticket.status) && (
                <button
                  type="button"
                  onClick={() => onReopen(ticket)}
                  className="h-9 rounded border border-[#d4e2ec] px-3 text-xs font-semibold text-[#1686c7] hover:bg-blue-50"
                >
                  Reopen ticket
                </button>
              )}
              <button type="submit" className={buttonPrimary}>
                <Send size={13} />
                Send update
              </button>
            </div>
          </div>
        </form>
      </section>
    </div>
  );
}

export function RequesterPortal({
  initialSection = "home",
  tickets,
  onSubmitTicket,
  onUpdateTicket,
}) {
  const [section, setSection] = useState(initialSection);
  const [serviceSearch, setServiceSearch] = useState("");
  const [knowledgeSearch, setKnowledgeSearch] = useState("");
  const [selectedService, setSelectedService] = useState(null);
  const [selectedTicket, setSelectedTicket] = useState(null);
  const [submittedReference, setSubmittedReference] = useState("");

  const visibleServices = services.filter((service) =>
    `${service.title} ${service.description} ${service.category}`
      .toLowerCase()
      .includes(serviceSearch.trim().toLowerCase()),
  );
  const visibleArticles = knowledgeArticles.filter((article) =>
    `${article.title} ${article.category} ${article.description}`
      .toLowerCase()
      .includes(knowledgeSearch.trim().toLowerCase()),
  );

  function handleSubmit(values) {
    const created = onSubmitTicket(values);
    setSubmittedReference(created.id);
    setSelectedService(null);
    setSection("confirmation");
  }

  function openMyTickets() {
    setSection("tickets");
    setSelectedTicket(null);
    setSubmittedReference("");
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-y-auto bg-[#f3f6f8]">
      <div className="flex min-h-10 shrink-0 items-center gap-2 border-b border-[#e3e9ee] bg-white px-5 text-[11px] text-slate-500">
        <span>Service Desk</span>
        <ChevronRight size={13} />
        <span className="font-medium text-[#465664]">
          {section === "tickets"
            ? "My tickets"
            : section === "knowledge"
              ? "Knowledge base"
              : section === "ticket-detail"
                ? "Ticket details"
                : "Self-service portal"}
        </span>
      </div>

      <div className="w-full flex-1 p-4 sm:p-6 lg:px-8 lg:py-6">
        {section === "form" ? (
          <RequestForm
            service={selectedService}
            onCancel={() => {
              setSection("home");
              setSelectedService(null);
            }}
            onSubmit={handleSubmit}
          />
        ) : section === "tickets" ? (
          <MyTickets
            tickets={tickets}
            onOpen={(ticket) => {
              setSelectedTicket(ticket);
              setSection("ticket-detail");
            }}
            onNewRequest={() => {
              setSelectedService(null);
              setSection("form");
            }}
          />
        ) : section === "ticket-detail" && selectedTicket ? (
          <RequestDetail
            ticket={
              tickets.find((ticket) => ticket.id === selectedTicket.id) ??
              selectedTicket
            }
            onBack={openMyTickets}
            onReply={onUpdateTicket}
            onReopen={(ticket) => {
              onUpdateTicket(
                { ...ticket, status: "Open" },
                "I would like to reopen this request.",
              );
              setSelectedTicket({ ...ticket, status: "Open" });
            }}
          />
        ) : section === "knowledge" ? (
          <div className="mx-auto max-w-5xl">
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              SELF-HELP
            </p>
            <h1 className="mt-1 text-xl font-semibold text-[#344554]">
              Knowledge base
            </h1>
            <label className="mt-4 flex h-10 max-w-2xl items-center gap-2 rounded border border-[#d1dce5] bg-white px-3">
              <Search size={15} className="text-slate-400" />
              <input
                value={knowledgeSearch}
                onChange={(event) => setKnowledgeSearch(event.target.value)}
                placeholder="Search published guides and common answers..."
                className="min-w-0 flex-1 bg-transparent text-xs outline-none"
              />
            </label>
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              {visibleArticles.map((article) => (
                <PortalCard key={article.id}>
                  <span className="text-[10px] font-semibold uppercase tracking-wide text-[#1686c7]">
                    {article.id} · {article.category}
                  </span>
                  <h2 className="mt-2 text-sm font-semibold text-[#344554]">
                    {article.title}
                  </h2>
                  <p className="mt-2 text-xs leading-5 text-slate-500">
                    {article.description}
                  </p>
                  <button
                    type="button"
                    className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-[#1686c7] hover:underline"
                  >
                    Read article <ArrowRight size={13} />
                  </button>
                </PortalCard>
              ))}
            </div>
          </div>
        ) : section === "confirmation" ? (
          <div className="mx-auto max-w-xl py-12 text-center">
            <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
              <Check size={23} />
            </span>
            <p className="mt-4 text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              REQUEST RECEIVED
            </p>
            <h1 className="mt-2 text-xl font-semibold text-[#344554]">
              We’ve got it.
            </h1>
            <p className="mt-2 text-sm text-slate-500">
              Your request was added to the CVTS Service Desk.
            </p>
            <div className="mx-auto mt-5 inline-flex items-center gap-2 rounded border border-[#dce5ec] bg-white px-4 py-2.5 text-sm">
              <span className="text-slate-500">Reference</span>
              <strong className="text-[#1686c7]">{submittedReference}</strong>
            </div>
            <div className="mt-5 flex justify-center gap-2">
              <button
                type="button"
                onClick={openMyTickets}
                className={buttonPrimary}
              >
                Track my ticket
              </button>
              <button
                type="button"
                onClick={() => setSection("home")}
                className="h-9 rounded border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Return home
              </button>
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-6xl">
            <div className="cvts-portal-hero mt-1 flex flex-wrap items-end justify-between gap-4 rounded-2xl border border-sky-100 p-5 sm:p-7">
              <div>
                <span className="inline-flex items-center gap-2 rounded-full border border-sky-100 bg-white/80 px-2.5 py-1 text-[9px] font-bold uppercase tracking-[0.12em] text-[#1686c7]">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_0_3px_rgba(52,211,153,0.14)]" />
                  CVTS service portal
                </span>
                <h1 className="mt-3 text-2xl font-semibold tracking-[-0.04em] text-[#26384a] sm:text-[30px]">
                  How can we help?
                </h1>
                <p className="mt-1.5 max-w-md text-sm leading-6 text-[#71808d]">
                  Find an answer or send a request to the service desk.
                </p>
              </div>
              <div className="relative z-10 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={openMyTickets}
                  className="inline-flex h-9 items-center gap-2 rounded border border-[#d1dce5] bg-white px-3 text-xs font-semibold text-[#526372] hover:bg-slate-50"
                >
                  <Ticket size={14} />
                  My tickets
                  <span className="rounded-full bg-[#eaf4fa] px-1.5 py-0.5 text-[10px] text-[#1686c7]">
                    {tickets.length}
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedService(null);
                    setSection("form");
                  }}
                  className={buttonPrimary}
                >
                  <Plus size={14} />
                  Report an incident
                </button>
              </div>
            </div>

            <div className="mt-5 grid items-start gap-4 lg:grid-cols-[minmax(0,1.65fr)_minmax(280px,0.9fr)]">
              <div className="space-y-4">
                <PortalCard eyebrow="SERVICES" title="Service catalogue">
                  <div className="mt-3 flex flex-wrap gap-2">
                    <label className="flex h-9 min-w-[220px] flex-1 items-center gap-2 rounded border border-[#d1dce5] px-2.5">
                      <Search size={14} className="shrink-0 text-slate-400" />
                      <input
                        value={serviceSearch}
                        onChange={(event) =>
                          setServiceSearch(event.target.value)
                        }
                        placeholder="Search services and requests..."
                        className="min-w-0 flex-1 bg-transparent text-xs outline-none placeholder:text-slate-400"
                      />
                    </label>
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedService(null);
                        setSection("form");
                      }}
                      className={buttonPrimary}
                    >
                      Search
                    </button>
                  </div>
                  <div className="mt-3 grid gap-2 sm:grid-cols-2">
                    {visibleServices.map((service) => {
                      const Icon = service.icon;
                      return (
                        <button
                          key={service.title}
                          type="button"
                          onClick={() => {
                            setSelectedService(service);
                            setSection("form");
                          }}
                          className="group rounded-xl border border-[#e1e9ef] bg-gradient-to-br from-white to-[#fbfdff] p-4 text-left transition duration-200 hover:-translate-y-0.5 hover:border-[#8dd4e7] hover:shadow-[0_9px_24px_rgba(25,108,156,0.1)]"
                        >
                          <span className="flex h-8 w-8 items-center justify-center rounded bg-[#e9f5fc] text-[#1686c7]">
                            <Icon size={16} />
                          </span>
                          <span className="mt-2 block text-xs font-semibold text-[#394b5a] group-hover:text-[#087fc3]">
                            {service.title}
                          </span>
                          <span className="mt-1 block text-[10px] leading-4 text-slate-500">
                            {service.description}
                          </span>
                          <span className="mt-2 block text-[9px] font-medium uppercase tracking-wide text-[#8b9aa6]">
                            {service.category}
                          </span>
                        </button>
                      );
                    })}
                    {visibleServices.length === 0 && (
                      <p className="col-span-full py-5 text-center text-xs text-slate-500">
                        No services match that search.
                      </p>
                    )}
                  </div>
                </PortalCard>

                <PortalCard
                  eyebrow="NEED SOMETHING FIXED?"
                  title="Report an incident"
                  className="border-t-2 border-t-[#f3a23d]"
                >
                  <p className="mt-1 text-xs text-slate-500">
                    Tell us about an interruption or issue with a CVTS service.
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedService(null);
                      setSection("form");
                    }}
                    className="mt-3 inline-flex h-9 items-center gap-2 rounded bg-[#1487ca] px-3 text-xs font-semibold text-white hover:bg-[#0875b4]"
                  >
                    <Plus size={14} />
                    Start incident report
                  </button>
                </PortalCard>
              </div>

              <div className="space-y-4">
                <PortalCard eyebrow="SELF-HELP" title="Knowledge base">
                  <label className="mt-3 flex h-9 items-center gap-2 rounded border border-[#d1dce5] px-2.5">
                    <Search size={14} className="shrink-0 text-slate-400" />
                    <input
                      value={knowledgeSearch}
                      onChange={(event) =>
                        setKnowledgeSearch(event.target.value)
                      }
                      placeholder="Search articles..."
                      className="min-w-0 flex-1 bg-transparent text-xs outline-none placeholder:text-slate-400"
                    />
                    <button
                      type="button"
                      aria-label="View knowledge articles"
                      onClick={() => setSection("knowledge")}
                      className="text-[#1686c7] hover:text-blue-700"
                    >
                      <ArrowRight size={14} />
                    </button>
                  </label>
                  <div className="mt-2 space-y-1">
                    {visibleArticles.slice(0, 2).map((article) => (
                      <button
                        key={article.id}
                        type="button"
                        onClick={() => setSection("knowledge")}
                        className="block w-full rounded px-2 py-2 text-left hover:bg-[#f5f9fc]"
                      >
                        <span className="block text-[11px] font-semibold leading-4 text-[#4b5b68] hover:text-[#1686c7]">
                          {article.title}
                        </span>
                        <span className="mt-0.5 block text-[9px] text-slate-400">
                          {article.category}
                        </span>
                      </button>
                    ))}
                  </div>
                  <button
                    type="button"
                    onClick={() => setSection("knowledge")}
                    className="mt-2 text-[11px] font-semibold text-[#1686c7] hover:underline"
                  >
                    Browse knowledge base
                  </button>
                </PortalCard>
                <PortalCard eyebrow="QUICK TIP" title="Include useful details">
                  <p className="mt-2 text-xs leading-5 text-slate-500">
                    Add the affected device or service, what you were doing, and
                    any error message when reporting an incident.
                  </p>
                </PortalCard>
              </div>
            </div>
            <p className="mt-6 text-[10px] text-slate-400">
              Service Desk · CVTS · Local development environment
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

const initialCustomers = [
  {
    code: "NSH-001",
    name: "Northstar Health",
    contact: "Olivia Rhye",
    email: "olivia.rhye@northstar.example",
    sites: 3,
    services: "Core IT, Network",
    status: "Active",
  },
  {
    code: "CVF-002",
    name: "CVTS Finance",
    contact: "Phoenix Baker",
    email: "phoenix.baker@cvts.example",
    sites: 1,
    services: "Accounts, Devices",
    status: "Active",
  },
  {
    code: "BPL-003",
    name: "Brightpath Logistics",
    contact: "Lana Steiner",
    email: "lana.steiner@brightpath.example",
    sites: 4,
    services: "Core IT, Logistics",
    status: "Active",
  },
];

const initialGroups = [
  {
    name: "Support",
    lead: "Jordan Davis",
    members: 8,
    queue: 24,
    status: "Active",
  },
  {
    name: "Refunds",
    lead: "Morgan Chen",
    members: 4,
    queue: 9,
    status: "Active",
  },
  {
    name: "Logistics",
    lead: "Riley Thompson",
    members: 6,
    queue: 17,
    status: "Active",
  },
  {
    name: "Sales",
    lead: "Avery Patel",
    members: 5,
    queue: 12,
    status: "Active",
  },
];

const initialServices = [
  {
    id: "SVC-01",
    name: "Accounts & access",
    owner: "Morgan Chen",
    group: "Support",
    status: "Active",
  },
  {
    id: "SVC-02",
    name: "Devices & equipment",
    owner: "Riley Thompson",
    group: "Logistics",
    status: "Active",
  },
  {
    id: "SVC-03",
    name: "Network & connectivity",
    owner: "Jordan Davis",
    group: "Support",
    status: "Active",
  },
  {
    id: "SVC-04",
    name: "Software & applications",
    owner: "Avery Patel",
    group: "Sales",
    status: "Active",
  },
];

const initialAccessRecords = [
  {
    id: "USR-01",
    name: "Jordan Davis",
    email: "jordan.davis@cvts.example",
    role: "Agent · Group lead",
    groups: "Support",
    status: "Active",
  },
  {
    id: "USR-02",
    name: "Morgan Chen",
    email: "morgan.chen@cvts.example",
    role: "Agent · Catalogue owner",
    groups: "Refunds, Sales",
    status: "Active",
  },
  {
    id: "USR-03",
    name: "Avery Patel",
    email: "avery.patel@cvts.example",
    role: "Agent",
    groups: "Support, Sales",
    status: "Active",
  },
  {
    id: "USR-04",
    name: "Riley Thompson",
    email: "riley.thompson@cvts.example",
    role: "Agent · Group lead",
    groups: "Logistics",
    status: "Active",
  },
];

const initialRoutingRules = [
  {
    id: "ROUTE-01",
    condition: "Network & connectivity",
    service: "VPN / Network",
    destination: "Support",
    priority: "High",
    status: "Active",
  },
  {
    id: "ROUTE-02",
    condition: "Device request",
    service: "Devices & equipment",
    destination: "Logistics",
    priority: "Normal",
    status: "Active",
  },
  {
    id: "ROUTE-03",
    condition: "Account or access",
    service: "Accounts & access",
    destination: "Support",
    priority: "Normal",
    status: "Active",
  },
];

const initialContent = [
  {
    id: "CAT-01",
    name: "Request a new laptop",
    kind: "Catalogue item",
    owner: "Morgan Chen",
    audience: "CVTS employees",
    status: "Published",
  },
  {
    id: "CAT-02",
    name: "Request account access",
    kind: "Catalogue item",
    owner: "Jordan Davis",
    audience: "CVTS employees",
    status: "Published",
  },
  {
    id: "KB-204",
    name: "Troubleshoot VPN connection issues",
    kind: "Knowledge article",
    owner: "Jordan Davis",
    audience: "Everyone",
    status: "Published",
  },
  {
    id: "KB-118",
    name: "Reset your MFA session",
    kind: "Knowledge article",
    owner: "Avery Patel",
    audience: "Internal",
    status: "In review",
  },
];

function AdminTable({ columns, rows, onToggleStatus, statusField = "status" }) {
  return (
    <div className="overflow-x-auto rounded-md border border-[#dce5ec] bg-white">
      <table className="w-full min-w-[680px] border-collapse text-left">
        <thead className="bg-[#f7f9fa]">
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                className="border-b border-[#e8edf1] px-4 py-3 text-[10px] font-bold uppercase tracking-wide text-slate-500"
              >
                {column.label}
              </th>
            ))}
            <th className="border-b border-[#e8edf1] px-4 py-3 text-right text-[10px] font-bold uppercase tracking-wide text-slate-500">
              Action
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.id ?? row.code ?? row.name ?? row.title}
              className="border-b border-[#edf1f4] last:border-0 hover:bg-[#fbfcfd]"
            >
              {columns.map((column) => (
                <td
                  key={column.key}
                  className="px-4 py-3 text-xs text-[#52616e]"
                >
                  {column.render
                    ? column.render(row)
                    : (row[column.key] ?? "—")}
                </td>
              ))}
              <td className="px-4 py-3 text-right">
                {onToggleStatus ? (
                  (() => {
                    const status = row[statusField];
                    const isEnabled = ["Active", "Published"].includes(status);
                    const action =
                      status === "Active"
                        ? "Deactivate"
                        : status === "Inactive"
                          ? "Activate"
                          : status === "Published"
                            ? "Unpublish"
                            : "Publish";
                    return (
                      <button
                        type="button"
                        onClick={() => onToggleStatus(row)}
                        className={`rounded-full px-2.5 py-1 text-[10px] font-semibold ${
                          isEnabled
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {status} · {action}
                      </button>
                    );
                  })()
                ) : (
                  <button
                    type="button"
                    className="rounded px-2 py-1 text-[10px] font-semibold text-[#1686c7] hover:bg-blue-50"
                  >
                    Manage
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && (
        <p className="px-4 py-10 text-center text-xs text-slate-500">
          No records match your search.
        </p>
      )}
    </div>
  );
}

export function AdminWorkspace() {
  const [tab, setTab] = useState("Organisations");
  const [query, setQuery] = useState("");
  const [customers, setCustomers] = useState(initialCustomers);
  const [groupData, setGroupData] = useState(initialGroups);
  const [serviceData, setServiceData] = useState(initialServices);
  const [accessData, setAccessData] = useState(initialAccessRecords);
  const [routingData, setRoutingData] = useState(initialRoutingRules);
  const [contentData, setContentData] = useState(initialContent);
  const [contactData, setContactData] = useState(() =>
    initialCustomers.map((customer, index) => ({
      id: `${customer.code}-contact`,
      customerCode: customer.code,
      name: customer.contact,
      organisation: customer.name,
      email: customer.email,
      role: index === 0 ? "Finance Operations" : "Requester",
      site: index === 0 ? "Seattle - South Lake Union" : "Main office",
      status: customer.status,
    })),
  );
  const [addOpen, setAddOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newSecondary, setNewSecondary] = useState("");
  const tabs = [
    "Organisations",
    "Contacts & sites",
    "Resolver groups",
    "Users & roles",
    "Routing rules",
    "Services",
    "Catalogue & knowledge",
  ];
  const recordLabel = {
    Organisations: "organisation",
    "Contacts & sites": "contact",
    "Resolver groups": "group",
    "Users & roles": "user",
    "Routing rules": "routing rule",
    Services: "service",
    "Catalogue & knowledge": "catalogue item or article",
  }[tab];
  const secondaryLabel = {
    Organisations: "Primary contact",
    "Contacts & sites": "Organisation",
    "Resolver groups": "Group lead",
    "Users & roles": "Role",
    "Routing rules": "Resolver group",
    Services: "Service owner",
    "Catalogue & knowledge": "Content type",
  }[tab];
  const records =
    tab === "Organisations"
      ? customers
      : tab === "Resolver groups"
        ? groupData
        : tab === "Contacts & sites"
          ? contactData
          : tab === "Users & roles"
            ? accessData
            : tab === "Routing rules"
              ? routingData
              : tab === "Catalogue & knowledge"
                ? contentData
                : serviceData;

  const visibleRecords = records.filter((record) =>
    Object.values(record)
      .join(" ")
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );

  const columns =
    tab === "Organisations"
      ? [
          { key: "name", label: "Customer organisation" },
          { key: "code", label: "Customer code" },
          { key: "contact", label: "Primary contact" },
          { key: "email", label: "Support contact" },
          { key: "sites", label: "Sites" },
          { key: "services", label: "Eligible services" },
          { key: "status", label: "Status" },
        ]
      : tab === "Resolver groups"
        ? [
            { key: "name", label: "Group" },
            { key: "lead", label: "Group lead" },
            { key: "members", label: "Agents" },
            { key: "queue", label: "Open work" },
          ]
        : tab === "Users & roles"
          ? [
              { key: "name", label: "User" },
              { key: "email", label: "Email" },
              { key: "role", label: "Role" },
              { key: "groups", label: "Resolver groups" },
              { key: "status", label: "Status" },
            ]
          : tab === "Routing rules"
            ? [
                { key: "condition", label: "When request matches" },
                { key: "service", label: "Service" },
                { key: "destination", label: "Resolver group" },
                { key: "priority", label: "Default priority" },
                { key: "status", label: "Status" },
              ]
            : tab === "Catalogue & knowledge"
              ? [
                  { key: "name", label: "Name" },
                  { key: "kind", label: "Content type" },
                  { key: "owner", label: "Owner" },
                  { key: "audience", label: "Audience" },
                  { key: "status", label: "Publication status" },
                ]
              : tab === "Contacts & sites"
                ? [
                    { key: "name", label: "Contact" },
                    { key: "organisation", label: "Organisation" },
                    { key: "email", label: "Email" },
                    { key: "role", label: "Role" },
                    { key: "site", label: "Site" },
                    { key: "status", label: "Status" },
                  ]
                : [
                    { key: "name", label: "Service" },
                    { key: "owner", label: "Service owner" },
                    { key: "group", label: "Fulfilment group" },
                    { key: "status", label: "Status" },
                  ];

  function toggleRecord(record) {
    if (tab === "Resolver groups") {
      setGroupData((current) =>
        current.map((group) =>
          group.name === record.name
            ? {
                ...group,
                status: group.status === "Active" ? "Inactive" : "Active",
              }
            : group,
        ),
      );
    } else if (tab === "Contacts & sites") {
      setContactData((current) =>
        current.map((contact) =>
          contact.id === record.id
            ? {
                ...contact,
                status: contact.status === "Active" ? "Inactive" : "Active",
              }
            : contact,
        ),
      );
    } else if (tab === "Services") {
      setServiceData((current) =>
        current.map((service) =>
          service.id === record.id
            ? {
                ...service,
                status: service.status === "Active" ? "Inactive" : "Active",
              }
            : service,
        ),
      );
    } else if (tab === "Users & roles") {
      setAccessData((current) =>
        current.map((user) =>
          user.id === record.id
            ? {
                ...user,
                status: user.status === "Active" ? "Inactive" : "Active",
              }
            : user,
        ),
      );
    } else if (tab === "Routing rules") {
      setRoutingData((current) =>
        current.map((rule) =>
          rule.id === record.id
            ? {
                ...rule,
                status: rule.status === "Active" ? "Inactive" : "Active",
              }
            : rule,
        ),
      );
    } else if (tab === "Catalogue & knowledge") {
      setContentData((current) =>
        current.map((item) =>
          item.id === record.id
            ? {
                ...item,
                status: item.status === "Published" ? "Draft" : "Published",
              }
            : item,
        ),
      );
    } else {
      setCustomers((current) =>
        current.map((customer) =>
          customer.code === record.code
            ? {
                ...customer,
                status: customer.status === "Active" ? "Inactive" : "Active",
              }
            : customer,
        ),
      );
    }
  }

  function createRecord(event) {
    event.preventDefault();
    const name = newName.trim();
    if (!name) return;

    if (tab === "Organisations") {
      const code = `CV-${String(customers.length + 1).padStart(3, "0")}`;
      setCustomers((current) => [
        ...current,
        {
          code,
          name,
          contact: newSecondary.trim() || "Not assigned",
          email: newEmail.trim() || "Not provided",
          sites: 1,
          services: "General assistance",
          status: "Active",
        },
      ]);
    } else if (tab === "Resolver groups") {
      setGroupData((current) => [
        ...current,
        {
          name,
          lead: newSecondary.trim() || "Unassigned",
          members: 0,
          queue: 0,
          status: "Active",
        },
      ]);
    } else if (tab === "Contacts & sites") {
      setContactData((current) => [
        ...current,
        {
          id: `contact-${Date.now()}`,
          name,
          organisation: newSecondary.trim() || "CVTS",
          email: newEmail.trim() || "Not provided",
          role: "Requester",
          site: "Main office",
          status: "Active",
        },
      ]);
    } else if (tab === "Users & roles") {
      setAccessData((current) => [
        ...current,
        {
          id: `USR-${String(current.length + 1).padStart(2, "0")}`,
          name,
          email: newEmail.trim() || "Not provided",
          role: newSecondary.trim() || "Requester",
          groups: "—",
          status: "Active",
        },
      ]);
    } else if (tab === "Routing rules") {
      setRoutingData((current) => [
        ...current,
        {
          id: `ROUTE-${String(current.length + 1).padStart(2, "0")}`,
          condition: name,
          service: "General assistance",
          destination: newSecondary.trim() || "Support",
          priority: "Normal",
          status: "Active",
        },
      ]);
    } else if (tab === "Catalogue & knowledge") {
      setContentData((current) => [
        ...current,
        {
          id: `CAT-${String(current.length + 1).padStart(2, "0")}`,
          name,
          kind: newSecondary.trim() || "Catalogue item",
          owner: "Jordan Davis",
          audience: "CVTS employees",
          status: "Draft",
        },
      ]);
    } else {
      setServiceData((current) => [
        ...current,
        {
          id: `SVC-${String(current.length + 1).padStart(2, "0")}`,
          name,
          owner: newSecondary.trim() || "Unassigned",
          group: "Support",
          status: "Active",
        },
      ]);
    }
    setNewName("");
    setNewEmail("");
    setNewSecondary("");
    setAddOpen(false);
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-7xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              TENANT CONFIGURATION
            </p>
            <h1 className="mt-1 text-xl font-semibold text-[#344554]">
              Administration
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Manage customer records and the teams and services that support
              them.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setAddOpen(true)}
            className={buttonPrimary}
          >
            <Plus size={14} />
            Add {recordLabel}
          </button>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-3">
          {[
            {
              label: "Customer organisations",
              value: customers.length,
              icon: Building2,
            },
            { label: "Resolver groups", value: groupData.length, icon: Users },
            {
              label: "Published services",
              value: serviceData.length,
              icon: BriefcaseBusinessIcon,
            },
          ].map(({ label, value, icon: Icon }) => (
            <section
              key={label}
              className="flex items-center gap-3 rounded-md border border-[#dce5ec] bg-white p-4"
            >
              <span className="flex h-9 w-9 items-center justify-center rounded bg-[#eaf5fc] text-[#1686c7]">
                <Icon size={17} />
              </span>
              <div>
                <p className="text-lg font-semibold leading-none text-[#344554]">
                  {value}
                </p>
                <p className="mt-1 text-[10px] text-slate-500">{label}</p>
              </div>
            </section>
          ))}
        </div>

        <section className="mt-5 overflow-hidden rounded-md border border-[#dce5ec] bg-white">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e8edf1] px-4 pt-3">
            <nav className="flex flex-wrap gap-1">
              {tabs.map((tabName) => (
                <button
                  key={tabName}
                  type="button"
                  onClick={() => {
                    setTab(tabName);
                    setQuery("");
                  }}
                  className={`border-b-2 px-3 py-2.5 text-xs font-semibold ${
                    tab === tabName
                      ? "border-[#1686c7] text-[#087fc3]"
                      : "border-transparent text-slate-500 hover:text-slate-700"
                  }`}
                >
                  {tabName}
                </button>
              ))}
            </nav>
            <label className="mb-2 flex h-8 items-center gap-2 rounded border border-[#dce5ec] px-2.5">
              <Search size={13} className="text-slate-400" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={`Search ${tab.toLowerCase()}...`}
                className="w-40 bg-transparent text-[11px] outline-none placeholder:text-slate-400 sm:w-52"
              />
            </label>
          </div>
          <AdminTable
            columns={columns}
            rows={visibleRecords}
            onToggleStatus={toggleRecord}
          />
          <div className="flex items-center justify-between border-t border-[#edf1f4] px-4 py-3 text-[10px] text-slate-500">
            <span>
              Showing {visibleRecords.length} of {records.length} records
            </span>
            <span className="inline-flex items-center gap-1">
              Customer and tenant data are scoped to this workspace
              <ShieldCheck size={12} className="text-emerald-600" />
            </span>
          </div>
        </section>
      </div>
      {addOpen && (
        <div
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setAddOpen(false);
          }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4"
        >
          <form
            role="dialog"
            aria-modal="true"
            aria-labelledby="admin-add-title"
            onSubmit={createRecord}
            className="w-full max-w-md rounded-md border border-slate-200 bg-white shadow-2xl"
          >
            <div className="border-b border-slate-100 px-5 py-4">
              <p className="text-[10px] font-bold uppercase tracking-wide text-[#1686c7]">
                Tenant administration
              </p>
              <h2
                id="admin-add-title"
                className="mt-1 text-base font-semibold text-[#344554]"
              >
                Add {recordLabel}
              </h2>
            </div>
            <div className="space-y-3 p-5">
              <label className="block text-xs font-semibold text-slate-600">
                {tab === "Organisations"
                  ? "Organisation name"
                  : tab === "Resolver groups"
                    ? "Group name"
                    : tab === "Services"
                      ? "Service name"
                      : tab === "Routing rules"
                        ? "Rule condition"
                        : tab === "Catalogue & knowledge"
                          ? "Item or article title"
                          : tab === "Users & roles"
                            ? "User name"
                            : "Contact name"}
                <input
                  autoFocus
                  required
                  value={newName}
                  onChange={(event) => setNewName(event.target.value)}
                  className={inputClass}
                />
              </label>
              {["Organisations", "Contacts & sites", "Users & roles"].includes(
                tab,
              ) && (
                <label className="block text-xs font-semibold text-slate-600">
                  Contact email
                  <input
                    type="email"
                    value={newEmail}
                    onChange={(event) => setNewEmail(event.target.value)}
                    className={inputClass}
                  />
                </label>
              )}
              <label className="block text-xs font-semibold text-slate-600">
                {secondaryLabel}
                <input
                  value={newSecondary}
                  onChange={(event) => setNewSecondary(event.target.value)}
                  className={inputClass}
                />
              </label>
            </div>
            <div className="flex justify-end gap-2 border-t border-slate-100 px-5 py-3">
              <button
                type="button"
                onClick={() => setAddOpen(false)}
                className="h-9 rounded border border-slate-200 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button type="submit" className={buttonPrimary}>
                <Plus size={13} />
                Save record
              </button>
            </div>
          </form>
        </div>
      )}
    </main>
  );
}

function BriefcaseBusinessIcon() {
  return <Activity size={17} />;
}

const managerGroups = [
  { name: "Support", open: 24, unassigned: 5, sla: 91, workload: 82 },
  { name: "Logistics", open: 17, unassigned: 3, sla: 88, workload: 64 },
  { name: "Sales", open: 12, unassigned: 2, sla: 96, workload: 48 },
  { name: "Refunds", open: 9, unassigned: 1, sla: 84, workload: 34 },
];

const metricCards = [
  {
    title: "Open tickets",
    value: "62",
    change: "+8.4%",
    detail: "vs. last period",
    tone: "blue",
  },
  {
    title: "New this week",
    value: "38",
    change: "+4.2%",
    detail: "vs. last period",
    tone: "violet",
  },
  {
    title: "Avg. resolution",
    value: "6.2h",
    change: "−12%",
    detail: "vs. last period",
    tone: "emerald",
  },
  {
    title: "First response SLA",
    value: "92.4%",
    change: "+2.1%",
    detail: "target 90%",
    tone: "amber",
  },
];

export function ManagerDashboard({ tickets, role = "Group lead / Manager" }) {
  const [period, setPeriod] = useState("Last 7 days");
  const [groupFilter, setGroupFilter] = useState("All groups");
  const [customerFilter, setCustomerFilter] = useState("All customers");

  const unassignedTickets = tickets.filter(
    (ticket) => ticket.agent === "Unassigned",
  );
  const urgentTickets = tickets.filter(
    (ticket) => ticket.priority === "Urgent" || ticket.priority === "High",
  );
  const groupsVisible =
    groupFilter === "All groups"
      ? managerGroups
      : managerGroups.filter((group) => group.name === groupFilter);

  const customerOptions = useMemo(
    () => [...new Set(tickets.map((ticket) => ticket.organization))],
    [tickets],
  );
  const topTickets = tickets
    .filter(
      (ticket) =>
        customerFilter === "All customers" ||
        ticket.organization === customerFilter,
    )
    .slice(0, 6);

  const ages = [
    { label: "0–1 days", count: 28, width: 88, color: "bg-emerald-500" },
    { label: "2–3 days", count: 17, width: 58, color: "bg-sky-500" },
    { label: "4–7 days", count: 10, width: 37, color: "bg-amber-500" },
    { label: "8–14 days", count: 5, width: 20, color: "bg-orange-500" },
    { label: "15+ days", count: 2, width: 10, color: "bg-rose-500" },
  ];

  return (
    <main className="min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-7xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.11em] text-[#1383c6]">
              SERVICE OPERATIONS
            </p>
            <h1 className="mt-1 text-xl font-semibold text-[#344554]">
              {role} workspace
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Review resolver-group workload, ticket queues, and service
              performance.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={customerFilter}
              onChange={(event) => setCustomerFilter(event.target.value)}
              aria-label="Filter by customer"
              className="h-8 rounded border border-[#d6e0e7] bg-white px-2.5 text-[11px] text-slate-600 outline-none focus:border-[#1686c7]"
            >
              <option>All customers</option>
              {customerOptions.map((customer) => (
                <option key={customer}>{customer}</option>
              ))}
            </select>
            <select
              value={groupFilter}
              onChange={(event) => setGroupFilter(event.target.value)}
              aria-label="Filter by group"
              className="h-8 rounded border border-[#d6e0e7] bg-white px-2.5 text-[11px] text-slate-600 outline-none focus:border-[#1686c7]"
            >
              <option>All groups</option>
              {managerGroups.map((group) => (
                <option key={group.name}>{group.name}</option>
              ))}
            </select>
            <select
              value={period}
              onChange={(event) => setPeriod(event.target.value)}
              aria-label="Reporting period"
              className="h-8 rounded border border-[#d6e0e7] bg-white px-2.5 text-[11px] text-slate-600 outline-none focus:border-[#1686c7]"
            >
              <option>Last 7 days</option>
              <option>Last 30 days</option>
              <option>This quarter</option>
            </select>
          </div>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {metricCards.map((metric) => (
            <section
              key={metric.title}
              className="cvts-metric-card rounded-xl border border-[#e1e9ef] bg-white p-4"
            >
              <div className="flex items-start justify-between gap-2">
                <p className="text-xs font-medium text-slate-500">
                  {metric.title}
                </p>
                <span
                  className={`rounded px-1.5 py-0.5 text-[9px] font-bold ${
                    metric.tone === "emerald"
                      ? "bg-emerald-50 text-emerald-700"
                      : "bg-[#edf6fc] text-[#1686c7]"
                  }`}
                >
                  {metric.change}
                </span>
              </div>
              <p className="mt-2 text-2xl font-semibold tracking-tight text-[#344554]">
                {metric.title === "Open tickets"
                  ? Math.max(Number(metric.value), tickets.length)
                  : metric.title === "New this week"
                    ? Math.max(Number(metric.value), tickets.length - 10)
                    : metric.value}
              </p>
              <p className="mt-1 text-[10px] text-slate-400">{metric.detail}</p>
            </section>
          ))}
        </div>

        <div className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1.45fr)_minmax(300px,0.85fr)]">
          <section className="rounded-md border border-[#dce5ec] bg-white p-4 sm:p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-[#3f4f5c]">
                  Ticket inflow &amp; resolution
                </h2>
                <p className="mt-1 text-[10px] text-slate-400">
                  Opened and resolved tickets · {period}
                </p>
              </div>
              <div className="flex gap-3 text-[10px] text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-sm bg-[#1686c7]" /> Opened
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-sm bg-[#6dc5a0]" /> Resolved
                </span>
              </div>
            </div>
            <div className="mt-5 flex h-48 items-end gap-3 border-b border-l border-[#eaf0f4] px-3 pt-3 sm:gap-5 sm:px-5">
              {[
                [19, 12],
                [27, 20],
                [17, 23],
                [35, 25],
                [29, 34],
                [42, 32],
                [31, 38],
              ].map(([opened, resolved], index) => (
                <div
                  key={index}
                  className="flex h-full flex-1 items-end justify-center gap-1"
                  title={`Day ${index + 1}: ${opened} opened, ${resolved} resolved`}
                >
                  <span
                    className="w-3 rounded-t-sm bg-[#1686c7] sm:w-5"
                    style={{ height: `${opened * 2.7}px` }}
                  />
                  <span
                    className="w-3 rounded-t-sm bg-[#6dc5a0] sm:w-5"
                    style={{ height: `${resolved * 2.7}px` }}
                  />
                </div>
              ))}
            </div>
            <div className="ml-7 mt-2 flex justify-between text-[9px] text-slate-400">
              {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((day) => (
                <span key={day}>{day}</span>
              ))}
            </div>
            <p className="mt-3 text-[9px] leading-4 text-slate-400">
              Demo visualization. Production metrics must be calculated from
              ticket history using the approved reporting definitions.
            </p>
          </section>

          <section className="rounded-md border border-[#dce5ec] bg-white p-4 sm:p-5">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-sm font-semibold text-[#3f4f5c]">
                  Backlog by age
                </h2>
                <p className="mt-1 text-[10px] text-slate-400">
                  Open work grouped by elapsed age
                </p>
              </div>
              <Activity size={16} className="text-slate-400" />
            </div>
            <div className="mt-5 space-y-3">
              {ages.map((age) => (
                <div key={age.label}>
                  <div className="mb-1 flex justify-between text-[10px]">
                    <span className="text-slate-500">{age.label}</span>
                    <span className="font-semibold tabular-nums text-slate-600">
                      {age.count}
                    </span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded bg-[#edf2f5]">
                    <div
                      className={`h-full rounded ${age.color}`}
                      style={{ width: `${age.width}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>

        <div className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1.3fr)_minmax(300px,0.9fr)]">
          <section className="overflow-hidden rounded-md border border-[#dce5ec] bg-white">
            <div className="flex items-center justify-between border-b border-[#e8edf1] px-4 py-3">
              <div>
                <h2 className="text-sm font-semibold text-[#3f4f5c]">
                  Group workload
                </h2>
                <p className="mt-1 text-[10px] text-slate-400">
                  Open, unassigned and first response performance
                </p>
              </div>
              <Users size={16} className="text-slate-400" />
            </div>
            <div className="divide-y divide-[#edf1f4]">
              {groupsVisible.map((group) => (
                <div key={group.name} className="px-4 py-3">
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-xs font-semibold text-[#4c5b67]">
                      {group.name}
                    </span>
                    <span className="text-[10px] text-slate-500">
                      {group.open} open · {group.unassigned} unassigned
                    </span>
                  </div>
                  <div className="mt-2 flex items-center gap-3">
                    <div className="h-1.5 flex-1 overflow-hidden rounded bg-[#edf2f5]">
                      <div
                        className="h-full rounded bg-[#55a9d8]"
                        style={{ width: `${group.workload}%` }}
                      />
                    </div>
                    <span className="w-20 text-right text-[10px] text-slate-500">
                      {group.sla}% SLA met
                    </span>
                  </div>
                </div>
              ))}
              {groupsVisible.length === 0 && (
                <p className="p-6 text-center text-xs text-slate-500">
                  No matching groups.
                </p>
              )}
            </div>
          </section>

          <section className="overflow-hidden rounded-md border border-[#dce5ec] bg-white">
            <div className="flex items-center justify-between border-b border-[#e8edf1] px-4 py-3">
              <div>
                <h2 className="text-sm font-semibold text-[#3f4f5c]">
                  Needs attention
                </h2>
                <p className="mt-1 text-[10px] text-slate-400">
                  Unassigned and high-priority tickets
                </p>
              </div>
              <span className="rounded-full bg-orange-50 px-2 py-1 text-[10px] font-semibold text-orange-700">
                {unassignedTickets.length + urgentTickets.length}
              </span>
            </div>
            <div className="divide-y divide-[#edf1f4]">
              {[
                ...unassignedTickets,
                ...urgentTickets.filter(
                  (ticket) => ticket.agent !== "Unassigned",
                ),
              ]
                .slice(0, 5)
                .map((ticket) => (
                  <div
                    key={ticket.id}
                    className="flex items-center gap-2.5 px-4 py-3"
                  >
                    <span
                      className={`h-2 w-2 shrink-0 rounded-full ${
                        ticket.priority === "Urgent"
                          ? "bg-rose-500"
                          : ticket.agent === "Unassigned"
                            ? "bg-amber-500"
                            : "bg-orange-500"
                      }`}
                    />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[11px] font-semibold text-[#4c5b67]">
                        {ticket.title}
                      </p>
                      <p className="mt-0.5 text-[9px] text-slate-400">
                        {ticket.id} · {ticket.agent}
                      </p>
                    </div>
                    <span className="text-[9px] text-slate-400">
                      {ticket.due}
                    </span>
                  </div>
                ))}
            </div>
          </section>
        </div>

        <section className="mt-4 overflow-hidden rounded-md border border-[#dce5ec] bg-white">
          <div className="flex items-center justify-between border-b border-[#e8edf1] px-4 py-3">
            <div>
              <h2 className="text-sm font-semibold text-[#3f4f5c]">
                Ticket overview
              </h2>
              <p className="mt-1 text-[10px] text-slate-400">
                Operational snapshot by customer and priority
              </p>
            </div>
            <span className="inline-flex items-center gap-1 text-[10px] text-slate-400">
              <CalendarDays size={12} /> {period}
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[650px] border-collapse text-left">
              <thead className="bg-[#f7f9fa]">
                <tr>
                  {[
                    "Ticket",
                    "Customer",
                    "Group",
                    "Assignee",
                    "Priority",
                    "Status",
                    "Due",
                  ].map((heading) => (
                    <th
                      key={heading}
                      className="px-4 py-2.5 text-[9px] font-bold uppercase tracking-wide text-slate-500"
                    >
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {topTickets.map((ticket) => (
                  <tr
                    key={ticket.id}
                    className="border-t border-[#edf1f4] text-[10px] text-[#586773]"
                  >
                    <td className="px-4 py-3 font-semibold text-[#1686c7]">
                      {ticket.id}
                    </td>
                    <td className="px-4 py-3">{ticket.organization}</td>
                    <td className="px-4 py-3">{ticket.group}</td>
                    <td className="px-4 py-3">{ticket.agent}</td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1.5">
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${ticket.priority === "Urgent" ? "bg-rose-500" : ticket.priority === "High" ? "bg-orange-500" : "bg-emerald-500"}`}
                        />
                        {ticket.priority}
                      </span>
                    </td>
                    <td className="px-4 py-3">{ticket.status}</td>
                    <td className="px-4 py-3">{ticket.due}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {topTickets.length === 0 && (
              <p className="py-8 text-center text-xs text-slate-500">
                No tickets for this customer.
              </p>
            )}
          </div>
        </section>
        <p className="mt-3 text-[9px] leading-4 text-slate-400">
          Demo reporting data is illustrative. Final metric definitions,
          customer filters, age bands and SLA calculations should follow
          approved CVTS policies.
        </p>
      </div>
    </main>
  );
}
