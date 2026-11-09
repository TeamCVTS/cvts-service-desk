import { useNavigate } from "react-router-dom";
import { workspaceRoles } from "../../AppLayout.jsx";
import { useSession } from "../state/useSession.js";

const ROLE_TO_PATH = {
  Requester: "/requester",
  "Service desk agent": "/agent",
  "Group lead / Manager": "/manager",
  Administrator: "/admin",
};

const ROLE_DESCRIPTIONS = {
  Requester: "Raise incidents, follow tickets and browse the knowledge base.",
  "Service desk agent": "Work the ticket queue, respond and resolve requests.",
  "Group lead / Manager": "Monitor group workload, SLAs and ticket flow.",
  Administrator: "Manage customers, resolver groups and service settings.",
};

export default function RoleSelection() {
  const navigate = useNavigate();
  const { setRole } = useSession();

  function pick(role) {
    setRole(role);
    navigate(ROLE_TO_PATH[role]);
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f3f6f8] px-4 py-10 text-[#394754]">
      <div className="w-full max-w-4xl">
        <div className="mb-8 text-center">
          <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-[#8b7bff]">
            CVTS Service Desk
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-[#26384a]">
            Choose a workspace
          </h1>
          <p className="mt-2 text-xs text-slate-500">
            Demo role selection — not a sign-in. Each workspace shows the
            service desk from one perspective.
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {Object.entries(workspaceRoles).map(([label, config]) => (
            <button
              key={label}
              type="button"
              onClick={() => pick(label)}
              className="group rounded-xl border border-[#e1e9ef] bg-white p-5 text-left transition hover:-translate-y-0.5 hover:border-[#b8d9eb] hover:shadow-[0_10px_28px_rgba(20,58,82,0.08)]"
            >
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-[#9e8cff] to-[#6254e8] text-[11px] font-bold text-white">
                  {config.initials}
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-[#3c4856] group-hover:text-[#087ec1]">
                    {label}
                  </p>
                  <p className="truncate text-[11px] text-slate-500">
                    {config.identity}
                  </p>
                </div>
              </div>
              <p className="mt-3 text-xs leading-5 text-slate-600">
                {ROLE_DESCRIPTIONS[label]}
              </p>
            </button>
          ))}
        </div>
      </div>
    </main>
  );
}