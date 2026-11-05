import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../state/useAuth";

export default function LoginPage() {
  const { signIn, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

    if (isAuthenticated) return <Navigate to="/" replace />;

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await signIn(email.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err.message ?? "Sign in failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#f3f6f8] px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-300 to-sky-500 text-[#082b43] shadow-lg">
            <span className="text-sm font-black tracking-[-0.08em]">CVTS</span>
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-[#26384a]">
            Service Desk
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Sign in to continue
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="rounded-xl border border-[#e2eaf0] bg-white p-5 shadow-[0_10px_28px_rgba(20,58,82,0.06)]"
        >
          {error && (
            <div className="mb-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <label className="block text-xs font-semibold text-slate-600">
            Email
            <input
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
            />
          </label>

          <label className="mt-3 block text-xs font-semibold text-slate-600">
            Password
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7] focus:ring-2 focus:ring-blue-100"
            />
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="mt-5 inline-flex h-10 w-full items-center justify-center rounded bg-gradient-to-r from-[#087ec4] to-[#1268d5] text-sm font-semibold text-white shadow-[0_5px_14px_rgba(18,104,213,0.2)] transition hover:-translate-y-px disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <p className="mt-4 text-center text-[11px] text-slate-400">
          Demo user: create one in Supabase Studio → Authentication → Users
        </p>
      </div>
    </div>
  );
}