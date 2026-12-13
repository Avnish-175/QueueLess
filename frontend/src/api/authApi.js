import { apiRequest } from "./httpClient.js";

export function loginUser(email, password) {
  return apiRequest("/auth/login", {
    method: "POST",
    body: { email, password },
  });
}

export function registerUser({ email, password, full_name, phone }) {
  return apiRequest("/auth/register", {
    method: "POST",
    body: { email, password, full_name, phone: phone || null },
  });
}

export function refreshAccessToken(refresh_token) {
  return apiRequest("/auth/refresh", {
    method: "POST",
    body: { refresh_token },
  });
}

export function logoutUser(refresh_token, token) {
  return apiRequest("/auth/logout", {
    method: "POST",
    body: { refresh_token },
    token,
  });
}

export function fetchCurrentUser(token) {
  return apiRequest("/users/me", { method: "GET", token });
}
