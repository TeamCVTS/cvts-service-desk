import { useState, useEffect } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  BarChart3,
  BookOpen,
  Building2,
  ClipboardList,
  FileClock,
  Gauge,
  GitPullRequest,
  Home,
  LayoutGrid,
  LogOut,
  Server,
  Shield,
  ShoppingBag,
  Sparkles,
  Ticket,
  Timer,
  Users,
  UsersRound,
  Workflow,
  Sun,
  Moon,
} from "lucide-react";

import { useAuth } from "../../state/useAuth";
import { initials } from "../../lib/format";
import Logo from "../brand/Logo";
import CVTSLoader from "../ui/CVTSLoader";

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
    { to: "/agent/assistant", label: "AI Assist", icon: Sparkles },
  ],

  agent: [
    { to: "/agent", label: "Dashboard", icon: LayoutGrid, end: true },
    { to: "/agent/tickets", label: "Tickets", icon: Ticket },
    { to: "/agent/requests", label: "Requests", icon: ClipboardList },
    { to: "/agent/assistant", label: "AI Assist", icon: Sparkles },
  ],

  customer: [
    { to: "/portal", label: "Home", icon: Home, end: true },
    { to: "/portal/tickets", label: "My tickets", icon: Ticket },
    { to: "/portal/requests", label: "My requests", icon: ClipboardList },
    { to: "/portal/knowledge", label: "Knowledge base", icon: BookOpen },
  ],
};

const TITLE = {
  admin: "Administration",
  agent: "Service desk",
  customer: "Support portal",
};

const ROLE_LABEL = {
  admin: "Administrator",
  agent: "Agent",
  customer: "Customer",
};

export default function Shell({ area }) {
  const { me, signOut } = useAuth();
  const navigate = useNavigate();

  const [signingOut, setSigningOut] = useState(false);

  // LOAD SAVED THEME
  const [isDark, setIsDark] = useState(
    () => localStorage.getItem("cvts-theme") !== "light"
  );

  // SAVE THEME PREFERENCE
  useEffect(() => {
    localStorage.setItem("cvts-theme", isDark ? "dark" : "light");
  }, [isDark]);

  // THEME COLOURS
  const theme = isDark
    ? {
        background: "#263744",
        panel: "#394D5C",
        border: "#526879",
        heading: "#FFFFFF",
        text: "#D6E0E7",
        muted: "#AAB9C4",
        watermark: 0.055,
      }
    : {
        background: "#F3F6F8",
        panel: "#FFFFFF",
        border: "#E5EBEF",
        heading: "#26384A",
        text: "#475569",
        muted: "#64748B",
        watermark: 0.045,
      };

  const items = NAV[area] || [];
  const name = me?.full_name || me?.email || "";

  // SIDEBAR LINK STYLING
  const link = ({ isActive }) =>
    `flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition ${
      isActive
        ? "bg-white/[0.14] text-white"
        : "text-slate-300 hover:bg-white/[0.08] hover:text-white"
    }`;

  // SIGN OUT
  async function handleSignOut() {
    if (signingOut) return;

    setSigningOut(true);

    try {
      await signOut();
      navigate("/login", { replace: true });
    } catch (error) {
      console.error("Sign out failed:", error);
      setSigningOut(false);
    }
  }

  return (
    <div
      className="flex h-screen min-h-[560px] overflow-hidden transition-colors duration-300"
      style={{
        backgroundColor: theme.background,
        color: theme.text,
      }}
    >
      {/* SIDEBAR */}
      <aside className="cvts-sidebar hidden w-56 shrink-0 flex-col px-3 py-4 text-white md:flex">

        {/* CVTS SERVICE DESK BRANDING */}
        <div className="mb-5 flex items-center gap-2.5 px-2">
          <Logo size={38} variant="mark" />

          <div className="min-w-0 leading-tight">
            <p className="text-sm font-bold tracking-wide text-white">
              CVTS
            </p>

            <p className="text-[11px] font-medium text-slate-400">
              Service Desk
            </p>
          </div>
        </div>

        {/* NAVIGATION */}
        <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto">
          {items.map((it, i) =>
            it.heading ? (
              <p
                key={i}
                className="mb-1 mt-4 px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500 first:mt-0"
              >
                {it.heading}
              </p>
            ) : (
              <NavLink
                key={it.to}
                to={it.to}
                end={it.end}
                className={link}
              >
                <it.icon size={16} strokeWidth={1.9} />
                {it.label}
              </NavLink>
            )
          )}
        </nav>

        {/* USER PROFILE */}
        <div className="mt-3 flex items-center gap-2.5 rounded-lg bg-white/[0.07] p-2.5">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#fbbf9d] to-[#fb7185] text-[10px] font-bold">
            {initials(name)}
          </span>

          <div className="min-w-0 leading-tight">
            <p className="truncate text-xs font-semibold">
              {me?.full_name || "Signed in"}
            </p>

            <p className="truncate text-[10px] text-slate-400">
              {ROLE_LABEL[area]}
            </p>
          </div>
        </div>
      </aside>

      {/* MAIN APPLICATION AREA */}
      <div className="flex min-w-0 flex-1 flex-col">

        {/* TOP HEADER */}
        <header
          className="z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b px-4 transition-colors duration-300 sm:px-6"
          style={{
            backgroundColor: theme.panel,
            borderColor: theme.border,
          }}
        >
          <div
            className="flex min-w-0 items-center gap-2 text-[15px] font-semibold"
            style={{ color: theme.heading }}
          >
            <Shield size={16} className="text-[#1686c7] md:hidden" />

            <span className="truncate">
              {me?.contact?.customer_name ?? TITLE[area]}
            </span>
          </div>

          <div className="flex items-center gap-3">

            {/* THEME SWITCH */}
            <button
              type="button"
              onClick={() => setIsDark((prev) => !prev)}
              aria-label={
                isDark ? "Switch to light mode" : "Switch to dark mode"
              }
              title={
                isDark ? "Switch to light mode" : "Switch to dark mode"
              }
              className="flex h-8 w-8 items-center justify-center rounded-lg border transition hover:scale-105"
              style={{
                backgroundColor: theme.panel,
                borderColor: theme.border,
                color: theme.heading,
              }}
            >
              {isDark ? <Sun size={16} /> : <Moon size={16} />}
            </button>

            {/* USER EMAIL */}
            <span
              className="hidden text-xs sm:inline"
              style={{ color: theme.muted }}
            >
              {me?.email}
            </span>

            {/* SIGN OUT */}
            <button
              type="button"
              disabled={signingOut}
              onClick={handleSignOut}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-semibold transition hover:opacity-80 disabled:cursor-not-allowed disabled:opacity-60"
              style={{
                backgroundColor: theme.panel,
                borderColor: theme.border,
                color: theme.text,
              }}
            >
              <LogOut size={14} />
              Sign out
            </button>
          </div>
        </header>

        {/* MOBILE NAVIGATION */}
        <nav
          className="flex gap-1 overflow-x-auto border-b px-3 py-1.5 transition-colors duration-300 md:hidden"
          style={{
            backgroundColor: theme.panel,
            borderColor: theme.border,
          }}
        >
          {items
            .filter((i) => i.to)
            .map((it) => (
              <NavLink
                key={it.to}
                to={it.to}
                end={it.end}
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-semibold ${
                    isActive
                      ? "bg-[#1686c7] text-white"
                      : isDark
                        ? "text-slate-300"
                        : "text-slate-600"
                  }`
                }
              >
                {it.label}
              </NavLink>
            ))}
        </nav>

        {/* DASHBOARD CONTENT */}
        <main
          className="relative min-h-0 flex-1 overflow-y-auto transition-colors duration-300"
          style={{ backgroundColor: theme.background }}
        >
          {/* TRANSPARENT CVTS BACKGROUND ICON */}
          <img
            src="/brand/cvts_icon_transparent.svg"
            alt=""
            aria-hidden="true"
            className="pointer-events-none fixed left-1/2 top-1/2 z-0 w-[420px] -translate-x-1/2 -translate-y-1/2 select-none object-contain"
            style={{ opacity: theme.watermark }}
          />

          {/* PAGE CONTENT */}
          <div className="relative z-10">
            <Outlet />
          </div>
        </main>
      </div>

      {/* FULL SCREEN SIGN OUT LOADING OVERLAY */}
      {signingOut && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-[#394754]/95">
          <CVTSLoader text="Signing out..." />
        </div>
      )}
    </div>
  );
}