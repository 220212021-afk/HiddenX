"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  api,
  clearSession,
  getStoredSession,
  saveSession,
  signIn,
  signOut,
  type User,
} from "@/lib/api";

type SessionContextValue = {
  user: User | null;
  ready: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
};

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  const refreshUser = useCallback(async () => {
    setUser(await api<User>("/users/me"));
  }, []);

  useEffect(() => {
    const expired = () => setUser(null);
    window.addEventListener("hiddenx:session-expired", expired);
    const session = getStoredSession();
    if (!session) {
      queueMicrotask(() => setReady(true));
    } else {
      api<User>("/users/me")
        .then(setUser)
        .catch(() => setUser(null))
        .finally(() => setReady(true));
    }
    return () => window.removeEventListener("hiddenx:session-expired", expired);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const session = await signIn(email, password);
    saveSession(session);
    try {
      setUser(await api<User>("/users/me"));
    } catch (error) {
      clearSession();
      throw error;
    }
  }, []);

  const logout = useCallback(async () => {
    const session = getStoredSession();
    try {
      if (session) await signOut(session.refresh_token);
    } finally {
      clearSession();
      setUser(null);
    }
  }, []);

  const value = useMemo(
    () => ({ user, ready, login, logout, refreshUser }),
    [user, ready, login, logout, refreshUser],
  );
  return (
    <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
  );
}

export function useSession() {
  const context = useContext(SessionContext);
  if (!context) throw new Error("useSession must be used within SessionProvider");
  return context;
}
