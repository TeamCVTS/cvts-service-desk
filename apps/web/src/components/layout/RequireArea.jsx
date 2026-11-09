import { Navigate, Outlet } from "react-router-dom";
import { useAuth, homeFor } from "../../state/useAuth";
import { Spinner } from "../ui";

/**
 * Gate a section of the app. `allow` lists the areas that may enter.
 * This only decides which screens are shown - the API enforces the same
 * rules on every request, so a hand-typed URL can't reach anything extra.
 */
export default function RequireArea({ allow }) {
  const { isAuthenticated, loading, error, area, signOut } = useAuth();

  if (loading) return <div className="h-screen bg-[#f3f6f8]"><Spinner /></div>;
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  if (error || !area) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#f3f6f8] px-4">
        <div className="max-w-md rounded-xl border border-rose-200 bg-white p-6 text-center shadow-sm">
          <p className="text-sm font-semibold text-rose-700">Your account has no access yet</p>
          <p className="mt-2 text-xs text-slate-600">{error ?? "No role is assigned to this account."} Ask an administrator to add you.</p>
          <button onClick={signOut} className="mt-4 text-xs font-semibold text-[#1686c7] underline">Sign out</button>
        </div>
      </div>
    );
  }
  if (!allow.includes(area)) return <Navigate to={homeFor(area)} replace />;
  return <Outlet />;
}
