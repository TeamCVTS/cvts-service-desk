
import { useState, useEffect } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Loader2, Sun, Moon } from "lucide-react";
import { homeFor, useAuth } from "../state/useAuth";
import CVTSLoader from "../components/ui/CVTSLoader";

export default function LoginPage() {
  const { signIn, session, me } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Load saved theme
  const [isDark, setIsDark] = useState(() => {
    return localStorage.getItem("cvts-theme") !== "light";
  });

  // Save theme preference
  useEffect(() => {
    localStorage.setItem("cvts-theme", isDark ? "dark" : "light");
  }, [isDark]);

  // Theme colours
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
        toggleBorder: "#687D8C",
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
        toggleBorder: "#CBD5DF",
      };

  if (session && me) return <Navigate to={homeFor(me)} replace />;

  async function submit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError("");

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
    <div
      className="relative flex min-h-screen items-center justify-center overflow-hidden p-4 transition-colors duration-300"
      style={{
        backgroundColor: theme.background,
        backgroundImage: "url('/brand/cvts_icon_transparent.svg')",
        backgroundSize: "800px",
        backgroundPosition: "center center",
        backgroundRepeat: "no-repeat",
      }}
    >
      {/* TOP LEFT BRANDING */}
      <div className="absolute left-6 top-6 z-10 flex items-center gap-3">
        <img
          src="/brand/cvts_icon_transparent.svg"
          alt="CVTS"
          style={{ height: 36, width: "auto" }}
        />
        <span
          className="text-base font-bold tracking-wide drop-shadow-md"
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
        className="absolute right-6 top-6 z-20 flex h-10 w-10 items-center justify-center rounded-xl border shadow-sm transition hover:scale-105"
        style={{
          backgroundColor: theme.toggle,
          borderColor: theme.toggleBorder,
          color: theme.heading,
        }}
      >
        {isDark ? <Sun size={19} /> : <Moon size={19} />}
      </button>

      {/* MAIN LOGIN CARD */}
      <div
        className="relative z-10 flex w-full max-w-6xl overflow-hidden rounded-3xl shadow-[0_20px_50px_rgba(0,0,0,0.20)] transition-colors duration-300"
        style={{ backgroundColor: theme.panel }}
      >

        {/* LEFT BANNER */}
        <div
          className="hidden w-1/2 flex-col items-center justify-center p-12 text-center transition-colors duration-300 lg:flex"
          style={{ backgroundColor: theme.panel }}
        >
          <img
            src="/brand/cvts_banner_headset.svg"
            alt="CVTS"
            className="mb-6 w-full max-w-lg object-contain"
          />

          <h2
            className="select-none text-3xl font-bold"
            style={{ color: theme.heading }}
          >
            Service Desk
          </h2>
        </div>

        {/* RIGHT LOGIN FORM */}
        <div
          className="w-full p-8 transition-colors duration-300 sm:p-12 lg:w-1/2"
          style={{ backgroundColor: theme.panel }}
        >
          <div className="mx-auto max-w-sm">

            <h1
              className="text-2xl font-bold"
              style={{ color: theme.heading }}
            >
              Welcome back
            </h1>

            <p
              className="mt-2 text-sm"
              style={{ color: theme.text }}
            >
              Sign in to the CVTS Service Desk
            </p>

            {error && (
              <div className="mt-6 rounded-lg border border-rose-400/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-600">
                {error}
              </div>
            )}

            <form onSubmit={submit} className="mt-8 space-y-5">

              {/* EMAIL */}
              <label
                className="block text-xs font-semibold"
                style={{ color: theme.text }}
              >
                Email

                <input
                  type="email"
                  required
                  autoFocus
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your email"
                  className="mt-1.5 h-11 w-full rounded-lg border px-3 text-sm outline-none transition focus:border-[#1686C7] focus:ring-2 focus:ring-[#1686C7]/30"
                  style={{
                    backgroundColor: theme.input,
                    borderColor: theme.border,
                    color: theme.heading,
                  }}
                />
              </label>

              {/* PASSWORD */}
              <label
                className="block text-xs font-semibold"
                style={{ color: theme.text }}
              >
                Password

                <input
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="mt-1.5 h-11 w-full rounded-lg border px-3 text-sm outline-none transition focus:border-[#1686C7] focus:ring-2 focus:ring-[#1686C7]/30"
                  style={{
                    backgroundColor: theme.input,
                    borderColor: theme.border,
                    color: theme.heading,
                  }}
                />
              </label>

              {/* FORGOT PASSWORD */}
              <div className="flex items-center justify-between">
                <Link
                  to="/forgot-password"
                  className="text-xs font-semibold transition hover:underline"
                  style={{ color: theme.link }}
                >
                  Forgot your password?
                </Link>
              </div>

              {/* SIGN IN BUTTON */}
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#1686C7] text-sm font-semibold text-white shadow-md transition hover:bg-[#1173AC] disabled:cursor-not-allowed disabled:opacity-60"
              >
                {submitting ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    Signing in...
                  </>
                ) : (
                  "Sign in"
                )}
              </button>

            </form>
          </div>
        </div>
      </div>
      {submitting && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#394754]/90">
          <CVTSLoader text="Signing in..." />
        </div>
      )}
    </div>
  );
}
