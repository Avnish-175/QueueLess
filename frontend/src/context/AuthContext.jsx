import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  refreshAccessToken,
  registerUser,
} from "../api/index.js";

const AuthContext = createContext(null);

const ACCESS_KEY = "ql_access_token";
const REFRESH_KEY = "ql_refresh_token";

export function AuthProvider({ children }) {
  const [accessToken, setAccessToken] = useState(() =>
    sessionStorage.getItem(ACCESS_KEY)
  );
  const [refreshToken, setRefreshToken] = useState(() =>
    sessionStorage.getItem(REFRESH_KEY)
  );
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(sessionStorage.getItem(ACCESS_KEY)));

  const clearSession = useCallback(() => {
    sessionStorage.removeItem(ACCESS_KEY);
    sessionStorage.removeItem(REFRESH_KEY);
    setAccessToken(null);
    setRefreshToken(null);
    setUser(null);
  }, []);

  const saveTokens = useCallback((access, refresh) => {
    sessionStorage.setItem(ACCESS_KEY, access);
    sessionStorage.setItem(REFRESH_KEY, refresh);
    setAccessToken(access);
    setRefreshToken(refresh);
  }, []);

  const loadProfile = useCallback(
    async (token, currentRefresh) => {
      try {
        const profile = await fetchCurrentUser(token);
        setUser(profile);
      } catch (err) {
        if (err.status === 401 && currentRefresh) {
          try {
            const refreshed = await refreshAccessToken(currentRefresh);
            saveTokens(refreshed.access_token, refreshed.refresh_token);
            const profile = await fetchCurrentUser(refreshed.access_token);
            setUser(profile);
            return;
          } catch {
            clearSession();
          }
        } else {
          clearSession();
        }
      } finally {
        setLoading(false);
      }
    },
    [clearSession, saveTokens]
  );

  useEffect(() => {
    if (accessToken) {
      loadProfile(accessToken, refreshToken);
    } else {
      setLoading(false);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    function handleTokensRefreshed(event) {
      const nextAccess = event.detail?.accessToken;
      const nextRefresh = event.detail?.refreshToken;
      if (nextAccess) setAccessToken(nextAccess);
      if (nextRefresh) setRefreshToken(nextRefresh);
    }
    window.addEventListener("queueless:tokens-refreshed", handleTokensRefreshed);
    window.addEventListener("queueless:session-expired", clearSession);
    return () => {
      window.removeEventListener("queueless:tokens-refreshed", handleTokensRefreshed);
      window.removeEventListener("queueless:session-expired", clearSession);
    };
  }, [clearSession]);

  const login = useCallback(
    async (email, password) => {
      const tokens = await loginUser(email, password);
      saveTokens(tokens.access_token, tokens.refresh_token);
      const profile = await fetchCurrentUser(tokens.access_token);
      setUser(profile);
      return profile;
    },
    [saveTokens]
  );

  const register = useCallback(async (payload) => {
    return registerUser(payload);
  }, []);

  const logout = useCallback(async () => {
    if (refreshToken && accessToken) {
      try {
        await logoutUser(refreshToken, accessToken);
      } catch (err) {
        if (err.status === 401) {
          try {
            const refreshed = await refreshAccessToken(refreshToken);
            await logoutUser(refreshed.refresh_token, refreshed.access_token);
          } catch {
            // Local credentials are still cleared if the session cannot be revoked.
          }
        }
      }
    }
    clearSession();
  }, [accessToken, refreshToken, clearSession]);

  const getToken = useCallback(() => accessToken, [accessToken]);

  const memberships = useMemo(
    () => (user?.memberships || []).filter((m) => m.is_active),
    [user]
  );

  const staffMemberships = useMemo(
    () => memberships.filter((m) => m.role === "staff" || m.role === "admin"),
    [memberships]
  );

  const adminMemberships = useMemo(
    () => memberships.filter((m) => m.role === "admin"),
    [memberships]
  );

  const value = useMemo(
    () => ({
      user,
      accessToken,
      loading,
      memberships,
      staffMemberships,
      adminMemberships,
      isAuthenticated: Boolean(user && accessToken),
      getToken,
      login,
      register,
      logout,
    }),
    [
      user,
      accessToken,
      loading,
      memberships,
      staffMemberships,
      adminMemberships,
      getToken,
      login,
      register,
      logout,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
