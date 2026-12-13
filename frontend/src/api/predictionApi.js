import { apiRequest } from "./httpClient.js";

export function fetchTokenPrediction(tokenId, token) {
  return apiRequest(`/predictions/tokens/${tokenId}`, {
    method: "GET",
    token,
  });
}

export function retrainOrgModel(orgId, token) {
  return apiRequest(`/predictions/organizations/${orgId}/retrain`, {
    method: "POST",
    token,
  });
}
