import { useMemo, useState } from "react";
import { RotateCcw, Search, SlidersHorizontal } from "lucide-react";

export const DEFAULT_TICKET_FILTERS = {
  agent: "",
  group: "",
  created: "Any time",
  dueBy: "",
  status: "unresolved",
  priority: "",
  type: "",
};

const filterSections = [
  {
    key: "agent",
    label: "Agents",
    options: [
      "Jordan Davis",
      "Morgan Chen",
      "Avery Patel",
      "Riley Thompson",
      "Unassigned",
    ],
  },
  {
    key: "group",
    label: "Groups",
    options: ["Support", "Refunds", "Logistics", "Sales"],
  },
  {
    key: "created",
    label: "Created",
    options: ["Any time", "Today", "Last 7 days"],
  },
  { key: "dueBy", label: "Due by", options: ["Overdue", "Today", "Tomorrow"] },
  {
    key: "priority",
    label: "Priority",
    options: ["Low", "Medium", "High", "Urgent"],
  },
  {
    key: "type",
    label: "Type",
    options: ["Incident", "Service Request", "Change"],
  },
];

const statusOptions = [
  "unresolved",
  "All statuses",
  "Open",
  "Waiting on Customer",
  "Waiting on Third Party",
  "Resolved",
  "Closed",
];

export default function TicketFilterSidebar({
  filters = DEFAULT_TICKET_FILTERS,
  onChange = () => {},
  onApply = () => {},
  onReset = () => {},
  unresolvedCount = 0,
}) {
  const [searchOpen, setSearchOpen] = useState(false);
  const [search, setSearch] = useState("");
  const normalizedSearch = search.trim().toLowerCase();

  const visibleSections = useMemo(
    () =>
      filterSections
        .map((section) => ({
          ...section,
          options: section.options.filter(
            (option) =>
              option.toLowerCase().includes(normalizedSearch) ||
              option === filters[section.key],
          ),
        }))
        .filter(
          (section) =>
            section.label.toLowerCase().includes(normalizedSearch) ||
            section.options.length > 0,
        ),
    [filters, normalizedSearch],
  );

  function updateFilter(key, value) {
    onChange({ ...filters, [key]: value });
  }

  function resetFilters() {
    setSearch("");
    onReset();
  }

  return (
    <aside
      aria-label="Ticket filters"
      className="cvts-filter-sidebar flex w-full shrink-0 flex-col border-slate-200 bg-white md:w-72 md:border-l"
    >
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
        <div className="flex items-center gap-2">
          <SlidersHorizontal size={15} className="text-slate-500" />
          <h2 className="text-xs font-bold tracking-[0.12em] text-slate-800">
            FILTERS
          </h2>
        </div>
        <button
          type="button"
          aria-label={searchOpen ? "Close filter search" : "Search filters"}
          aria-expanded={searchOpen}
          onClick={() => {
            setSearchOpen((open) => !open);
            setSearch("");
          }}
          className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
        >
          <Search size={17} />
        </button>
      </div>

      {searchOpen && (
        <div className="border-b border-slate-100 px-4 py-3">
          <label className="relative block">
            <span className="sr-only">Search filter options</span>
            <Search
              size={15}
              className="pointer-events-none absolute left-3 top-2.5 text-slate-400"
            />
            <input
              autoFocus
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Find a filter..."
              className="h-9 w-full rounded-lg border border-slate-200 pl-9 pr-3 text-sm text-slate-700 outline-none placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </label>
        </div>
      )}

      <div className="flex-1 divide-y divide-slate-100 overflow-y-auto px-5">
        {visibleSections.map((section) => (
          <div key={section.key} className="py-4">
            <label
              htmlFor={`ticket-filter-${section.key}`}
              className="mb-2 block text-xs font-semibold text-slate-700"
            >
              {section.label}
            </label>
            <select
              id={`ticket-filter-${section.key}`}
              value={filters[section.key]}
              onChange={(event) =>
                updateFilter(section.key, event.target.value)
              }
              className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-600 outline-none transition hover:border-slate-300 focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            >
              {section.key !== "created" && (
                <option value="">
                  {section.key === "agent"
                    ? "Select agent or unassigned"
                    : section.key === "group"
                      ? "All groups"
                      : `Any ${section.label.toLowerCase()}`}
                </option>
              )}
              {section.options.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>
        ))}

        {(!normalizedSearch ||
          "status".includes(normalizedSearch) ||
          statusOptions.some((option) =>
            option.toLowerCase().includes(normalizedSearch),
          )) && (
          <div className="py-4">
            <label
              htmlFor="ticket-filter-status"
              className="mb-2 block text-xs font-semibold text-slate-700"
            >
              Status
            </label>
            <div className="mb-2.5 flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => updateFilter("status", "unresolved")}
                aria-pressed={filters.status === "unresolved"}
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold transition ${
                  filters.status === "unresolved"
                    ? "bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                All unresolved
              </button>
              <span className="text-xs tabular-nums text-slate-400">
                {unresolvedCount}
              </span>
            </div>
            <select
              id="ticket-filter-status"
              value={filters.status}
              onChange={(event) =>
                updateFilter("status", event.target.value || "")
              }
              className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-600 outline-none transition hover:border-slate-300 focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            >
              {statusOptions.map((option) => (
                <option
                  key={option}
                  value={
                    option === "All statuses"
                      ? ""
                      : option === "unresolved"
                        ? "unresolved"
                        : option
                  }
                >
                  {option === "unresolved" ? "All unresolved" : option}
                </option>
              ))}
            </select>
          </div>
        )}

        {visibleSections.length === 0 &&
          !(
            "status".includes(normalizedSearch) ||
            statusOptions.some((option) =>
              option.toLowerCase().includes(normalizedSearch),
            )
          ) && (
            <p className="py-6 text-center text-sm text-slate-500">
              No matching filters
            </p>
          )}
      </div>

      <div className="flex gap-2 border-t border-slate-200 p-4">
        <button
          type="button"
          onClick={resetFilters}
          className="inline-flex h-9 flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium text-slate-600 transition hover:bg-slate-50"
        >
          <RotateCcw size={14} />
          Reset
        </button>
        <button
          type="button"
          onClick={onApply}
          className="h-9 flex-1 rounded-lg bg-blue-600 px-3 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
        >
          Apply filters
        </button>
      </div>
    </aside>
  );
}
