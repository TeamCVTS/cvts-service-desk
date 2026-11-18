import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { homeFor, useAuth } from "../state/useAuth";

export default function LoginPage() {
  const { signIn, isAuthenticated, area, loading } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (isAuthenticated && area && !loading) return <Navigate to={homeFor(area)} replace />;

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await signIn(email.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err.message === "Invalid login credentials" ? "Wrong email or password." : err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-[#0f3d5c] to-[#082b43] px-4">
      <form onSubmit={submit} className="w-full max-w-sm rounded-2xl bg-white p-7 shadow-2xl">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-300 to-sky-500 text-xs font-black tracking-[-0.08em] text-[#082b43]">CV</span>
          <div>
            <h1 className="text-lg font-semibold text-[#26384a]">CVTS Service Desk</h1>
            <p className="text-xs text-slate-500">Sign in to continue</p>
          </div>
        </div>
        <label className="mb-3 block">
          <span className="mb-1 block text-xs font-semibold text-slate-600">Email</span>
          <input type="email" required autoFocus value={email} onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-[#1686c7] focus:outline-none focus:ring-2 focus:ring-sky-100" />
        </label>
        <label className="mb-4 block">
          <span className="mb-1 block text-xs font-semibold text-slate-600">Password</span>
          <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-[#1686c7] focus:outline-none focus:ring-2 focus:ring-sky-100" />
        </label>
        {error && <p className="mb-3 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</p>}
        <button disabled={busy} className="flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-[#1686c7] text-sm font-semibold text-white hover:bg-[#1277b1] disabled:opacity-60">
          {busy && <Loader2 size={15} className="animate-spin" />} Sign in
        </button>
        <div className="mt-4 flex items-center justify-between gap-2 text-[11px]">
          <Link to="/forgot-password" className="font-semibold text-[#1686c7] hover:underline">Forgot password?</Link>
          <span className="text-right text-slate-400">Your administrator or service desk creates your account.</span>
        </div>
      </form>
    </div>
  );
}
