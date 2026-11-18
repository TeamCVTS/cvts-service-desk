import { useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../lib/supabase";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const { error: err } = await supabase.auth.resetPasswordForEmail(
        email.trim(),
        { redirectTo: `${window.location.origin}/reset-password` }
      );
      if (err) throw err;
      setSent(true);
    } catch (err) {
      setError(err.message ?? "Could not send reset email");
    } finally {
      setSubmitting(false);
    }
  }

  if (sent) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#f3f6f8] px-4">
        <div className="w-full max-w-sm rounded-xl border border-[#e2eaf0] bg-white p-6 text-center">
          <h1 className="text-lg font-semibold text-[#26384a]">Check your email</h1>
          <p className="mt-2 text-xs text-slate-500">
            If an account exists for <strong>{email}</strong>, a reset link has been sent.
          </p>
          <p className="mt-3 text-[11px] text-slate-400">
            Check your local Mailpit at <code>http://127.0.0.1:54324</code>
          </p>
          <Link to="/login" className="mt-4 inline-block text-xs font-semibold text-[#1686c7] hover:underline">
            Back to sign in
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f3f6f8] px-4">
      <div className="w-full max-w-sm">
        <form onSubmit={submit} className="rounded-xl border border-[#e2eaf0] bg-white p-5 shadow-sm">
          <h1 className="text-lg font-semibold text-[#26384a]">Forgot password</h1>
          <p className="mt-1 text-xs text-slate-500">
            Enter your email and we'll send you a reset link.
          </p>

          {error && (
            <div className="mt-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <label className="mt-4 block text-xs font-semibold text-slate-600">
            Email
            <input
              type="email"
              required
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7]"
            />
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="mt-4 h-10 w-full rounded bg-[#087df0] text-sm font-semibold text-white hover:bg-[#086fd3] disabled:opacity-60"
          >
            {submitting ? "Sending…" : "Send reset link"}
          </button>

          <Link to="/login" className="mt-3 block text-center text-xs text-slate-500 hover:underline">
            Back to sign in
          </Link>
        </form>
      </div>
    </main>
  );
}