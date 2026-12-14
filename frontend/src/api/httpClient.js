const DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1";
const ACCESS_KEY = "ql_access_token";
const REFRESH_KEY = "ql_refresh_token";

let refreshInFlight = null;

export function getApiBaseUrl() {
  return import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL;
}

async function rotateSessionTokens() {
  const refreshToken = sessionStorage.getItem(REFRESH_KEY);
  if (!refreshToken) return null;

  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const response = await fetch(`${getApiBaseUrl()}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!response.ok) {
          sessionStorage.removeItem(ACCESS_KEY);
          sessionStorage.removeItem(REFRESH_KEY);
          window.dispatchEvent(new Event("queueless:session-expired"));
          return null;
        }
        const tokens = await response.json();
        if (!tokens?.access_token || !tokens?.refresh_token) {
          throw new Error("Invalid refresh response.");
        }
        sessionStorage.setItem(ACCESS_KEY, tokens.access_token);
        sessionStorage.setItem(REFRESH_KEY, tokens.refresh_token);
        window.dispatchEvent(
          new CustomEvent("queueless:tokens-refreshed", {
            detail: {
              accessToken: tokens.access_token,
              refreshToken: tokens.refresh_token,
            },
          })
        );
        return tokens.access_token;
      } catch {
        sessionStorage.removeItem(ACCESS_KEY);
        sessionStorage.removeItem(REFRESH_KEY);
        window.dispatchEvent(new Event("queueless:session-expired"));
        return null;
      } finally {
        refreshInFlight = null;
      }
    })();
  }
  return refreshInFlight;
}

export async function apiRequest(
  path,
  options = {},
  alreadyRetried = false
) {
  const { method = "GET", body, token } = options;
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch (networkErr) {
    console.error(`[apiRequest] Network/CORS error on ${method} ${path}:`, networkErr);
    throw new Error(
      "Unable to reach the QueueLess backend. Please check that the server is running."
    );
  }

  if (
    response.status === 401 &&
    token &&
    !alreadyRetried &&
    !path.startsWith("/auth/")
  ) {
    const freshAccessToken = await rotateSessionTokens();
    if (freshAccessToken) {
      return apiRequest(
        path,
        { ...options, token: freshAccessToken },
        true
      );
    }
  }

  if (response.status === 204) return null;

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const defaultMessages = {
      401: "Authentication required. Please sign in again.",
      403: "You do not have permission to perform this action.",
      404: "The requested resource was not found.",
      422: "The submitted data is invalid.",
      500: "An unexpected server error occurred. Please try again later.",
    };
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : Array.isArray(data?.detail)
        ? data.detail.map((item) => item.msg || "Invalid request").join(", ")
        : defaultMessages[response.status] ||
          (response.status >= 500
            ? defaultMessages[500]
            : `Request failed (${response.status}).`);
    console.error(`[apiRequest] HTTP ${response.status} on ${method} ${path}:`, detail);
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  }

  return data;
}
