import { apiRequest } from "./httpClient.js";

export function fetchAnalyticsSummary(orgId, token) {
  return apiRequest(`/organizations/${orgId}/analytics/summary`, {
    method: "GET",
    token,
  });
}

export function fetchHistoricalAnalytics(orgId, fromDate, toDate, token) {
  const params = new URLSearchParams({
    from_date: fromDate,
    to_date: toDate,
  });
  return apiRequest(
    `/organizations/${orgId}/analytics/historical?${params.toString()}`,
    { method: "GET", token }
  );
}
