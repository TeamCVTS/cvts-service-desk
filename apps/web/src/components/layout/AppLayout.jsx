import { NavLink, useNavigate } from "react-router-dom";
import { Building2, Home, LogOut, Ticket } from "lucide-react";
import { useAuth } from "../../state/useAuth";
import { initials } from "../../lib/format";

export default function AppLayout({ children }) {
  const { me, user, signOut, isRequester } = useAuth();
  const navigate = useNavigate();

  const NAV = isRequester
    ? [
        { to: "/portal", label: "Home", icon: Home },
        { to: "/portal/tickets", label: "My tickets", icon: Ticket },
      ]
    : [
        { to: "/tickets", label: "Tickets", icon: Ticket },
        { to: "/admin/customers", label: "Customers", icon: Building2 },
      ];

  async function handleSignOut() {
    await signOut();
    navigate("/login", { replace: true });
  }

  return (
    <div className="flex h-screen min-h-[600px] overflow-hidden bg-[#f3f6f8] text-[#394754]">
      <aside className="cvts-sidebar z-30 flex w-[76px] shrink-0 flex-col items-center py-3 text-white">
        <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-300 to-sky-500 text-[#082b43] shadow-[0_8px_24px_rgba(34,211,238,0.2)]">
          <span className="text-[11px] font-black tracking-[-0.08em]">CV</span>
        </div>
        <nav className="flex w-full flex-1 flex-col items-center gap-1.5">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              title={label}
              end={to === "/portal" || to === "/tickets"}
              className={({ isActive }) =>
                `relative flex h-[58px] w-[62px] flex-col items-center justify-center gap-1 rounded-xl text-[10px] font-medium transition ${
                  isActive
                    ? "bg-white/[0.12] text-white"
                    : "text-slate-400 hover:bg-white/[0.07] hover:text-white"
                }`
              }
            >
              <Icon size={18} strokeWidth={1.9} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="mt-2 flex h-9 w-9 items-center justify-center rounded-full border border-white/20 bg-gradient-to-br from-[#fbbf9d] to-[#fb7185] text-[10px] font-bold text-white shadow-lg shadow-black/20">
          {initials(me?.email ?? user?.email ?? "U")}
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="cvts-topbar z-20 flex h-[62px] shrink-0 items-center justify-between gap-3 border-b border-[#e5ebef] bg-white px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <h1 className="truncate text-[15px] font-semibold tracking-[-0.02em] text-[#26384a] sm:text-base">
              {isRequester ? "Self-service portal" : "Service Desk"}
            </h1>
          </div>
          <div className="flex shrink-0 items-center gap-3">
            <span className="hidden text-xs text-slate-500 sm:inline">
              {me?.email ?? user?.email}
            </span>
            <button
              type="button"
              onClick={handleSignOut}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
            >
              <LogOut size={14} />
              Sign out
            </button>
          </div>
        </header>
        <div className="relative flex min-h-0 flex-1 flex-col overflow-y-auto">
          {children}
        </div>
      </div>
    </div>
  );
}