import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  BarChart3, BookOpen, Building2, ClipboardList, FileClock, Gauge, GitPullRequest, Home, LayoutGrid, LogOut, Server, Shield, ShoppingBag, Ticket, Timer, Users, UsersRound, Workflow,
} from "lucide-react";
import { useAuth } from "../../state/useAuth";
import { initials } from "../../lib/format";

const NAV = {
  admin: [
    { heading: "Administration" },
    { to: "/admin", label: "Overview", icon: Gauge, end: true },
    { to: "/admin/users", label: "Users", icon: Users },
    { to: "/admin/customers", label: "Customers", icon: Building2 },
    { to: "/admin/groups", label: "Groups", icon: UsersRound },
    { to: "/admin/catalogue", label: "Service catalogue", icon: ShoppingBag },
    { to: "/admin/sla", label: "SLA policies", icon: Timer },
    { to: "/admin/audit", label: "Audit log", icon: FileClock },
    { to: "/admin/reports", label: "Manager reports", icon: BarChart3 },
    { to: "/admin/services", label: "Services", icon: Server },
    { to: "/admin/knowledge", label: "Knowledge base", icon: BookOpen },
    { to: "/admin/changes", label: "Change management", icon: GitPullRequest },
    { to: "/admin/priority-matrix", label: "Priority matrix", icon: Workflow },
    { heading: "Service desk work" },
    { to: "/agent/tickets", label: "Tickets", icon: Ticket },
    { to: "/agent/requests", label: "Requests", icon: ClipboardList },
  ],
  agent: [
    { to: "/agent", label: "Dashboard", icon: LayoutGrid, end: true },
    { to: "/agent/tickets", label: "Tickets", icon: Ticket },
    { to: "/agent/requests", label: "Requests", icon: ClipboardList },
  ],
  customer: [
    { to: "/portal", label: "Home", icon: Home, end: true },
    { to: "/portal/tickets", label: "My tickets", icon: Ticket },
    { to: "/portal/requests", label: "My requests", icon: ClipboardList },
    { to: "/portal/knowledge", label: "Knowledge base", icon: BookOpen },
  ],
};
const TITLE = { admin: "Administration", agent: "Service desk", customer: "Support portal" };
const ROLE_LABEL = { admin: "Administrator", agent: "Agent", customer: "Customer" };

export default function Shell({ area }) {
  const { me, signOut } = useAuth();
  const navigate = useNavigate();
  const items = NAV[area];
  const name = me?.full_name || me?.email || "";

  const link = ({ isActive }) =>
    `flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition ${
      isActive ? "bg-white/[0.14] text-white" : "text-slate-300 hover:bg-white/[0.08] hover:text-white"
    }`;

  return (
    <div className="flex h-screen min-h-[560px] overflow-hidden bg-[#f3f6f8] text-[#394754]">
      <aside className="cvts-sidebar hidden w-56 shrink-0 flex-col px-3 py-4 text-white md:flex">
        <div className="mb-5 flex items-center gap-2.5 px-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-300 to-sky-500 text-[11px] font-black tracking-[-0.08em] text-[#082b43]">CV</span>
          <div className="leading-tight">
            <p className="text-sm font-semibold">CVTS</p>
            <p className="text-[11px] text-slate-400">{TITLE[area]}</p>
          </div>
        </div>
        <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto">
          {items.map((it, i) =>
            it.heading ? (
              <p key={i} className="mb-1 mt-4 px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500 first:mt-0">{it.heading}</p>
            ) : (
              <NavLink key={it.to} to={it.to} end={it.end} className={link}>
                <it.icon size={16} strokeWidth={1.9} /> {it.label}
              </NavLink>
            ),
          )}
        </nav>
        <div className="mt-3 flex items-center gap-2.5 rounded-lg bg-white/[0.07] p-2.5">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#fbbf9d] to-[#fb7185] text-[10px] font-bold">{initials(name)}</span>
          <div className="min-w-0 leading-tight">
            <p className="truncate text-xs font-semibold">{me?.full_name || "Signed in"}</p>
            <p className="truncate text-[10px] text-slate-400">{ROLE_LABEL[area]}</p>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-[#e5ebef] bg-white px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-2 text-[15px] font-semibold text-[#26384a]">
            <Shield size={16} className="text-[#1686c7] md:hidden" />
            <span className="truncate">{me?.contact?.customer_name ?? TITLE[area]}</span>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden text-xs text-slate-500 sm:inline">{me?.email}</span>
            <button
              onClick={async () => { await signOut(); navigate("/login", { replace: true }); }}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
            >
              <LogOut size={14} /> Sign out
            </button>
          </div>
        </header>
        <nav className="flex gap-1 overflow-x-auto border-b border-[#e5ebef] bg-white px-3 py-1.5 md:hidden">
          {items.filter((i) => i.to).map((it) => (
            <NavLink key={it.to} to={it.to} end={it.end}
              className={({ isActive }) => `whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-semibold ${isActive ? "bg-[#1686c7] text-white" : "text-slate-600"}`}>
              {it.label}
            </NavLink>
          ))}
        </nav>
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
