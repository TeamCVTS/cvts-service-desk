import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { supabase } from "../lib/supabase";
import CVTSLoader from "../components/ui/CVTSLoader";

export default function ResetPasswordPage() {
  const navigate = useNavigate();
  const [ready, setReady] = useState(false);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    // Supabase puts a recovery session in the URL hash after the user clicks the email link.
    // Detect it and confirm the user is actually in a recovery session.
    supabase.auth.getSession().then(({ data }) => {
      if (data.session) {
        setReady(true);
      } else {
        setError("Invalid or expired reset link. Request a new one.");
      }
    });
  }, []);

  async function submit(e) {
    e.preventDefault();
    if (password !== confirm) {
      setError("Passwords do not match");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const { error: err } = await supabase.auth.updateUser({ password });
      if (err) throw err;
      navigate("/", { replace: true });
    } catch (err) {
      setError(err.message ?? "Could not update password");
    } finally {
      setSubmitting(false);
    }
  }

  if (!ready) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#f3f6f8] px-4">
        <div className="w-full max-w-sm rounded-xl border border-rose-200 bg-rose-50 p-5 text-center text-sm text-rose-700">
          {error || "Verifying reset link…"}
        </div>
      </main>
    );
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f3f6f8] px-4">
      <form onSubmit={submit} className="w-full max-w-sm rounded-xl border border-[#e2eaf0] bg-white p-5 shadow-sm">
        <h1 className="text-lg font-semibold text-[#26384a]">Set a new password</h1>

        {error && (
          <div className="mt-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <label className="mt-4 block text-xs font-semibold text-slate-600">
          New password
          <input
            type="password"
            required
            autoFocus
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7]"
          />
        </label>

        <label className="mt-3 block text-xs font-semibold text-slate-600">
          Confirm password
          <input
            type="password"
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            className="mt-1.5 h-10 w-full rounded border border-slate-300 px-3 text-sm font-normal outline-none focus:border-[#1686c7]"
          />
        </label>

        <button
          type="submit"
          disabled={submitting}
          className="mt-4 h-10 w-full rounded bg-[#087df0] text-sm font-semibold text-white hover:bg-[#086fd3] disabled:opacity-60"
        >
          Update password
        </button>
      </form>
         {/* FULL SCREEN LOADING OVERLAY */}
      {submitting && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#394754]/90">
          <CVTSLoader text="Updating password..." />
        </div>
      )}
    </main>
  );
}