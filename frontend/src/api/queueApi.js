import { apiRequest } from "./httpClient.js";

export function joinQueue(organization_id, service_id, token) {
  return apiRequest("/queues/join", {
    method: "POST",
    body: { organization_id, service_id },
    token,
  });
}

export function fetchMyActiveTokens(token) {
  return apiRequest("/queues/my-tokens", { method: "GET", token });
}

export function fetchTokenDetails(tokenId, token) {
  return apiRequest(`/queues/tokens/${tokenId}`, { method: "GET", token });
}

export function cancelToken(tokenId, token) {
  return apiRequest(`/queues/tokens/${tokenId}/cancel`, {
    method: "POST",
    token,
  });
}

export function fetchQueueStatus(queueId, token) {
  return apiRequest(`/queues/${queueId}/status`, { method: "GET", token });
}
