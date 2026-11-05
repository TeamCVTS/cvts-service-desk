import { Navigate } from "react-router-dom";
import { useAuth } from "../../state/useAuth";

export default function ProtectedRoute({ children }) {
  const { isAuthenticated, loading, error } = useAuth();

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#f3f6f8] text-sm text-slate-500">
        Loading…
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#f3f6f8] px-4">
        <div className="max-w-md rounded-lg border border-rose-200 bg-white p-6 text-center shadow-sm">
          <p className="text-sm font-semibold text-rose-700">
            Unable to load your profile
          </p>
          <p className="mt-2 text-xs text-slate-600">{error}</p>
          <p className="mt-3 text-[11px] text-slate-400">
            Check that your user has a tenant_membership row and a tenant_id in
            app_metadata.
          </p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return children;
}