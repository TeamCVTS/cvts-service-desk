
import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { Sun, Moon, Loader2, LockKeyhole, ArrowLeft, MailCheck } from "lucide-react";
import { supabase } from "../lib/supabase";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");

  // Use the same saved theme as LoginPage
  const [isDark, setIsDark] = useState(() => {
    return localStorage.getItem("cvts-theme") !== "light";
  });

  useEffect(() => {
    localStorage.setItem("cvts-theme", isDark ? "dark" : "light");
  }, [isDark]);

  const theme = isDark
    ? {
        background: "#394754",
        panel: "#465968",
        input: "#394754",
        border: "#687D8C",
        heading: "#FFFFFF",
        text: "#D6E0E7",
        muted: "#AAB9C4",
        link: "#8CCDF0",
        toggle: "#465968",
      }
    : {
        background: "#EDF2F6",
        panel: "#FFFFFF",
        input: "#F1F5F8",
        border: "#CBD5DF",
        heading: "#26384A",
        text: "#475569",
        muted: "#64748B",
        link: "#087DB8",
        toggle: "#FFFFFF",
      };

  async function submit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError("");

    try {
      const { error: err } = await supabase.auth.resetPasswordForEmail(
        email.trim(),
        {
          redirectTo: `${window.location.origin}/reset-password`,
        }
      );

      if (err) throw err;

      setSent(true);
    } catch (err) {
      setError(err.message ?? "Could not send reset email");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main
      className="relative flex min-h-screen items-center justify-center overflow-hidden px-4 py-20 transition-colors duration-300"
      style={{
        backgroundColor: theme.background,
        backgroundImage: "url('/brand/cvts_icon_transparent.svg')",
        backgroundSize: "800px",
        backgroundPosition: "center center",
        backgroundRepeat: "no-repeat",
      }}
    >
      {/* TOP LEFT BRANDING */}
      <div className="absolute left-6 top-6 flex items-center gap-3">
        <img
          src="/brand/cvts_icon_transparent.svg"
          alt="CVTS"
          style={{ height: 36, width: "auto" }}
        />
        <span
          className="text-base font-bold tracking-wide"
          style={{ color: theme.heading }}
        >
          CVTS Service Desk
        </span>
      </div>

      {/* THEME SWITCH */}
      <button
        type="button"
        onClick={() => setIsDark((prev) => !prev)}
        aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
        title={isDark ? "Switch to light mode" : "Switch to dark mode"}
        className="absolute right-6 top-6 flex h-10 w-10 items-center justify-center rounded-xl border shadow-sm transition hover:scale-105"
        style={{
          backgroundColor: theme.toggle,
          borderColor: theme.border,
          color: theme.heading,
        }}
      >
        {isDark ? <Sun size={19} /> : <Moon size={19} />}
      </button>

      {/* MAIN CARD */}
      <div
        className="w-full max-w-md overflow-hidden rounded-2xl shadow-[0_20px_50px_rgba(0,0,0,0.18)] transition-colors duration-300"
        style={{ backgroundColor: theme.panel }}
      >
        <div className="p-7 sm:p-9">

          {!sent ? (
            <>
              {/* ICON */}
              <div
                className="mb-6 flex h-14 w-14 items-center justify-center rounded-2xl"
                style={{ backgroundColor: theme.input }}
              >
                <LockKeyhole size={27} color="#1686C7" />
              </div>

              <h1
                className="text-2xl font-bold"
                style={{ color: theme.heading }}
              >
                Forgot password?
              </h1>

              <p
                className="mt-2 text-sm leading-6"
                style={{ color: theme.text }}
              >
                No worries. Enter your registered email address and
                we'll send you a link to reset your password.
              </p>

              {error && (
                <div className="mt-5 rounded-lg border border-rose-400/40 bg-rose-500/10 px-3 py-3 text-xs text-rose-600">
                  {error}
                </div>
              )}

              <form onSubmit={submit} className="mt-7 space-y-5">

                {/* EMAIL */}
                <label
                  className="block text-xs font-semibold"
                  style={{ color: theme.text }}
                >
                  Email address

                  <input
                    type="email"
                    required
                    autoFocus
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Enter your email"
                    className="mt-2 h-11 w-full rounded-lg border px-3 text-sm outline-none transition focus:border-[#1686C7] focus:ring-2 focus:ring-[#1686C7]/30"
                    style={{
                      backgroundColor: theme.input,
                      borderColor: theme.border,
                      color: theme.heading,
                    }}
                  />
                </label>

                {/* SUBMIT */}
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#1686C7] text-sm font-semibold text-white shadow-md transition hover:bg-[#1173AC] disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {submitting && (
                    <Loader2 size={16} className="animate-spin" />
                  )}
                  {submitting ? "Sending..." : "Send reset link"}
                </button>

              </form>

              {/* BACK TO LOGIN */}
              <Link
                to="/login"
                className="mt-6 flex items-center justify-center gap-2 text-xs font-semibold transition hover:underline"
                style={{ color: theme.link }}
              >
                <ArrowLeft size={14} />
                Back to sign in
              </Link>
            </>
          ) : (
            <>
              {/* SUCCESS SCREEN */}
              <div
                className="mb-6 flex h-14 w-14 items-center justify-center rounded-2xl"
                style={{ backgroundColor: theme.input }}
              >
                <MailCheck size={29} color="#1686C7" />
              </div>

              <h1
                className="text-2xl font-bold"
                style={{ color: theme.heading }}
              >
                Check your email
              </h1>

              <p
                className="mt-3 text-sm leading-6"
                style={{ color: theme.text }}
              >
                If an account exists for{" "}
                <strong style={{ color: theme.heading }}>
                  {email}
                </strong>
                , a password reset link has been sent.
              </p>

              <div
                className="mt-5 rounded-lg border p-3 text-xs leading-5"
                style={{
                  backgroundColor: theme.input,
                  borderColor: theme.border,
                  color: theme.muted,
                }}
              >
                Please check your inbox and spam folder.

                <p className="mt-2">
                  For local development, check Mailpit:
                  <a
                    href="http://127.0.0.1:54324"
                    target="_blank"
                    rel="noreferrer"
                    className="ml-1 font-semibold underline"
                    style={{ color: theme.link }}
                  >
                    Open Mailpit
                  </a>
                </p>
              </div>

              <Link
                to="/login"
                className="mt-6 flex items-center justify-center gap-2 text-xs font-semibold transition hover:underline"
                style={{ color: theme.link }}
              >
                <ArrowLeft size={14} />
                Back to sign in
              </Link>
            </>
          )}
        </div>
      </div>
    </main>
  );
}