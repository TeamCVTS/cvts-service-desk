import { AlertCircle, Loader2, X } from "lucide-react";
import { useEffect } from "react";
import { PRIORITY_DOT, SR_STATUS_LABEL, SR_STATUS_STYLE, TICKET_STATUS_LABEL, TICKET_STATUS_STYLE } from "../../lib/workflow";
import { humanize } from "../../lib/format";

export const inputCls =
  "w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-[#26384a] placeholder:text-slate-400 focus:border-[#1686c7] focus:outline-none focus:ring-2 focus:ring-sky-100 disabled:bg-slate-50 disabled:text-slate-400";

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#e5ebef] bg-white px-4 py-4 sm:px-6">
      <div className="min-w-0">
        <h2 className="truncate text-lg font-semibold tracking-[-0.02em] text-[#26384a]">{title}</h2>
        {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export const Page = ({ children, className = "" }) => (
  <div className={`mx-auto w-full max-w-6xl space-y-4 p-4 sm:p-6 ${className}`}>{children}</div>
);

export const Card = ({ title, actions, children, className = "", pad = true }) => (
  <section className={`rounded-xl border border-[#e5ebef] bg-white shadow-sm ${className}`}>
    {(title || actions) && (
      <div className="flex items-center justify-between gap-2 border-b border-[#eef2f5] px-4 py-3">
        <h3 className="text-sm font-semibold text-[#26384a]">{title}</h3>
        {actions}
      </div>
    )}
    <div className={pad ? "p-4" : ""}>{children}</div>
  </section>
);

const BTN = {
  primary: "bg-[#1686c7] text-white hover:bg-[#1277b1] disabled:bg-slate-300",
  secondary: "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 disabled:text-slate-300",
  danger: "border border-rose-200 bg-white text-rose-700 hover:bg-rose-50 disabled:text-rose-200",
  ghost: "text-slate-600 hover:bg-slate-100",
};
export function Button({ tone = "secondary", size = "md", busy, className = "", children, ...rest }) {
  return (
    <button
      type="button"
      {...rest}
      disabled={rest.disabled || busy}
      className={`inline-flex items-center justify-center gap-1.5 rounded-lg font-semibold transition disabled:cursor-not-allowed ${
        size === "sm" ? "h-8 px-2.5 text-xs" : "h-9 px-3.5 text-sm"
      } ${BTN[tone]} ${className}`}
    >
      {busy && <Loader2 size={14} className="animate-spin" />}
      {children}
    </button>
  );
}

export function Field({ label, hint, error, children, className = "" }) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-1 block text-xs font-semibold text-slate-600">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-[11px] text-slate-400">{hint}</span>}
      {error && <span className="mt-1 block text-[11px] text-rose-600">{error}</span>}
    </label>
  );
}

export const Input = (props) => <input {...props} className={`${inputCls} ${props.className ?? ""}`} />;
export const Textarea = (props) => <textarea rows={3} {...props} className={`${inputCls} ${props.className ?? ""}`} />;
export const Select = ({ children, ...props }) => (
  <select {...props} className={`${inputCls} ${props.className ?? ""}`}>{children}</select>
);

export function Spinner({ label = "Loading..." }) {
  return (
    <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-400">
      <Loader2 size={16} className="animate-spin" /> {label}
    </div>
  );
}

export function ErrorNote({ children, onRetry }) {
  if (!children) return null;
  return (
    <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
      <AlertCircle size={16} className="mt-0.5 shrink-0" />
      <span className="flex-1">{children}</span>
      {onRetry && <button onClick={onRetry} className="font-semibold underline">Retry</button>}
    </div>
  );
}

export const Empty = ({ title, children }) => (
  <div className="rounded-xl border border-dashed border-slate-200 bg-white px-6 py-12 text-center">
    <p className="text-sm font-semibold text-slate-600">{title}</p>
    {children && <p className="mt-1 text-sm text-slate-400">{children}</p>}
  </div>
);

export function Modal({ title, onClose, children, footer, wide }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-slate-900/40 p-4 sm:p-10" onMouseDown={onClose}>
      <div
        className={`w-full ${wide ? "max-w-2xl" : "max-w-md"} rounded-xl bg-white shadow-xl`}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-[#eef2f5] px-5 py-3.5">
          <h3 className="text-base font-semibold text-[#26384a]">{title}</h3>
          <button onClick={onClose} className="rounded p-1 text-slate-400 hover:bg-slate-100" aria-label="Close">
            <X size={16} />
          </button>
        </div>
        <div className="space-y-3 px-5 py-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-[#eef2f5] px-5 py-3">{footer}</div>}
      </div>
    </div>
  );
}

export const Pill = ({ className = "", children }) => (
  <span className={`inline-flex shrink-0 items-center rounded border px-2 py-0.5 text-[10px] font-semibold ${className}`}>{children}</span>
);

export const TicketStatus = ({ status }) => (
  <Pill className={TICKET_STATUS_STYLE[status]}>{TICKET_STATUS_LABEL[status] ?? humanize(status)}</Pill>
);
export const RequestStatus = ({ status }) => (
  <Pill className={SR_STATUS_STYLE[status]}>{SR_STATUS_LABEL[status] ?? humanize(status)}</Pill>
);
export const PriorityTag = ({ priority }) => (
  <span className="inline-flex items-center gap-1.5 text-xs font-medium capitalize text-slate-600">
    <span className={`h-2 w-2 rounded-full ${PRIORITY_DOT[priority]}`} />
    {priority}
  </span>
);
export const RolePill = ({ role }) => (
  <Pill className="border-slate-200 bg-slate-50 text-slate-600">{humanize(role)}</Pill>
);

export function Stat({ label, value, tone = "default", hint, to }) {
  const tones = { default: "text-[#26384a]", bad: "text-rose-600", warn: "text-amber-600", good: "text-emerald-600" };
  return (
    <div className="rounded-xl border border-[#e5ebef] bg-white p-4 shadow-sm">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">{label}</p>
      <p className={`mt-1 text-2xl font-semibold tabular-nums ${tones[tone]}`}>{value ?? "-"}</p>
      {hint && <p className="mt-0.5 text-xs text-slate-400">{hint}</p>}
    </div>
  );
}

export function Table({ columns, rows, onRowClick, empty }) {
  if (!rows.length) return empty ?? <Empty title="Nothing here yet" />;
  return (
    <div className="overflow-x-auto rounded-xl border border-[#e5ebef] bg-white shadow-sm">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-[#eef2f5] bg-slate-50/60 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
          <tr>{columns.map((c) => <th key={c.key} className={`px-4 py-2.5 ${c.className ?? ""}`}>{c.label}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-[#f0f3f6]">
          {rows.map((r, i) => (
            <tr
              key={r.id ?? i}
              onClick={onRowClick ? () => onRowClick(r) : undefined}
              className={onRowClick ? "cursor-pointer hover:bg-slate-50" : ""}
            >
              {columns.map((c) => (
                <td key={c.key} className={`px-4 py-3 align-middle ${c.className ?? ""}`}>{c.render ? c.render(r) : r[c.key]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
