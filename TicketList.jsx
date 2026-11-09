import { useMemo, useState } from "react";
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Download,
  LayoutGrid,
  List,
  SlidersHorizontal,
} from "lucide-react";
import TicketFilterSidebar, {
  DEFAULT_TICKET_FILTERS,
} from "./TicketFilterSidebar";

const ticketExamples = [
  {
    subject: "Unable to connect to the company VPN",
    requester: "Olivia Rhye",
    organization: "Northstar Health",
    agent: "Jordan Davis",
    priority: "High",
    status: "Open",
    response: "12 min",
    due: 1,
    type: "Incident",
    initials: "OR",
    avatar: "bg-emerald-100 text-emerald-700",
  },
  {
    subject: "Request access to the finance shared drive",
    requester: "Phoenix Baker",
    organization: "CVTS Finance",
    agent: "Morgan Chen",
    priority: "Medium",
    status: "Waiting on Customer",
    response: "38 min",
    due: 3,
    type: "Service Request",
    initials: "PB",
    avatar: "bg-slate-200 text-slate-700",
  },
  {
    subject: "Laptop running slowly after latest update",
    requester: "Lana Steiner",
    organization: "Brightpath Logistics",
    agent: "Avery Patel",
    priority: "Low",
    status: "Open",
    response: "1 hour",
    due: 5,
    type: "Incident",
    initials: "LS",
    avatar: "bg-violet-100 text-violet-700",
  },
  {
    subject: "New starter equipment setup - Marcus Lee",
    requester: "Demi Wilkinson",
    organization: "CVTS Human Resources",
    agent: "Jordan Davis",
    priority: "Medium",
    status: "Waiting on Third Party",
    response: "2 hours",
    due: 2,
    type: "Service Request",
    initials: "DW",
    avatar: "bg-amber-100 text-amber-800",
  },
  {
    subject: "Monitor not detected by docking station",
    requester: "Candice Wu",
    organization: "Northstar Health",
    agent: "Riley Thompson",
    priority: "High",
    status: "Waiting on Customer",
    response: "3 hours",
    due: 1,
    type: "Incident",
    initials: "CW",
    avatar: "bg-sky-100 text-sky-700",
  },
  {
    subject: "Install approved project management software",
    requester: "Natali Craig",
    organization: "CVTS Operations",
    agent: "Morgan Chen",
    priority: "Low",
    status: "Open",
    response: "4 hours",
    due: 7,
    type: "Service Request",
    initials: "NC",
    avatar: "bg-rose-100 text-rose-700",
  },
  {
    subject: "Email delivery delayed for external recipients",
    requester: "Drew Cano",
    organization: "Brightpath Logistics",
    agent: "Avery Patel",
    priority: "High",
    status: "Waiting on Third Party",
    response: "5 hours",
    due: 1,
    type: "Incident",
    initials: "DC",
    avatar: "bg-indigo-100 text-indigo-700",
  },
  {
    subject: "Request a replacement security key",
    requester: "Andi Lane",
    organization: "CVTS Finance",
    agent: "Unassigned",
    priority: "Medium",
    status: "Open",
    response: "Yesterday",
    due: 4,
    type: "Service Request",
    initials: "AL",
    avatar: "bg-orange-100 text-orange-700",
  },
  {
    subject: "Shared printer showing as offline",
    requester: "Kate Morrison",
    organization: "Northstar Health",
    agent: "Riley Thompson",
    priority: "Medium",
    status: "Waiting on Customer",
    response: "Yesterday",
    due: 2,
    type: "Incident",
    initials: "KM",
    avatar: "bg-fuchsia-100 text-fuchsia-700",
  },
  {
    subject: "Set up access to the onboarding portal",
    requester: "Lindsay Walton",
    organization: "CVTS Human Resources",
    agent: "Jordan Davis",
    priority: "Low",
    status: "Open",
    response: "Yesterday",
    due: 6,
    type: "Service Request",
    initials: "LW",
    avatar: "bg-teal-100 text-teal-700",
  },
];

const ticketNumbers = [
  104, 157, 162, 169, 173, 181, 188, 194, 201, 209, 214, 223, 231, 238, 246,
  252, 261, 269, 274, 283, 291, 298, 306, 314, 321, 329, 337, 345, 352, 361,
  368, 376, 384, 391, 399, 407, 415, 422, 430, 438, 446, 453, 461, 469, 477,
  484, 492, 500, 508, 515, 523, 531, 539, 546, 554, 562, 570, 577, 585, 593,
  601, 608, 616, 624, 632, 639, 647, 655, 663, 670, 678, 686, 694, 701, 709,
  717, 725, 732, 740, 748, 756, 763, 771, 779, 787, 794, 802, 810, 818, 825,
  833, 841, 849, 856, 864, 872, 880, 887,
];

const mockTickets = ticketNumbers.map((number, index) => ({
  ...ticketExamples[index % ticketExamples.length],
  id: `#${number}`,
  order: index,
  group: ["Support", "Refunds", "Logistics", "Sales"][index % 4],
  createdDays: index % 14,
  dueDays: (index % 7) - 1,
  ...(index % 10 === 3 ? { status: "Resolved" } : {}),
  ...(index % 10 === 8 ? { status: "Closed" } : {}),
  ...(index % 12 === 6 ? { priority: "Urgent" } : {}),
}));

const agents = [
  "Jordan Davis",
  "Morgan Chen",
  "Avery Patel",
  "Riley Thompson",
  "Unassigned",
];

const priorityStyles = {
  High: "bg-orange-50 text-orange-700 ring-orange-200",
  Medium: "bg-blue-50 text-blue-700 ring-blue-200",
  Low: "bg-green-50 text-green-700 ring-green-200",
  Urgent: "bg-rose-50 text-rose-700 ring-rose-200",
};

const statusStyles = {
  "Waiting on Third Party": "bg-violet-50 text-violet-700 ring-violet-200",
  Open: "bg-blue-50 text-blue-700 ring-blue-200",
  "Waiting on Customer": "bg-amber-50 text-amber-700 ring-amber-200",
  Resolved: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  Closed: "bg-slate-100 text-slate-600 ring-slate-200",
};

function initialsFor(name) {
  return name
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

function TicketCard({ ticket, selected, onSelect, onAssign }) {
  const dueText =
    ticket.dueDays < 0
      ? `Overdue by ${Math.abs(ticket.dueDays)} ${
          Math.abs(ticket.dueDays) === 1 ? "day" : "days"
        }`
      : ticket.dueDays === 0
        ? "Due today"
        : ticket.dueDays === 1
          ? "Due tomorrow"
          : `Due in ${ticket.dueDays} days`;
  const priorityDotStyles = {
    High: "bg-orange-500",
    Medium: "bg-blue-500",
    Low: "bg-green-500",
    Urgent: "bg-rose-500",
  };

  return (
    <article
      className={`rounded-xl border bg-white p-4 shadow-sm transition duration-150 hover:-translate-y-0.5 hover:border-blue-200 hover:shadow-md sm:p-5 ${
        selected ? "border-blue-300 ring-2 ring-blue-100" : "border-slate-200"
      }`}
    >
      <div className="flex min-w-0 items-start gap-3">
        <input
          type="checkbox"
          aria-label={`Select ticket ${ticket.id}`}
          checked={selected}
          onChange={() => onSelect(ticket.id)}
          className="mt-1 h-4 w-4 shrink-0 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
        />
        <div
          aria-hidden="true"
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-xs font-bold ${ticket.avatar}`}
        >
          {ticket.initials}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h3 className="min-w-0 truncate text-sm font-semibold leading-5 text-slate-900 sm:text-[15px]">
              {ticket.subject}
            </h3>
            <span className="shrink-0 text-xs font-medium text-slate-400">
              {ticket.id}
            </span>
          </div>
          <p className="mt-1 truncate text-xs font-medium text-slate-600 sm:text-[13px]">
            {ticket.requester}
            <span className="mx-1 text-slate-300">·</span>
            <span className="font-normal text-slate-500">
              {ticket.organization}
            </span>
          </p>
          <p className="mt-1.5 text-xs text-slate-500">
            Agent responded {ticket.response}
            <span className="mx-1.5 text-slate-300">•</span>
            {dueText}
          </p>
          <span className="mt-2 inline-flex rounded-md bg-slate-50 px-2 py-1 text-[10px] font-semibold uppercase tracking-wide text-slate-500 ring-1 ring-inset ring-slate-200">
            {ticket.type}
          </span>
        </div>

        <div className="hidden shrink-0 items-center gap-2.5 lg:flex">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset ${priorityStyles[ticket.priority]}`}
          >
            <span
              aria-hidden="true"
              className={`h-1.5 w-1.5 rounded-full ${priorityDotStyles[ticket.priority]}`}
            />
            {ticket.priority}
          </span>
          <label className="relative">
            <span className="sr-only">Assign ticket {ticket.id}</span>
            <select
              value={ticket.agent}
              onChange={(event) => onAssign(ticket.id, event.target.value)}
              className="h-8 max-w-36 appearance-none rounded-lg border border-slate-200 bg-white py-1 pl-2.5 pr-7 text-xs font-medium text-slate-600 outline-none transition hover:border-slate-300 focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            >
              {!agents.includes(ticket.agent) && (
                <option value={ticket.agent}>{ticket.agent}</option>
              )}
              {agents.map((agent) => (
                <option key={agent} value={agent}>
                  {agent}
                </option>
              ))}
            </select>
            <ChevronDown
              aria-hidden="true"
              size={13}
              className="pointer-events-none absolute right-2 top-2.5 text-slate-400"
            />
          </label>
          <span
            className={`inline-flex max-w-44 items-center rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${statusStyles[ticket.status]}`}
          >
            {ticket.status}
          </span>
        </div>

        <div className="flex shrink-0 flex-col items-end gap-2 lg:hidden">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-[11px] font-semibold ring-1 ring-inset ${priorityStyles[ticket.priority]}`}
          >
            <span
              aria-hidden="true"
              className={`h-1.5 w-1.5 rounded-full ${priorityDotStyles[ticket.priority]}`}
            />
            {ticket.priority}
          </span>
          <span
            className={`max-w-36 truncate rounded-full px-2 py-1 text-[10px] font-medium ring-1 ring-inset ${statusStyles[ticket.status]}`}
          >
            {ticket.status}
          </span>
          <label className="relative max-w-36">
            <span className="sr-only">Assign ticket {ticket.id}</span>
            <select
              value={ticket.agent}
              onChange={(event) => onAssign(ticket.id, event.target.value)}
              className="h-7 w-full appearance-none rounded-lg border border-slate-200 bg-white py-1 pl-2 pr-6 text-[11px] font-medium text-slate-600 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            >
              {!agents.includes(ticket.agent) && (
                <option value={ticket.agent}>{ticket.agent}</option>
              )}
              {agents.map((agent) => (
                <option key={agent} value={agent}>
                  {agent}
                </option>
              ))}
            </select>
            <ChevronDown
              aria-hidden="true"
              size={12}
              className="pointer-events-none absolute right-1.5 top-2 text-slate-400"
            />
          </label>
        </div>
      </div>
    </article>
  );
}

export default function TicketList() {
  const [tickets, setTickets] = useState(mockTickets);
  const [selected, setSelected] = useState([]);
  const [sortOrder, setSortOrder] = useState("Last modified");
  const [layout, setLayout] = useState("Card view");
  const [filtersVisible, setFiltersVisible] = useState(true);
  const [draftFilters, setDraftFilters] = useState(DEFAULT_TICKET_FILTERS);
  const [appliedFilters, setAppliedFilters] = useState(DEFAULT_TICKET_FILTERS);
  const [page, setPage] = useState(0);
  const pageSize = 30;
  const unresolvedCount = tickets.filter(
    (ticket) => ticket.status !== "Resolved" && ticket.status !== "Closed",
  ).length;

  const filteredTickets = useMemo(
    () =>
      tickets.filter((ticket) => {
        if (appliedFilters.agent && ticket.agent !== appliedFilters.agent) {
          return false;
        }
        if (appliedFilters.group && ticket.group !== appliedFilters.group) {
          return false;
        }
        if (appliedFilters.created === "Today" && ticket.createdDays !== 0) {
          return false;
        }
        if (
          appliedFilters.created === "Last 7 days" &&
          ticket.createdDays > 7
        ) {
          return false;
        }
        if (appliedFilters.dueBy === "Overdue" && ticket.dueDays >= 0) {
          return false;
        }
        if (appliedFilters.dueBy === "Today" && ticket.dueDays !== 0) {
          return false;
        }
        if (appliedFilters.dueBy === "Tomorrow" && ticket.dueDays !== 1) {
          return false;
        }
        if (
          appliedFilters.status === "unresolved" &&
          (ticket.status === "Resolved" || ticket.status === "Closed")
        ) {
          return false;
        }
        if (
          appliedFilters.status &&
          appliedFilters.status !== "unresolved" &&
          ticket.status !== appliedFilters.status
        ) {
          return false;
        }
        if (
          appliedFilters.priority &&
          ticket.priority !== appliedFilters.priority
        ) {
          return false;
        }
        if (appliedFilters.type && ticket.type !== appliedFilters.type) {
          return false;
        }
        return true;
      }),
    [appliedFilters, tickets],
  );
  const pageCount = Math.ceil(filteredTickets.length / pageSize);

  const sortedTickets = useMemo(() => {
    const result = [...filteredTickets];
    if (sortOrder === "Priority") {
      const priorityRank = { Urgent: 0, High: 1, Medium: 2, Low: 3 };
      result.sort(
        (a, b) =>
          priorityRank[a.priority] - priorityRank[b.priority] ||
          a.order - b.order,
      );
    } else if (sortOrder === "Due date") {
      result.sort((a, b) => a.dueDays - b.dueDays || a.order - b.order);
    } else {
      result.sort((a, b) => a.order - b.order);
    }
    return result;
  }, [sortOrder, filteredTickets]);

  const pageTickets = sortedTickets.slice(
    page * pageSize,
    (page + 1) * pageSize,
  );
  const firstTicket = filteredTickets.length === 0 ? 0 : page * pageSize + 1;
  const lastTicket = Math.min((page + 1) * pageSize, filteredTickets.length);
  const allPageSelected =
    pageTickets.length > 0 &&
    pageTickets.every((ticket) => selected.includes(ticket.id));

  function toggleTicket(ticketId) {
    setSelected((current) =>
      current.includes(ticketId)
        ? current.filter((id) => id !== ticketId)
        : [...current, ticketId],
    );
  }

  function togglePageSelection() {
    setSelected((current) =>
      allPageSelected
        ? current.filter(
            (id) => !pageTickets.some((ticket) => ticket.id === id),
          )
        : [...new Set([...current, ...pageTickets.map((ticket) => ticket.id)])],
    );
  }

  function assignTicket(ticketId, agent) {
    setTickets((current) =>
      current.map((ticket) =>
        ticket.id === ticketId ? { ...ticket, agent } : ticket,
      ),
    );
  }

  function resetFilters() {
    setDraftFilters(DEFAULT_TICKET_FILTERS);
    setAppliedFilters(DEFAULT_TICKET_FILTERS);
    setPage(0);
  }

  function applyFilters() {
    setAppliedFilters(draftFilters);
    setPage(0);
  }

  function exportTickets() {
    const csvEscape = (value) => `"${String(value).replaceAll('"', '""')}"`;
    const headers = [
      "Ticket",
      "Subject",
      "Type",
      "Requester",
      "Organization",
      "Agent",
      "Priority",
      "Status",
    ];
    const rows = filteredTickets
      .filter((ticket) => selected.length === 0 || selected.includes(ticket.id))
      .map((ticket) =>
        [
          ticket.id,
          ticket.subject,
          ticket.type,
          ticket.requester,
          ticket.organization,
          ticket.agent,
          ticket.priority,
          ticket.status,
        ]
          .map(csvEscape)
          .join(","),
      );
    const csv = [headers.map(csvEscape).join(","), ...rows].join("\r\n");
    const url = URL.createObjectURL(
      new Blob([csv], { type: "text/csv;charset=utf-8" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = "cvts-tickets.csv";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  }

  function changeLayout(value) {
    setLayout(value);
  }

  return (
    <section className="min-w-0 bg-[#F8FAFC] p-4 sm:p-6 lg:p-8">
      <div className="mx-auto flex max-w-7xl flex-col md:flex-row">
        <div className="min-w-0 flex-1">
          <div className="mb-4 flex flex-col gap-4 sm:mb-5 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-lg font-semibold tracking-tight text-slate-900">
                Tickets
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                Incidents and service requests
                {selected.length > 0 && (
                  <span className="ml-2 font-medium text-blue-600">
                    · {selected.length} selected
                  </span>
                )}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                aria-expanded={filtersVisible}
                onClick={() => setFiltersVisible((visible) => !visible)}
                className="inline-flex h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 shadow-sm transition hover:border-slate-300 hover:bg-slate-50 sm:text-sm"
              >
                <SlidersHorizontal size={15} />
                Filters
              </button>
              <label className="relative">
                <span className="sr-only">Sort tickets</span>
                <select
                  value={sortOrder}
                  onChange={(event) => setSortOrder(event.target.value)}
                  className="h-9 appearance-none rounded-lg border border-slate-200 bg-white py-1 pl-3 pr-8 text-xs font-medium text-slate-600 shadow-sm outline-none hover:border-slate-300 focus:border-blue-500 focus:ring-2 focus:ring-blue-100 sm:text-sm"
                >
                  <option value="Last modified">Sort by: Last modified</option>
                  <option value="Priority">Sort by: Priority</option>
                  <option value="Due date">Sort by: Due date</option>
                </select>
                <ChevronDown
                  aria-hidden="true"
                  size={14}
                  className="pointer-events-none absolute right-2.5 top-3 text-slate-400"
                />
              </label>
              <label className="relative">
                <span className="sr-only">Ticket layout</span>
                <select
                  value={layout}
                  onChange={(event) => changeLayout(event.target.value)}
                  className="h-9 appearance-none rounded-lg border border-slate-200 bg-white py-1 pl-3 pr-8 text-xs font-medium text-slate-600 shadow-sm outline-none hover:border-slate-300 focus:border-blue-500 focus:ring-2 focus:ring-blue-100 sm:text-sm"
                >
                  <option value="Card view">Layout: Card view</option>
                  <option value="List view">Layout: List view</option>
                </select>
                <ChevronDown
                  aria-hidden="true"
                  size={14}
                  className="pointer-events-none absolute right-2.5 top-3 text-slate-400"
                />
              </label>
              <button
                type="button"
                onClick={exportTickets}
                className="inline-flex h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 shadow-sm transition hover:border-slate-300 hover:bg-slate-50 sm:text-sm"
              >
                <Download size={15} />
                Export
              </button>
            </div>
          </div>

          <div className="mb-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
            <label className="flex cursor-pointer items-center gap-2.5 text-xs font-medium text-slate-600 sm:text-sm">
              <input
                type="checkbox"
                checked={allPageSelected}
                onChange={togglePageSelection}
                aria-label="Select all tickets on this page"
                className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              Select all
            </label>
            <div className="flex items-center gap-3 text-xs text-slate-500 sm:text-sm">
              <span className="tabular-nums">
                {firstTicket} - {lastTicket} of {filteredTickets.length}
              </span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  aria-label="Previous page"
                  disabled={page === 0}
                  onClick={() => setPage((current) => Math.max(0, current - 1))}
                  className="flex h-8 w-8 items-center justify-center rounded-md border border-slate-200 text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <ChevronLeft size={16} />
                </button>
                <button
                  type="button"
                  aria-label="Next page"
                  disabled={page + 1 >= pageCount}
                  onClick={() =>
                    setPage((current) => Math.min(pageCount - 1, current + 1))
                  }
                  className="flex h-8 w-8 items-center justify-center rounded-md border border-slate-200 text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          </div>

          <div
            className={
              layout === "Card view"
                ? "grid grid-cols-1 gap-3 xl:grid-cols-2"
                : "flex flex-col gap-2"
            }
          >
            {pageTickets.map((ticket) => (
              <TicketCard
                key={ticket.id}
                ticket={ticket}
                selected={selected.includes(ticket.id)}
                onSelect={toggleTicket}
                onAssign={assignTicket}
              />
            ))}
            {pageTickets.length === 0 && (
              <div className="rounded-xl border border-dashed border-slate-300 bg-white px-5 py-12 text-center">
                <p className="text-sm font-semibold text-slate-700">
                  No tickets match these filters
                </p>
                <p className="mt-1 text-sm text-slate-500">
                  Adjust your selections or reset the filters.
                </p>
              </div>
            )}
          </div>
          <div className="mt-4 flex justify-end text-xs text-slate-400">
            <span className="inline-flex items-center gap-1.5">
              {layout === "Card view" ? (
                <LayoutGrid size={13} />
              ) : (
                <List size={13} />
              )}
              {layout}
            </span>
          </div>
        </div>
        {filtersVisible && (
          <TicketFilterSidebar
            filters={draftFilters}
            onChange={setDraftFilters}
            onApply={applyFilters}
            onReset={resetFilters}
            unresolvedCount={unresolvedCount}
          />
        )}
      </div>
    </section>
  );
}
