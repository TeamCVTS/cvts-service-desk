import { Navigate, Outlet } from "react-router-dom";
import { useSession } from "../state/useSession.js";

/**
 * Structural demo guard.
 *
 * If the currently selected demo role does not match `role`, redirect to the
 * role-selection screen. This is a frontend-only convenience so a user with
 * one demo role cannot land directly on another workspace's URL.
 *
 * It is NOT a security boundary: anything in sessionStorage/localStorage is
 * user-editable in DevTools. Real authorization belongs on the server, when
 * there is one.
 */
export default function RequireRole({ role }) {
  const { role: current } = useSession();
  if (current !== role) {
    return <Navigate to="/" replace />;
  }
  return <Outlet />;
}