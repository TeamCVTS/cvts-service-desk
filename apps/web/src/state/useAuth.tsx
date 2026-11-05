import { createContext, useContext, useEffect, useState } from "react";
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

    const { data: sub } = supabase.auth.onAuthStateChange((_event, sess) => {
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

  // When we have a session but no /me yet, fetch it
  useEffect(() => {
    if (!session) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .me()
      .then((data) => {
        if (!cancelled) setMe(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message ?? "Failed to load profile");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [session]);

 /** @param {string} email @param {string} password */
async function signIn(email, password) {
    const { error: err } = await supabase.auth.signInWithPassword({
      email,
      password,
    });
    if (err) throw err;
  }

  async function signOut() {
    await supabase.auth.signOut();
    setMe(null);
  }

    const hasRole = (role) => Boolean(me?.roles?.includes(role));
  const isRequester =
    hasRole("requester") &&
    !me?.roles?.some((r) =>
      ["agent", "tenant_admin", "platform_admin", "group_lead"].includes(r),
    );
  const isAgent = me?.roles?.some((r) =>
    ["agent", "tenant_admin", "platform_admin", "group_lead"].includes(r),
  );

  const value = {
    session,
    user: session?.user ?? null,
    me,
    loading,
    error,
    signIn,
    signOut,
    isAuthenticated: Boolean(session && me),
    hasRole,
    isRequester,
    isAgent,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}