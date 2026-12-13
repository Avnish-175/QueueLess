import { apiRequest } from "./httpClient.js";

export function callNextToken(orgId, counterId, token) {
  return apiRequest(`/organizations/${orgId}/counters/${counterId}/call-next`, {
    method: "POST",
    token,
  });
}

export function startTokenService(orgId, tokenId, token) {
  return apiRequest(`/organizations/${orgId}/tokens/${tokenId}/start-service`, {
    method: "POST",
    token,
  });
}

export function completeTokenService(orgId, tokenId, token) {
  return apiRequest(`/organizations/${orgId}/tokens/${tokenId}/complete`, {
    method: "POST",
    token,
  });
}

export function skipToken(orgId, tokenId, token) {
  return apiRequest(`/organizations/${orgId}/tokens/${tokenId}/skip`, {
    method: "POST",
    token,
  });
}

export function recallToken(orgId, tokenId, token) {
  return apiRequest(`/organizations/${orgId}/tokens/${tokenId}/recall`, {
    method: "POST",
    token,
  });
}

export function fetchStaffQueueSnapshot(orgId, token) {
  return apiRequest(`/organizations/${orgId}/queue-snapshot`, {
    method: "GET",
    token,
  });
}
