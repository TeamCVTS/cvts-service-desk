import { Link } from "react-router-dom";
import { BarChart3, Building2, FileClock, Server, ShoppingBag, Timer, Users, UsersRound } from "lucide-react";
import { PageHeader } from "../../components/ui";
import { DashboardView } from "../agent/DashboardPage";

const SHORTCUTS = [
  { to: "/admin/users", label: "Users & roles", icon: Users, text: "Add agents and customer logins" },
  { to: "/admin/customers", label: "Customers", icon: Building2, text: "Organisations and contacts" },
  { to: "/admin/groups", label: "Groups", icon: UsersRound, text: "Resolver teams and members" },
  { to: "/admin/catalogue", label: "Service catalogue", icon: ShoppingBag, text: "Forms, approvals, tasks" },
  { to: "/admin/sla", label: "SLA policies", icon: Timer, text: "Response and resolution targets" },
  { to: "/admin/audit", label: "Audit log", icon: FileClock, text: "Who changed what" },
  { to: "/admin/reports", label: "Manager reports", icon: BarChart3, text: "Filtered metrics and CSV exports" },
  { to: "/admin/services", label: "Services", icon: Server, text: "Classify tickets by service" },
];

export default function OverviewPage() {
  return (
    <>
      <PageHeader title="Overview" subtitle="Configuration shortcuts and a live view of the desk." />
      <div className="mx-auto grid max-w-6xl gap-3 px-4 pt-4 sm:grid-cols-2 sm:px-6 lg:grid-cols-3">
        {SHORTCUTS.map((s) => (
          <Link key={s.to} to={s.to} className="flex items-start gap-3 rounded-xl border border-[#e5ebef] bg-white p-3.5 shadow-sm transition hover:border-[#1686c7]">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-sky-50 text-[#1686c7]"><s.icon size={17} /></span>
            <span><span className="block text-sm font-semibold text-[#26384a]">{s.label}</span><span className="text-xs text-slate-500">{s.text}</span></span>
          </Link>
        ))}
      </div>
      <DashboardView />
    </>
  );
}
