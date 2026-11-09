import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  Archive,
  Bell,
  BarChart3,
  BookOpen,
  BriefcaseBusiness,
  CalendarDays,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  CircleUserRound,
  ClipboardList,
  FileText,
  Filter,
  Globe2,
  Headphones,
  Home,
  LayoutGrid,
  Megaphone,
  MoreHorizontal,
  Plus,
  Search,
  Settings,
  ShieldAlert,
  Star,
  Ticket,
  Trash2,
  X,
  Users,
} from "lucide-react";
import TicketDetail from "./TicketDetail";
import {
  AdminWorkspace,
  ManagerDashboard,
  RequesterPortal,
} from "./WorkspaceScreens";

const agents = ["Jordan Davis", "Morgan Chen", "Avery Patel", "Riley Thompson"];
const groups = ["Support", "Refunds", "Logistics", "Sales"];

const ticketExamples = [
  {
    title: "Unable to connect to the company VPN",
    requester: "Olivia Rhye",
    organization: "Northstar Health",
    agent: "Jordan Davis",
    group: "Support",
    priority: "High",
    status: "Open",
    due: "Today, 2:30 PM",
    comments: 4,
    channel: "portal",
    color: "bg-blue-500",
  },
  {
    title: "Request access to the finance shared drive",
    requester: "Phoenix Baker",
    organization: "CVTS Finance",
    agent: "Morgan Chen",
    group: "Sales",
    priority: "Normal",
    status: "Pending",
    due: "Tomorrow, 10:00 AM",
    comments: 2,
    channel: "email",
    color: "bg-teal-500",
  },
  {
    title: "Laptop running slowly after latest update",
    requester: "Lana Steiner",
    organization: "Brightpath Logistics",
    agent: "Avery Patel",
    group: "Support",
    priority: "Low",
    status: "Open",
    due: "May 14, 4:00 PM",
    comments: 1,
    channel: "portal",
    color: "bg-violet-500",
  },
  {
    title: "New starter equipment setup - Marcus Lee",
    requester: "Demi Wilkinson",
    organization: "CVTS Human Resources",
    agent: "Riley Thompson",
    group: "Logistics",
    priority: "Normal",
    status: "New",
    due: "May 15, 9:00 AM",
    comments: 3,
    channel: "phone",
    color: "bg-amber-500",
  },
  {
    title: "Monitor not detected by docking station",
    requester: "Candice Wu",
    organization: "Northstar Health",
    agent: "Jordan Davis",
    group: "Support",
    priority: "High",
    status: "Waiting on Customer",
    due: "Today, 5:15 PM",
    comments: 6,
    channel: "email",
    color: "bg-rose-500",
  },
  {
    title: "Install approved project management software",
    requester: "Natali Craig",
    organization: "CVTS Operations",
    agent: "Morgan Chen",
    group: "Sales",
    priority: "Normal",
    status: "Open",
    due: "May 16, 1:00 PM",
    comments: 2,
    channel: "portal",
    color: "bg-emerald-500",
  },
  {
    title: "Email delivery delayed for external recipients",
    requester: "Drew Cano",
    organization: "Brightpath Logistics",
    agent: "Avery Patel",
    group: "Support",
    priority: "Urgent",
    status: "In Progress",
    due: "Today, 12:00 PM",
    comments: 8,
    channel: "email",
    color: "bg-orange-500",
  },
  {
    title: "Request a replacement security key",
    requester: "Andi Lane",
    organization: "CVTS Finance",
    agent: "Unassigned",
    group: "Refunds",
    priority: "Normal",
    status: "New",
    due: "May 18, 11:30 AM",
    comments: 0,
    channel: "portal",
    color: "bg-indigo-500",
  },
  {
    title: "Shared printer showing as offline",
    requester: "Kate Morrison",
    organization: "Northstar Health",
    agent: "Riley Thompson",
    group: "Support",
    priority: "Low",
    status: "Waiting on Third Party",
    due: "May 17, 3:00 PM",
    comments: 5,
    channel: "phone",
    color: "bg-fuchsia-500",
  },
  {
    title: "Set up access to the onboarding portal",
    requester: "Lindsay Walton",
    organization: "CVTS Human Resources",
    agent: "Jordan Davis",
    group: "Logistics",
    priority: "Normal",
    status: "Resolved",
    due: "May 13, 9:30 AM",
    comments: 3,
    channel: "portal",
    color: "bg-cyan-600",
  },
];

const tickets = Array.from({ length: 98 }, (_, index) => {
  const example = ticketExamples[index % ticketExamples.length];
  return {
    ...example,
    id: `#${1048 - index}`,
    created:
      index === 0 ? "Created 12 min ago" : `Created ${index + 1} hours ago`,
  };
});

const TICKET_STORAGE_KEY = "cvts-service-desk-tickets";

function loadTickets() {
  try {
    const savedTickets = window.localStorage.getItem(TICKET_STORAGE_KEY);
    if (!savedTickets) return tickets;

    const parsedTickets = JSON.parse(savedTickets);
    if (!Array.isArray(parsedTickets)) {
      throw new Error("Saved ticket data must be an array.");
    }
    return parsedTickets;
  } catch (error) {
    console.error("Unable to load saved tickets from browser storage.", error);
    return tickets;
  }
}

const ticketViews = [
  { label: "All Pending Tickets", filter: "pending" },
  { label: "All Resolution Overdue Tickets", filter: "overdue" },
  { label: "All Response Overdue Tickets", filter: "response" },
  { label: "All Tickets", filter: "all", active: true },
  { label: "All Tickets Resolution Due Today", filter: "due" },
  { label: "All Unassigned Tickets Pending", filter: "unassigned" },
  { label: "All Unsolved Tickets", filter: "unsolved" },
  { label: "My Pending Tickets", filter: "pending" },
  { label: "My Resolution Tickets", filter: "resolved" },
  { label: "My Resolution Overdue Tickets", filter: "overdue" },
  { label: "My Response Overdue Tickets", filter: "response" },
  { label: "My Response Due Today", filter: "due" },
];

const workspaceRoles = {
  Requester: {
    identity: "Olivia Rhye",
    initials: "OR",
    home: "Home",
    nav: [
      { label: "Home", icon: Home },
      { label: "My tickets", icon: Ticket },
      { label: "Knowledge Base", icon: BookOpen },
    ],
  },
  "Service desk agent": {
    identity: "Jordan Davis",
    initials: "JD",
    home: "Dashboard",
    nav: [
      { label: "Dashboard", icon: LayoutGrid },
      { label: "Tickets", icon: Ticket },
      { label: "Knowledge Base", icon: BookOpen },
    ],
  },
  "Group lead / Manager": {
    identity: "Jordan Davis",
    initials: "JD",
    home: "Manager",
    nav: [
      { label: "Manager", icon: BarChart3 },
      { label: "Tickets", icon: Ticket },
    ],
  },
  Administrator: {
    identity: "Morgan Chen",
    initials: "MC",
    home: "Admin",
    nav: [{ label: "Admin", icon: Settings }],
  },
};

const statusStyles = {
  New: "border-amber-300 bg-amber-50 text-amber-700",
  Open: "border-violet-300 bg-violet-50 text-violet-700",
  Pending: "border-blue-300 bg-blue-50 text-blue-700",
  "In Progress": "border-sky-300 bg-sky-50 text-sky-700",
  "Waiting on Customer": "border-orange-300 bg-orange-50 text-orange-700",
  "Waiting on Third Party": "border-fuchsia-300 bg-fuchsia-50 text-fuchsia-700",
  Resolved: "border-emerald-300 bg-emerald-50 text-emerald-700",
  Closed: "border-emerald-300 bg-emerald-50 text-emerald-700",
};

const ticketBoardColumns = [
  {
    label: "Open",
    statuses: ["New", "Open", "In Progress"],
    accent: "border-t-sky-500",
    badge: "bg-sky-50 text-sky-700",
  },
  {
    label: "On Hold",
    statuses: ["Pending", "Waiting on Customer", "Waiting on Third Party"],
    accent: "border-t-orange-400",
    badge: "bg-orange-50 text-orange-700",
  },
  {
    label: "Resolved",
    statuses: ["Resolved"],
    accent: "border-t-emerald-500",
    badge: "bg-emerald-50 text-emerald-700",
  },
  {
    label: "Closed",
    statuses: ["Closed"],
    accent: "border-t-slate-400",
    badge: "bg-slate-100 text-slate-600",
  },
];

const priorityDot = {
  Urgent: "bg-red-500",
  High: "bg-orange-500",
  Normal: "bg-emerald-500",
  Low: "bg-slate-400",
};

function initials(name) {
  return name
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

function TicketRow({ ticket, selected, onSelect, onOpen, onUpdate }) {
  const ChannelIcon =
    ticket.channel === "email"
      ? FileText
      : ticket.channel === "phone"
        ? Headphones
        : Ticket;

  return (
    <article
      data-selected={selected}
      className="cvts-ticket-card overflow-hidden rounded-xl border border-[#e2eaf0] bg-white transition hover:border-[#c7d9e8] hover:shadow-[0_10px_28px_rgba(20,58,82,0.09)]"
    >
      <div className="flex min-w-0 items-start gap-3 px-3.5 py-3 sm:items-center sm:px-4">
        <input
          type="checkbox"
          aria-label={`Select ticket ${ticket.id}`}
          checked={selected}
          onChange={() => onSelect(ticket.id)}
          className="mt-1 h-4 w-4 shrink-0 rounded border-slate-300 text-[#1487cf] focus:ring-[#1487cf] sm:mt-0"
        />
        <span
          className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-white shadow-sm ${ticket.color}`}
        >
          <ChannelIcon size={15} strokeWidth={2.2} />
        </span>
        <div className="min-w-0 flex-1">
          <button
            type="button"
            onClick={() => onOpen(ticket)}
            className="block max-w-full truncate text-left text-[15px] font-semibold text-[#3c4856] transition hover:text-[#087ec1]"
          >
            {ticket.title}
          </button>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[#7a8793]">
            <span>{ticket.id}</span>
            <span className="hidden h-3 border-l border-slate-200 sm:block" />
            <span className="inline-flex items-center gap-1">
              <BriefcaseBusiness size={12} />
              {ticket.organization}
            </span>
            <span className="hidden h-3 border-l border-slate-200 md:block" />
            <span className="inline-flex items-center gap-1">
              <CircleUserRound size={12} />
              {ticket.requester}
            </span>
            <span className="hidden h-3 border-l border-slate-200 lg:block" />
            <span className="inline-flex items-center gap-1">
              <Activity size={12} />
              {ticket.created}
            </span>
          </div>
        </div>
        <div className="hidden shrink-0 items-center gap-2 text-xs text-slate-400 sm:flex">
          {ticket.comments > 0 && (
            <span
              aria-label={`${ticket.comments} comments`}
              className="inline-flex items-center gap-1 rounded px-1.5 py-1"
            >
              <FileText size={13} />
              {ticket.comments}
            </span>
          )}
          <button
            type="button"
            aria-label={`More actions for ${ticket.id}`}
            className="rounded p-1.5 hover:bg-slate-100 hover:text-slate-700"
          >
            <MoreHorizontal size={17} />
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-[#edf1f4] px-3.5 py-2.5 pl-[3.65rem] sm:pl-[4.15rem]">
        <label className="flex min-w-[110px] items-center gap-1.5 text-xs text-[#657482]">
          <span className="sr-only">Group</span>
          <LayoutGrid size={13} className="shrink-0 text-[#8997a3]" />
          <select
            value={ticket.group}
            onChange={(event) =>
              onUpdate(ticket.id, "group", event.target.value)
            }
            className="max-w-[100px] cursor-pointer appearance-none truncate bg-transparent pr-0.5 font-medium outline-none hover:text-[#1686c7]"
          >
            {groups.map((group) => (
              <option key={group}>{group}</option>
            ))}
          </select>
          <ChevronDown size={12} className="shrink-0" />
        </label>
        <label className="flex min-w-[125px] items-center gap-1.5 text-xs text-[#657482]">
          <span className="sr-only">Assigned agent</span>
          <Headphones size={14} className="shrink-0 text-[#8997a3]" />
          <select
            value={ticket.agent}
            onChange={(event) =>
              onUpdate(ticket.id, "agent", event.target.value)
            }
            className="max-w-[120px] cursor-pointer appearance-none truncate bg-transparent font-medium outline-none hover:text-[#1686c7]"
          >
            {ticket.agent === "Unassigned" && <option>Unassigned</option>}
            {agents.map((agent) => (
              <option key={agent}>{agent}</option>
            ))}
          </select>
          <ChevronDown size={12} className="shrink-0" />
        </label>
        <span className="inline-flex items-center gap-1.5 text-xs text-[#657482]">
          <span
            className={`h-2 w-2 rounded-[2px] ${priorityDot[ticket.priority]}`}
          />
          {ticket.priority}
          <ChevronDown size={12} className="text-[#8997a3]" />
        </span>
        <span className="inline-flex items-center gap-1.5 text-xs text-[#73818d]">
          <Clock3Icon />
          {ticket.due}
          <ChevronDown size={12} className="text-[#8997a3]" />
        </span>
        <label className="ml-auto">
          <span className="sr-only">Status</span>
          <select
            value={ticket.status}
            onChange={(event) =>
              onUpdate(ticket.id, "status", event.target.value)
            }
            className={`h-7 cursor-pointer appearance-none rounded border px-2.5 pr-6 text-xs font-semibold outline-none transition hover:brightness-[0.98] ${statusStyles[ticket.status]}`}
          >
            {Object.keys(statusStyles).map((status) => (
              <option key={status}>{status}</option>
            ))}
          </select>
        </label>
      </div>
    </article>
  );
}

function TicketBoardCard({ ticket, selected, onSelect, onOpen, onUpdate }) {
  const ChannelIcon =
    ticket.channel === "email"
      ? FileText
      : ticket.channel === "phone"
        ? Headphones
        : Ticket;

  return (
    <article
      data-selected={selected}
      className="cvts-ticket-card rounded-lg border border-[#e2eaf0] bg-white p-3 transition hover:border-[#c7d9e8] hover:shadow-[0_8px_20px_rgba(20,58,82,0.08)]"
    >
      <div className="flex items-start gap-2.5">
        <input
          type="checkbox"
          aria-label={`Select ticket ${ticket.id}`}
          checked={selected}
          onChange={() => onSelect(ticket.id)}
          className="mt-1 h-4 w-4 shrink-0 rounded border-slate-300 text-[#1487cf] focus:ring-[#1487cf]"
        />
        <span
          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-white ${ticket.color}`}
          aria-hidden="true"
        >
          <ChannelIcon size={14} strokeWidth={2.2} />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[10px] font-semibold text-[#87939e]">
              {ticket.id}
            </span>
            <button
              type="button"
              aria-label={`Open ticket ${ticket.id}`}
              onClick={() => onOpen(ticket)}
              className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <MoreHorizontal size={16} />
            </button>
          </div>
          <button
            type="button"
            onClick={() => onOpen(ticket)}
            className="mt-1 block w-full text-left text-[13px] font-semibold leading-5 text-[#3c4856] hover:text-[#087ec1]"
          >
            {ticket.title}
          </button>
        </div>
      </div>

      <div className="mt-3 space-y-1.5 pl-[2.55rem] text-[11px] text-[#75828e]">
        <p className="truncate font-medium text-[#52606c]">{ticket.requester}</p>
        <p className="truncate">{ticket.organization}</p>
        <p className="flex items-center gap-1.5">
          <Activity size={12} className="shrink-0" />
          {ticket.created}
        </p>
      </div>

      <div className="mt-3 flex items-center justify-between gap-2 border-t border-[#edf1f4] pt-2.5">
        <span className="inline-flex min-w-0 items-center gap-1.5 truncate text-[11px] text-[#657482]">
          <span className={`h-2 w-2 shrink-0 rounded-full ${priorityDot[ticket.priority]}`} />
          {ticket.priority}
          <span className="ml-1 truncate text-[#8997a3]">{ticket.agent}</span>
        </span>
        <label>
          <span className="sr-only">Status for {ticket.id}</span>
          <select
            value={ticket.status}
            onChange={(event) =>
              onUpdate(ticket.id, "status", event.target.value)
            }
            className={`max-w-[115px] cursor-pointer rounded-full border px-2 py-1 text-[10px] font-semibold outline-none ${statusStyles[ticket.status]}`}
          >
            {Object.keys(statusStyles).map((status) => (
              <option key={status}>{status}</option>
            ))}
          </select>
        </label>
      </div>
    </article>
  );
}

function Clock3Icon() {
  return <CalendarDays size={13} className="text-[#8997a3]" />;
}

function ServiceDeskDashboard({ tickets, onOpenTicket, onViewTickets }) {
  const openTickets = tickets.filter(
    (ticket) => !["Resolved", "Closed"].includes(ticket.status),
  );
  const pendingTickets = tickets.filter((ticket) =>
    ["Pending", "Waiting on Customer", "Waiting on Third Party"].includes(
      ticket.status,
    ),
  );
  const urgentTickets = tickets.filter(
    (ticket) => ticket.priority === "Urgent" || ticket.priority === "High",
  );
  const resolvedToday = tickets.filter((ticket) =>
    ["Resolved", "Closed"].includes(ticket.status),
  ).length;
  const queue = openTickets.slice(0, 5);
  const maxPulse = Math.max(...[18, 24, 20, 32, 27, 38, 31, 35, 29, 22, 18], 1);
  const pulse = [18, 24, 20, 32, 27, 38, 31, 35, 29, 22, 18];

  const metrics = [
    { label: "Active conversations", value: openTickets.length, tone: "blue" },
    { label: "Queue wait time", value: "2m 18s", tone: "violet" },
    { label: "Agents online", value: "8", tone: "cyan" },
    { label: "SLA health", value: "94.2%", tone: "green" },
  ];

  return (
    <main className="cvts-command-dashboard min-h-0 flex-1 overflow-y-auto bg-[#f3f6f8] p-4 text-[#26384a] sm:p-6 lg:p-7">
      <div className="mx-auto max-w-[1500px]">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-[#8b7bff]">
              COMMAND CENTER
            </p>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight text-white">
              Good morning, Jordan
            </h1>
            <p className="mt-1 text-xs text-slate-400">
              Here&apos;s what&apos;s happening across your service desk today.
            </p>
          </div>
          <button
            type="button"
            onClick={onViewTickets}
            className="inline-flex h-9 items-center gap-2 rounded-lg bg-[#7667f4] px-3.5 text-xs font-semibold text-white shadow-[0_8px_24px_rgba(118,103,244,0.24)] transition hover:bg-[#887afa]"
          >
            <Ticket size={14} />
            Open ticket queue
          </button>
        </div>

        <section className="grid overflow-hidden rounded-xl border border-[#202337] bg-[#0d101c] sm:grid-cols-2 xl:grid-cols-4">
          {metrics.map((metric, index) => (
            <div
              key={metric.label}
              className={`relative p-4 ${index > 0 ? "border-t border-[#202337] sm:border-l sm:border-t-0" : ""}`}
            >
              <p className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                {metric.label}
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-white">
                {metric.value}
              </p>
              <div className="mt-3 flex h-5 items-end gap-1">
                {[3, 5, 4, 8, 6, 10, 7].map((height, barIndex) => (
                  <span
                    key={barIndex}
                    className={`w-3 rounded-sm ${
                      metric.tone === "green"
                        ? "bg-emerald-400/60"
                        : metric.tone === "violet"
                          ? "bg-violet-400/60"
                          : "bg-sky-400/60"
                    }`}
                    style={{ height: `${height + (index * 2) % 5}px` }}
                  />
                ))}
              </div>
            </div>
          ))}
        </section>

        <section className="mt-4 rounded-xl border border-[#202337] bg-[#151725] p-4 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-100">
                Ticket pulse <span className="font-normal text-slate-500">— Last 24 hours</span>
              </h2>
              <p className="mt-1 text-[10px] text-slate-500">Incoming volume and current queue health</p>
            </div>
            <div className="flex gap-4 text-[10px] text-slate-400">
              <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-sky-400" />Incoming</span>
              <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-emerald-400" />Resolved</span>
            </div>
          </div>
          <div className="mt-4 h-28 border-b border-[#292c3c]">
            <svg viewBox="0 0 100 35" preserveAspectRatio="none" className="h-full w-full">
              <defs>
                <linearGradient id="pulse-fill" x1="0" x2="0" y1="0" y2="1">
                  <stop offset="0%" stopColor="#279df5" stopOpacity="0.28" />
                  <stop offset="100%" stopColor="#279df5" stopOpacity="0" />
                </linearGradient>
              </defs>
              <path d={`M0,${35 - pulse[0] / maxPulse * 25} ${pulse.map((value, index) => `L${index * 10},${35 - (value / maxPulse) * 25}`).join(" ")} L100,35 L0,35 Z`} fill="url(#pulse-fill)" />
              <polyline points={pulse.map((value, index) => `${index * 10},${35 - (value / maxPulse) * 25}`).join(" ")} fill="none" stroke="#279df5" strokeWidth="0.55" />
            </svg>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-5">
            {[
              ["New", tickets.filter((ticket) => ticket.status === "New").length, "border-sky-400"],
              ["In Progress", tickets.filter((ticket) => ticket.status === "In Progress" || ticket.status === "Open").length, "border-violet-400"],
              ["Pending", pendingTickets.length, "border-amber-400"],
              ["Resolved Today", resolvedToday, "border-emerald-400"],
              ["SLA Risk", urgentTickets.length, "border-rose-400"],
            ].map(([label, value, accent]) => (
              <button key={label} type="button" onClick={onViewTickets} className={`rounded-lg border-l-2 ${accent} bg-[#1b1d2c] px-3 py-2 text-left transition hover:bg-[#23263a]`}>
                <p className="text-lg font-semibold tabular-nums text-white">{value}</p>
                <p className="text-[10px] text-slate-500">{label}</p>
              </button>
            ))}
          </div>
        </section>

        <div className="mt-4 grid gap-4 xl:grid-cols-[1.05fr_0.95fr]">
          <section className="rounded-xl border border-[#202337] bg-[#151725] p-4 sm:p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-100">My queue</h2>
              <button type="button" onClick={onViewTickets} className="text-[11px] font-semibold text-[#8d81ff] hover:text-white">View all</button>
            </div>
            <div className="mt-3 divide-y divide-[#242738]">
              {queue.map((ticket) => (
                <button key={ticket.id} type="button" onClick={() => onOpenTicket(ticket)} className="flex w-full items-center gap-3 py-3 text-left transition hover:bg-white/[0.03]">
                  <span className={`h-2 w-2 shrink-0 rounded-full ${priorityDot[ticket.priority]}`} />
                  <span className="min-w-0 flex-1 truncate text-xs font-medium text-slate-200">{ticket.title}</span>
                  <span className="shrink-0 text-[10px] text-slate-500">{ticket.id}</span>
                  <span className={`hidden rounded-full px-2 py-1 text-[10px] font-semibold sm:inline-flex ${ticket.status === "Waiting on Customer" ? "bg-amber-400/10 text-amber-300" : "bg-sky-400/10 text-sky-300"}`}>{ticket.status}</span>
                </button>
              ))}
            </div>
          </section>

          <section className="rounded-xl border border-[#202337] bg-[#151725] p-4 sm:p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-100">Team status</h2>
              <span className="inline-flex items-center gap-1.5 text-[10px] text-emerald-300"><span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />Live</span>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3">
              {[
                ["JD", "Jordan Davis", 8, "emerald"],
                ["MC", "Morgan Chen", 12, "emerald"],
                ["AP", "Avery Patel", 14, "amber"],
                ["RT", "Riley Thompson", 9, "emerald"],
                ["OR", "Olivia Rhye", 6, "emerald"],
                ["LW", "Lindsay Walton", 11, "amber"],
              ].map(([initials, name, count, tone]) => (
                <div key={name} className="rounded-lg bg-[#1b1d2c] p-2.5">
                  <div className="flex items-center gap-2">
                    <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#2b2e44] text-[9px] font-bold text-slate-300">{initials}</span>
                    <span className="min-w-0 truncate text-[11px] font-medium text-slate-300">{name}</span>
                  </div>
                  <p className={`mt-2 text-[10px] ${tone === "amber" ? "text-amber-300" : "text-emerald-300"}`}><span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-current" />{count} tickets</p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}

export default function AppLayout() {
  const [workspaceRole, setWorkspaceRole] = useState("Service desk agent");
  const [activeSection, setActiveSection] = useState("Dashboard");
  const [activeView, setActiveView] = useState("All Tickets");
  const [query, setQuery] = useState("");
  const [viewQuery, setViewQuery] = useState("");
  const [selected, setSelected] = useState([]);
  const [sortOrder, setSortOrder] = useState("Created - Descending");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [viewSidebarOpen, setViewSidebarOpen] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);
  const [detailTicket, setDetailTicket] = useState(null);
  const [ticketData, setTicketData] = useState(loadTickets);
  const [ticketLayout, setTicketLayout] = useState("board");
  const [notice, setNotice] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [newRequester, setNewRequester] = useState("");
  const [ticketPage, setTicketPage] = useState(0);
  const pageSize = 20;
  const currentRole = workspaceRoles[workspaceRole];
  const isRequester = workspaceRole === "Requester";
  const canCreateTickets =
    workspaceRole !== "Requester" && workspaceRole !== "Administrator";

  useEffect(() => {
    try {
      window.localStorage.setItem(TICKET_STORAGE_KEY, JSON.stringify(ticketData));
    } catch (error) {
      console.error("Unable to save tickets to browser storage.", error);
      setNotice("Could not save changes in this browser.");
    }
  }, [ticketData]);

  useEffect(() => {
    if (!notice) return undefined;
    const timeout = window.setTimeout(() => setNotice(""), 3500);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  function changeWorkspaceRole(role) {
    setWorkspaceRole(role);
    setActiveSection(workspaceRoles[role].home);
    setDetailTicket(null);
    setCreateOpen(false);
    setFiltersOpen(false);
  }

  const filteredTickets = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    let result = ticketData.filter((ticket) =>
      [
        ticket.id,
        ticket.title,
        ticket.requester,
        ticket.organization,
        ticket.agent,
        ticket.status,
      ]
        .join(" ")
        .toLowerCase()
        .includes(normalizedQuery),
    );

    if (activeView.includes("Pending")) {
      result = result.filter((ticket) =>
        ["Pending", "Waiting on Customer", "Waiting on Third Party"].includes(
          ticket.status,
        ),
      );
    } else if (activeView.includes("Unassigned")) {
      result = result.filter((ticket) => ticket.agent === "Unassigned");
    } else if (activeView.includes("Unsolved")) {
      result = result.filter(
        (ticket) => ticket.status !== "Resolved" && ticket.status !== "Closed",
      );
    } else if (activeView.includes("Resolution Tickets")) {
      result = result.filter((ticket) => ticket.status === "Resolved");
    }

    if (sortOrder === "Created - Ascending") return [...result].reverse();
    if (sortOrder === "Priority") {
      const rank = { Urgent: 0, High: 1, Normal: 2, Low: 3 };
      return [...result].sort((a, b) => rank[a.priority] - rank[b.priority]);
    }
    return result;
  }, [activeView, query, sortOrder, ticketData]);

  const visibleViews = ticketViews.filter((view) =>
    view.label.toLowerCase().includes(viewQuery.trim().toLowerCase()),
  );
  const pageCount = Math.max(1, Math.ceil(filteredTickets.length / pageSize));
  const currentPage = Math.min(ticketPage, pageCount - 1);
  const currentPageTickets = filteredTickets.slice(
    currentPage * pageSize,
    (currentPage + 1) * pageSize,
  );
  const allSelected =
    currentPageTickets.length > 0 &&
    currentPageTickets.every((ticket) => selected.includes(ticket.id));

  function toggleTicket(id) {
    setSelected((current) =>
      current.includes(id)
        ? current.filter((ticketId) => ticketId !== id)
        : [...current, id],
    );
  }

  function toggleAll() {
    setSelected((current) =>
      allSelected
        ? current.filter(
            (id) => !currentPageTickets.some((ticket) => ticket.id === id),
          )
        : [
            ...new Set([
              ...current,
              ...currentPageTickets.map((ticket) => ticket.id),
            ]),
          ],
    );
  }

  function updateTicket(id, key, value) {
    setTicketData((current) =>
      current.map((ticket) =>
        ticket.id === id
          ? key === "agent" && ticket.agent !== value
            ? {
                ...ticket,
                agent: value,
                timeline: [
                  ...(ticket.timeline ?? []),
                  {
                    id: `assignment-${Date.now()}`,
                    kind: "system",
                    text: `${currentRole.identity} assigned this ticket from ${ticket.agent} to ${value}.`,
                    time: new Date().toLocaleString(),
                  },
                ],
              }
            : { ...ticket, [key]: value }
          : ticket,
      ),
    );
    if (key === "agent") {
      setNotice(
        value === "Unassigned"
          ? `Ticket ${id} unassigned.`
          : `Ticket ${id} assigned to ${value}.`,
      );
    }
  }

  function createTicket(event) {
    event.preventDefault();
    const requester = newRequester.trim();
    if (!newTitle.trim() || !requester) return;
    const nextTicket = {
      ...ticketExamples[0],
      id: `#${1048 + ticketData.length}`,
      title: newTitle.trim(),
      requester,
      organization: "CVTS",
      agent: "Unassigned",
      status: "New",
      created: "Created just now",
      comments: 0,
      color: "bg-sky-500",
    };
    setTicketData((current) => [nextTicket, ...current]);
    setNewTitle("");
    setNewRequester("");
    setCreateOpen(false);
  }

  function submitPortalTicket(values) {
    const nextTicket = {
      ...ticketExamples[0],
      id: `#${1048 + ticketData.length}`,
      title: values.title,
      requester: "Olivia Rhye",
      organization: "Northstar Health",
      agent: "Unassigned",
      group: "Support",
      priority: values.priority,
      status: "New",
      due: "Awaiting triage",
      comments: 0,
      channel: "portal",
      color: "bg-sky-500",
      created: "Created just now",
      updated: "Just now",
      type: values.type,
      service: values.service,
      description: values.description,
      attachment: values.attachment,
      publicUpdates: [
        {
          author: "Olivia Rhye",
          text: values.description,
          time: "Just now",
          attachment: values.attachment,
        },
        {
          author: "CVTS Service Desk",
          text: "Your request has been received and routed to the triage team.",
          time: "Just now",
        },
      ],
    };
    setTicketData((current) => [nextTicket, ...current]);
    return nextTicket;
  }

  function updatePortalTicket(ticket, message, attachment = "") {
    setTicketData((current) =>
      current.map((existing) =>
        existing.id === ticket.id
          ? {
              ...existing,
              status: ticket.status ?? existing.status,
              publicUpdates: [
                ...(existing.publicUpdates ?? []),
                {
                  author: "Olivia Rhye",
                  text: message,
                  time: "Just now",
                  attachment,
                },
              ],
              updated: "Just now",
            }
          : existing,
      ),
    );
  }

  const requesterTickets = ticketData.filter(
    (ticket) => ticket.requester === "Olivia Rhye",
  );

  function openDetail(ticket) {
    const detailStatus =
      ticket.status === "Open"
        ? "InProgress"
        : ticket.status === "Pending"
          ? "Triage"
          : ticket.status === "New"
            ? "New"
            : ticket.status === "In Progress"
              ? "InProgress"
              : ticket.status;
    setDetailTicket({
      id: ticket.id,
      title: ticket.title,
      requester: ticket.requester,
      organization: ticket.organization,
      agent: ticket.agent,
      group: ticket.group,
      status: detailStatus,
      priority: ticket.priority,
      timeline: ticket.timeline ?? [],
    });
  }

  if (detailTicket) {
    return (
      <>
        {notice && (
          <div
            role="status"
            className="fixed right-5 top-5 z-50 rounded-lg bg-slate-900 px-4 py-3 text-sm font-medium text-white shadow-lg"
          >
            {notice}
          </div>
        )}
        <TicketDetail
          ticket={detailTicket}
          actor={currentRole.identity}
          onBack={() => setDetailTicket(null)}
          onTicketChange={(updated) => {
            const previousTicket = ticketData.find(
              (ticket) => ticket.id === updated.id,
            );
            setTicketData((current) =>
              current.map((ticket) =>
                ticket.id === updated.id
                  ? {
                      ...ticket,
                      title: updated.title,
                      agent: updated.agent,
                      group: updated.group,
                      status:
                        updated.status === "InProgress"
                          ? "In Progress"
                          : updated.status,
                      priority: updated.priority ?? ticket.priority,
                      impact: updated.impact,
                      urgency: updated.urgency,
                      timeline: updated.timeline,
                    }
                  : ticket,
              ),
            );
            if (previousTicket && previousTicket.agent !== updated.agent) {
              setNotice(
                updated.agent === "Unassigned"
                  ? `Ticket ${updated.id} unassigned.`
                  : `Ticket ${updated.id} assigned to ${updated.agent}.`,
              );
            }
          }}
        />
      </>
    );
  }

  return (
    <div className="flex h-screen min-h-[600px] overflow-hidden bg-[#f3f6f8] font-sans text-[#394754]">
      {notice && (
        <div
          role="status"
          className="fixed right-5 top-5 z-50 rounded-lg bg-slate-900 px-4 py-3 text-sm font-medium text-white shadow-lg"
        >
          {notice}
        </div>
      )}
      <aside
        aria-label="Main navigation"
        className="cvts-sidebar z-30 flex w-[220px] shrink-0 flex-col px-3 py-4 text-white"
      >
        <button
          type="button"
          aria-label="CVTS Service Desk home"
          onClick={() => setActiveSection(currentRole.home)}
          className="mb-7 flex w-full items-center gap-3 rounded-xl px-2 py-1 text-left"
        >
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#9e8cff] to-[#6254e8] text-[11px] font-black tracking-[-0.08em] shadow-[0_8px_24px_rgba(118,103,244,0.28)]">CV</span>
          <span>
            <span className="block text-sm font-bold tracking-tight">HelpDesk</span>
            <span className="block text-[10px] text-slate-400">Support Platform</span>
          </span>
        </button>
        <nav className="flex w-full flex-1 flex-col gap-1.5">
          {currentRole.nav.map(({ label, icon: Icon }) => {
            const active = activeSection === label;
            return (
              <button
                key={label}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => setActiveSection(label)}
                title={label}
                className={`cvts-nav-item relative flex h-10 w-full items-center gap-3 rounded-lg px-3 text-xs font-medium transition ${
                  active
                    ? "is-active bg-[#2b2c45] text-white"
                    : "text-slate-400 hover:bg-white/[0.07] hover:text-white"
                }`}
              >
                <Icon size={16} strokeWidth={1.9} />
                <span>{label}</span>
              </button>
            );
          })}
          <div className="my-4 w-full border-t border-white/10" />
          <p className="px-3 text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">Workspace</p>
          <button type="button" onClick={() => setActiveSection("Tickets")} className="mt-2 flex h-10 w-full items-center gap-3 rounded-lg px-3 text-xs font-medium text-slate-400 transition hover:bg-white/[0.07] hover:text-white">
            <ClipboardList size={16} />
            All ticket views
          </button>
        </nav>
        <button
          type="button"
          aria-label={`Demo identity: ${currentRole.identity}`}
          className="mt-2 flex w-full items-center gap-3 rounded-lg border-t border-white/10 px-2 pt-4 text-left"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-[#fbbf9d] to-[#fb7185] text-[10px] font-bold text-white">{currentRole.initials}</span>
          <span className="min-w-0">
            <span className="block truncate text-xs font-semibold">{currentRole.identity}</span>
            <span className="block text-[10px] text-slate-500">{workspaceRole}</span>
          </span>
        </button>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="cvts-topbar z-20 flex h-[62px] shrink-0 items-center justify-between gap-3 border-b border-[#e5ebef] bg-white px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            {activeSection === "Tickets" && (
              <button
                type="button"
                aria-label={viewSidebarOpen ? "Hide views" : "Show views"}
                onClick={() => setViewSidebarOpen((open) => !open)}
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-slate-500 hover:bg-slate-100 md:hidden"
              >
                <LayoutGrid size={17} />
              </button>
            )}
            <h1 className="truncate text-[15px] font-semibold tracking-[-0.02em] text-[#26384a] sm:text-base">
              {activeSection === "Tickets"
                ? activeView
                : activeSection === "Dashboard"
                  ? "Command Center"
                  : activeSection === "Home"
                  ? "Self-service portal"
                  : activeSection === "Admin"
                    ? "Administration"
                    : activeSection === "Manager"
                      ? "Group lead & manager dashboard"
                      : activeSection}
            </h1>
            {activeSection === "Tickets" && (
              <button
                type="button"
                aria-label="Refresh tickets"
                className="hidden text-slate-400 transition hover:text-[#1686c7] sm:block"
              >
                <Activity size={17} />
              </button>
            )}
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <label className="flex h-8 max-w-[150px] items-center gap-1.5 rounded-lg border border-[#e2e9ef] bg-[#f7f9fb] px-2 sm:h-9 sm:max-w-none sm:gap-2 sm:px-3">
              <Users size={14} className="shrink-0 text-[#1686c7]" />
              <span className="sr-only">Demo workspace role (not sign in)</span>
              <select
                aria-label="Demo workspace role (not sign in)"
                value={workspaceRole}
                onChange={(event) => changeWorkspaceRole(event.target.value)}
                className="max-w-[116px] cursor-pointer truncate bg-transparent text-[10px] font-semibold text-[#47586a] outline-none sm:max-w-[190px] sm:text-[11px]"
              >
                {Object.keys(workspaceRoles).map((role) => (
                  <option key={role}>{role}</option>
                ))}
              </select>
            </label>
            {activeSection === "Tickets" && (
              <label className="hidden h-9 items-center gap-2 rounded-lg border border-[#e2e9ef] bg-[#f7f9fb] px-3 transition focus-within:border-sky-300 focus-within:bg-white focus-within:ring-4 focus-within:ring-sky-50 sm:flex">
                <Search size={15} className="text-slate-400" />
                <input
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  type="search"
                  aria-label="Search tickets"
                  placeholder="Search"
                  className="w-24 bg-transparent text-xs outline-none placeholder:text-slate-400 md:w-36"
                />
                <button
                  type="button"
                  onClick={() => setFiltersOpen((open) => !open)}
                  aria-label="Toggle search filters"
                  className="border-l border-slate-200 pl-2 text-slate-400 hover:text-[#1686c7]"
                >
                  <Filter size={14} />
                </button>
              </label>
            )}
            {canCreateTickets && (
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                className="inline-flex h-9 items-center gap-2 rounded-lg bg-gradient-to-r from-[#087ec4] to-[#1268d5] px-3.5 text-xs font-semibold text-white shadow-[0_5px_14px_rgba(18,104,213,0.2)] transition hover:-translate-y-px hover:shadow-[0_8px_18px_rgba(18,104,213,0.25)]"
              >
                Create <ChevronDown size={13} />
              </button>
            )}
            <button
              type="button"
              aria-label="Help"
              className="hidden h-8 w-8 items-center justify-center rounded text-slate-500 hover:bg-slate-100 sm:flex"
            >
              <CircleHelp size={17} />
            </button>
            <button
              type="button"
              aria-label="Announcements"
              className="hidden h-8 w-8 items-center justify-center rounded text-slate-500 hover:bg-slate-100 sm:flex"
            >
              <Megaphone size={16} />
            </button>
            <button
              type="button"
              aria-label="Notifications"
              className="relative flex h-8 w-8 items-center justify-center rounded text-slate-500 hover:bg-slate-100"
            >
              <Bell size={16} />
              <span className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-orange-500" />
            </button>
            {!isRequester && (
              <button
                type="button"
                aria-label={`Workspace profile for ${currentRole.identity}`}
                className="flex h-8 w-8 items-center justify-center rounded-full bg-[#fb716c] text-[10px] font-bold text-white"
              >
                {currentRole.initials}
              </button>
            )}
          </div>
        </header>

        <div className={`cvts-workspace relative flex min-h-0 flex-1 ${activeSection === "Tickets" ? "cvts-agent-workspace" : ""}`}>
          {activeSection === "Dashboard" ? (
            <ServiceDeskDashboard
              tickets={ticketData}
              onOpenTicket={openDetail}
              onViewTickets={() => setActiveSection("Tickets")}
            />
          ) : activeSection === "Tickets" ? (
            <>
              {viewSidebarOpen && (
                <>
                  <aside
                    aria-label="Ticket views"
                    className="cvts-view-panel absolute inset-y-0 left-0 z-20 flex w-[236px] shrink-0 flex-col border-r border-[#e3e9ee] bg-white shadow-xl md:static md:w-[230px] md:shadow-none"
                  >
                    <div className="flex h-12 shrink-0 items-center justify-between border-b border-[#edf1f4] px-3">
                      <h2 className="text-sm font-semibold text-[#46535f]">
                        Views
                      </h2>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setActiveView("New View")}
                          className="text-xs font-semibold text-[#087df0] hover:text-blue-700"
                        >
                          Create
                        </button>
                        <button
                          type="button"
                          aria-label="Collapse views"
                          onClick={() => setViewSidebarOpen(false)}
                          className="flex h-7 w-7 items-center justify-center rounded-full border border-slate-200 text-slate-400 hover:bg-slate-50"
                        >
                          <ChevronLeft size={15} />
                        </button>
                      </div>
                    </div>
                    <div className="px-3 py-2">
                      <label className="flex h-8 items-center rounded border border-[#e2e8ed] px-2">
                        <Search size={13} className="shrink-0 text-slate-400" />
                        <input
                          type="search"
                          value={viewQuery}
                          onChange={(event) => setViewQuery(event.target.value)}
                          placeholder="Search view"
                          className="min-w-0 flex-1 bg-transparent pl-2 text-[11px] outline-none placeholder:text-slate-400"
                        />
                      </label>
                    </div>
                    <nav className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
                      {visibleViews.map((view) => (
                        <button
                          key={view.label}
                          type="button"
                          onClick={() => {
                            setActiveView(view.label);
                            setActiveSection("Tickets");
                          }}
                          className={`group flex h-[30px] w-full items-center gap-2 rounded px-2 text-left text-[11px] transition ${
                            activeView === view.label
                              ? "bg-[#e8f3ff] font-semibold text-[#0873da] ring-1 ring-inset ring-[#d8eafa]"
                              : "text-[#4d5965] hover:bg-slate-50"
                          }`}
                        >
                          {activeView === view.label ? (
                            <Star
                              size={12}
                              className="shrink-0 fill-amber-400 text-amber-500"
                            />
                          ) : (
                            <span className="w-3 shrink-0" />
                          )}
                          <span className="min-w-0 flex-1 truncate">
                            {view.label}
                          </span>
                          {activeView === view.label && (
                            <Globe2
                              size={12}
                              className="shrink-0 text-slate-400"
                            />
                          )}
                          {activeView === view.label && (
                            <MoreHorizontal
                              size={14}
                              className="shrink-0 text-slate-400"
                            />
                          )}
                        </button>
                      ))}
                    </nav>
                    <div className="shrink-0 border-t border-[#e9eef2] px-2 py-2">
                      {[
                        {
                          label: "Suspended Emails",
                          count: 214,
                          icon: Archive,
                        },
                        { label: "Spam Tickets", count: 24, icon: ShieldAlert },
                        { label: "Deleted Tickets", count: 12, icon: Trash2 },
                      ].map(({ label, count, icon: Icon }) => (
                        <button
                          key={label}
                          type="button"
                          onClick={() => setActiveView(label)}
                          className="flex h-8 w-full items-center gap-2 rounded px-2 text-left text-[11px] text-[#596672] hover:bg-slate-50"
                        >
                          <Icon size={13} className="text-slate-400" />
                          <span className="flex-1">{label}</span>
                          <span className="rounded-full border border-[#d7e0e6] px-1.5 py-0.5 text-[10px] text-slate-500">
                            {count}
                          </span>
                        </button>
                      ))}
                    </div>
                  </aside>
                  <button
                    type="button"
                    aria-label="Close views"
                    onClick={() => setViewSidebarOpen(false)}
                    className="absolute inset-0 z-10 bg-slate-900/20 md:hidden"
                  />
                </>
              )}

              <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
                <div className="flex min-h-[44px] shrink-0 flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-[#e2e9ee] bg-white px-3 sm:px-5">
                  <div className="flex items-center gap-1 text-xs text-[#75828e]">
                    <button
                      type="button"
                      onClick={() => setActiveSection("Tickets")}
                      className="hover:text-[#087fc3]"
                    >
                      {activeSection === "Tickets" ? "Views" : activeSection}
                    </button>
                    <ChevronRight size={13} />
                    <span className="font-semibold text-[#4c5965]">
                      {activeView}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 text-xs text-[#6e7b87]">
                    <button
                      type="button"
                      onClick={() => {
                        const csv = [
                          "Ticket,Subject,Requester,Organization,Agent,Priority,Status",
                          ...filteredTickets.map((ticket) =>
                            [
                              ticket.id,
                              ticket.title,
                              ticket.requester,
                              ticket.organization,
                              ticket.agent,
                              ticket.priority,
                              ticket.status,
                            ]
                              .map(
                                (value) =>
                                  `"${String(value).replaceAll('"', '""')}"`,
                              )
                              .join(","),
                          ),
                        ].join("\r\n");
                        const url = URL.createObjectURL(
                          new Blob([csv], { type: "text/csv;charset=utf-8" }),
                        );
                        const link = document.createElement("a");
                        link.href = url;
                        link.download = "cvts-tickets.csv";
                        link.click();
                        window.setTimeout(() => URL.revokeObjectURL(url), 0);
                      }}
                      className="hidden items-center gap-1.5 hover:text-[#087fc3] sm:inline-flex"
                    >
                      <ClipboardList size={14} />
                      Export
                    </button>
                    <label className="relative inline-flex items-center gap-1.5">
                      <span className="hidden text-slate-400 sm:inline">↕</span>
                      <span className="sr-only">Sort tickets</span>
                      <select
                        value={sortOrder}
                        onChange={(event) => setSortOrder(event.target.value)}
                        className="max-w-[120px] cursor-pointer appearance-none bg-transparent pr-4 font-medium outline-none hover:text-[#087fc3]"
                      >
                        <option>Created - Descending</option>
                        <option>Created - Ascending</option>
                        <option>Priority</option>
                      </select>
                      <ChevronDown
                        size={12}
                        className="pointer-events-none absolute right-0"
                      />
                    </label>
                    <label className="hidden items-center gap-1.5 sm:inline-flex">
                      <LayoutGrid size={13} />
                      <span className="sr-only">Layout</span>
                      <select
                        value={ticketLayout}
                        onChange={(event) => setTicketLayout(event.target.value)}
                        className="cursor-pointer appearance-none bg-transparent pr-4 font-medium outline-none"
                      >
                        <option value="board">Board View</option>
                        <option value="list">List View</option>
                      </select>
                      <ChevronDown
                        size={12}
                        className="-ml-4 pointer-events-none"
                      />
                    </label>
                    <button
                      type="button"
                      onClick={() => setFiltersOpen((open) => !open)}
                      aria-expanded={filtersOpen}
                      className={`inline-flex items-center gap-1.5 transition hover:text-[#087fc3] ${
                        filtersOpen ? "text-[#087fc3]" : ""
                      }`}
                    >
                      <Filter size={13} />
                      Filters
                    </button>
                  </div>
                </div>

                {filtersOpen && (
                  <div className="flex shrink-0 flex-wrap items-center gap-2 border-b border-[#e4ebf0] bg-white px-3 py-2.5 sm:px-5">
                    <span className="mr-1 text-[11px] font-semibold text-slate-500">
                      FILTER:
                    </span>
                    <select className="h-7 rounded border border-slate-200 bg-white px-2 text-[11px] text-slate-600">
                      <option>All groups</option>
                      {groups.map((group) => (
                        <option key={group}>{group}</option>
                      ))}
                    </select>
                    <select className="h-7 rounded border border-slate-200 bg-white px-2 text-[11px] text-slate-600">
                      <option>Any status</option>
                      {Object.keys(statusStyles).map((status) => (
                        <option key={status}>{status}</option>
                      ))}
                    </select>
                    <select className="h-7 rounded border border-slate-200 bg-white px-2 text-[11px] text-slate-600">
                      <option>Any priority</option>
                      {Object.keys(priorityDot).map((priority) => (
                        <option key={priority}>{priority}</option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => setFiltersOpen(false)}
                      className="ml-auto text-[11px] font-medium text-[#087fc3] hover:underline"
                    >
                      Done
                    </button>
                  </div>
                )}

                <div className="flex min-h-0 flex-1 flex-col overflow-y-auto">
                  <div className="flex min-h-10 shrink-0 items-center justify-between bg-[#f4f7f9] px-3 sm:px-5">
                    <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-[#4e5a65]">
                      <input
                        type="checkbox"
                        checked={allSelected}
                        onChange={toggleAll}
                        className="h-3.5 w-3.5 rounded-sm border-[#c8d1d8] text-[#1284ca] focus:ring-[#1284ca]"
                      />
                      Select All
                      {selected.length > 0 && (
                        <span className="font-normal text-slate-400">
                          ({selected.length} selected)
                        </span>
                      )}
                    </label>
                    <div className="flex items-center gap-1.5 text-[11px] text-[#71808b]">
                      <span>
                        {filteredTickets.length
                          ? currentPage * pageSize + 1
                          : "0"}{" "}
                        -{" "}
                        {Math.min(
                          (currentPage + 1) * pageSize,
                          filteredTickets.length,
                        )}{" "}
                        of {filteredTickets.length}
                      </span>
                      <button
                        type="button"
                        aria-label="Previous page"
                        disabled={currentPage === 0}
                        onClick={() =>
                          setTicketPage((page) => Math.max(0, page - 1))
                        }
                        className="rounded p-1 text-slate-400 hover:bg-white hover:text-slate-700 disabled:opacity-40"
                      >
                        <ChevronLeft size={13} />
                      </button>
                      <button
                        type="button"
                        aria-label="Next page"
                        disabled={currentPage >= pageCount - 1}
                        onClick={() =>
                          setTicketPage((page) =>
                            Math.min(pageCount - 1, page + 1),
                          )
                        }
                        className="rounded p-1 text-[#1686c7] hover:bg-white disabled:opacity-40"
                      >
                        <ChevronRight size={13} />
                      </button>
                    </div>
                  </div>

                  {ticketLayout === "board" ? (
                    <div className="min-h-0 flex-1 overflow-auto p-3 sm:p-5">
                      {filteredTickets.length === 0 ? (
                        <div className="rounded-md border border-dashed border-slate-300 bg-white py-14 text-center">
                          <Search className="mx-auto text-slate-300" size={24} />
                          <p className="mt-3 text-sm font-semibold text-slate-700">
                            No tickets found
                          </p>
                          <p className="mt-1 text-xs text-slate-500">
                            Try another view or search term.
                          </p>
                        </div>
                      ) : (
                        <div className="grid min-w-[980px] grid-cols-4 items-start gap-3">
                          {ticketBoardColumns.map((column) => {
                            const columnTickets = currentPageTickets.filter(
                              (ticket) => column.statuses.includes(ticket.status),
                            );

                            return (
                              <section
                                key={column.label}
                                aria-label={`${column.label} tickets`}
                                className={`min-w-0 rounded-lg border border-[#e1e8ed] border-t-[3px] bg-[#f4f7f9] ${column.accent}`}
                              >
                                <header className="flex items-center justify-between gap-2 px-3 py-2.5">
                                  <h2 className="text-xs font-semibold text-[#46535f]">
                                    {column.label}
                                  </h2>
                                  <span
                                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${column.badge}`}
                                  >
                                    {columnTickets.length}
                                  </span>
                                </header>
                                <div className="space-y-2.5 px-2.5 pb-2.5">
                                  {columnTickets.map((ticket) => (
                                    <TicketBoardCard
                                      key={ticket.id}
                                      ticket={ticket}
                                      selected={selected.includes(ticket.id)}
                                      onSelect={toggleTicket}
                                      onOpen={openDetail}
                                      onUpdate={updateTicket}
                                    />
                                  ))}
                                  {columnTickets.length === 0 && (
                                    <p className="rounded-md border border-dashed border-slate-200 bg-white/70 px-2 py-5 text-center text-[11px] text-slate-400">
                                      No tickets
                                    </p>
                                  )}
                                </div>
                              </section>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="min-h-0 flex-1 overflow-y-auto">
                      <div className="space-y-3 px-3 pb-6 pt-3 sm:px-5">
                        {currentPageTickets.map((ticket) => (
                          <TicketRow
                            key={ticket.id}
                            ticket={ticket}
                            selected={selected.includes(ticket.id)}
                            onSelect={toggleTicket}
                            onOpen={openDetail}
                            onUpdate={updateTicket}
                          />
                        ))}
                        {filteredTickets.length === 0 && (
                          <div className="rounded-md border border-dashed border-slate-300 bg-white py-14 text-center">
                            <Search className="mx-auto text-slate-300" size={24} />
                            <p className="mt-3 text-sm font-semibold text-slate-700">
                              No tickets found
                            </p>
                            <p className="mt-1 text-xs text-slate-500">
                              Try another view or search term.
                            </p>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </main>
            </>
          ) : activeSection === "Home" || activeSection === "My tickets" ? (
            <RequesterPortal
              key={`requester-portal-${activeSection}`}
              initialSection={
                activeSection === "My tickets" ? "tickets" : "home"
              }
              tickets={requesterTickets}
              onSubmitTicket={submitPortalTicket}
              onUpdateTicket={updatePortalTicket}
            />
          ) : activeSection === "Knowledge Base" ? (
            <RequesterPortal
              key="requester-knowledge"
              initialSection="knowledge"
              tickets={requesterTickets}
              onSubmitTicket={submitPortalTicket}
              onUpdateTicket={updatePortalTicket}
            />
          ) : activeSection === "Manager" ? (
            <ManagerDashboard tickets={ticketData} role={workspaceRole} />
          ) : (
            <AdminWorkspace />
          )}
        </div>
      </div>

      {createOpen && (
        <div
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setCreateOpen(false);
          }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4"
        >
          <form
            onSubmit={createTicket}
            role="dialog"
            aria-modal="true"
            aria-labelledby="create-ticket-title"
            className="w-full max-w-lg rounded-lg border border-slate-200 bg-white shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wider text-[#1686c7]">
                  CVTS Service Desk
                </p>
                <h2
                  id="create-ticket-title"
                  className="mt-1 text-base font-semibold text-[#394754]"
                >
                  Create a ticket
                </h2>
              </div>
              <button
                type="button"
                aria-label="Close"
                onClick={() => setCreateOpen(false)}
                className="rounded p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X size={17} />
              </button>
            </div>
            <div className="space-y-4 p-5">
              <label className="block text-xs font-semibold text-slate-600">
                Subject
                <input
                  autoFocus
                  required
                  value={newTitle}
                  onChange={(event) => setNewTitle(event.target.value)}
                  placeholder="Briefly describe the issue"
                  className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
                />
              </label>
              <label className="block text-xs font-semibold text-slate-600">
                Requester
                <input
                  required
                  value={newRequester}
                  onChange={(event) => setNewRequester(event.target.value)}
                  placeholder="Requester name"
                  className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
                />
              </label>
            </div>
            <div className="flex justify-end gap-2 border-t border-slate-100 px-5 py-3">
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="h-9 rounded border border-slate-200 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="inline-flex h-9 items-center gap-1.5 rounded bg-[#087df0] px-3 text-xs font-semibold text-white hover:bg-[#086fd3]"
              >
                <Plus size={14} />
                Create ticket
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
