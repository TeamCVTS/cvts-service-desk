import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout, { workspaceRoles } from "../AppLayout.jsx";
import RequireRole from "./components/RequireRole.jsx";
import RoleSelection from "./pages/RoleSelection.jsx";

const WORKSPACES = [
  { role: "Requester", path: "/requester" },
  { role: "Service desk agent", path: "/agent" },
  { role: "Group lead / Manager", path: "/manager" },
  { role: "Administrator", path: "/admin" },
];

// Guard against workspaceRoles being renamed upstream in AppLayout.jsx.
for (const ws of WORKSPACES) {
  if (!workspaceRoles[ws.role]) {
    throw new Error(
      `AppLayout.workspaceRoles is missing the role "${ws.role}" used by the router.`,
    );
  }
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<RoleSelection />} />
      {WORKSPACES.map(({ role, path }) => (
        <Route key={role} element={<RequireRole role={role} />}>
          <Route path={path} element={<AppLayout role={role} />} />
        </Route>
      ))}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}