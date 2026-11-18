import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { supabase } from "../lib/supabase";
import { api } from "../lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [me, setMe] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let mounted = true;
    supabase.auth.getSession().then(({ data }) => {
      if (!mounted) return;
      setSession(data.session);
      if (!data.session) setLoading(false);
    });
    const { data: sub } = supabase.auth.onAuthStateChange((_e, sess) => {
      setSession(sess);
      if (!sess) {
        setMe(null);
        setLoading(false);
      }
    });
    return () => {
      mounted = false;
      sub.subscription.unsubscribe();
    };
  }, []);

  const userId = session?.user?.id;
  useEffect(() => {
    if (!userId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .me()
      .then((data) => !cancelled && setMe(data))
      .catch((err) => !cancelled && setError(err.message ?? "Failed to load your profile"))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [userId]);

  // A role revoked or changed on the server takes effect when the user returns to the tab.
  const lastCheck = useRef(Date.now());
  useEffect(() => {
    if (!userId) return;
    const onFocus = async () => {
      if (Date.now() - lastCheck.current < 15000) return;
      lastCheck.current = Date.now();
      try {
        setMe(await api.me());
        setError(null);
      } catch (e) {
        if (e.status === 403) { setMe(null); setError(e.message); }
      }
    };
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [userId]);

  const signIn = useCallback(async (email, password) => {
    const { error: err } = await supabase.auth.signInWithPassword({ email, password });
    if (err) throw err;
  }, []);

  const signOut = useCallback(async () => {
    await supabase.auth.signOut();
    setMe(null);
    setError(null);
  }, []);

  const hasRole = useCallback((role) => Boolean(me?.roles?.includes(role)), [me]);
  const isAgent = Boolean(me?.area === "admin" || me?.roles?.some((r) => ["agent", "group_lead"].includes(r)));

  const value = useMemo(
    () => ({
      session,
      me,
      loading,
      error,
      isAuthenticated: Boolean(session),
      area: me?.area ?? null, // "admin" | "agent" | "customer"
      isAdmin: me?.area === "admin",
      isStaff: me?.area === "admin" || me?.area === "agent",
      isAgent,
      hasRole,
      isApprover: Boolean(me?.roles?.some((r) => ["tenant_admin", "platform_admin", "group_lead"].includes(r))),
      signIn,
      signOut,
    }),
    [session, me, loading, error, signIn, signOut, isAgent, hasRole],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export const homeFor = (area) => ({ admin: "/admin", agent: "/agent", customer: "/portal" })[area] ?? "/login";
