import { apiRequest } from "./httpClient.js";

export function fetchOrganizations() {
  return apiRequest("/organizations", { method: "GET" });
}

export function fetchOrganizationServices(orgId) {
  return apiRequest(`/organizations/${orgId}/services`, { method: "GET" });
}

export function createOrganizationService(orgId, payload, token) {
  return apiRequest(`/organizations/${orgId}/services`, {
    method: "POST",
    body: payload,
    token,
  });
}

export function updateOrganizationService(orgId, serviceId, payload, token) {
  return apiRequest(`/organizations/${orgId}/services/${serviceId}`, {
    method: "PATCH",
    body: payload,
    token,
  });
}

export function fetchOrganizationCounters(orgId, token) {
  return apiRequest(`/organizations/${orgId}/counters`, {
    method: "GET",
    token,
  });
}

export function createOrganizationCounter(orgId, payload, token) {
  return apiRequest(`/organizations/${orgId}/counters`, {
    method: "POST",
    body: payload,
    token,
  });
}

export function updateCounterStatus(orgId, counterId, status, token) {
  return apiRequest(`/organizations/${orgId}/counters/${counterId}/status`, {
    method: "PATCH",
    body: { status },
    token,
  });
}

export function assignCounterStaff(orgId, counterId, assigned_staff_id, token) {
  return apiRequest(
    `/organizations/${orgId}/counters/${counterId}/assign-staff`,
    {
      method: "PATCH",
      body: { assigned_staff_id: assigned_staff_id || null },
      token,
    }
  );
}

export function fetchOrganizationStaff(orgId, token) {
  return apiRequest(`/organizations/${orgId}/staff`, {
    method: "GET",
    token,
  });
}

export function addOrganizationStaff(orgId, email, token) {
  return apiRequest(`/organizations/${orgId}/staff`, {
    method: "POST",
    body: { email },
    token,
  });
}

export function deactivateOrganizationStaff(orgId, userId, token) {
  return apiRequest(`/organizations/${orgId}/staff/${userId}/deactivate`, {
    method: "PATCH",
    token,
  });
}

export function reactivateOrganizationStaff(orgId, userId, token) {
  return apiRequest(`/organizations/${orgId}/staff/${userId}/reactivate`, {
    method: "PATCH",
    token,
  });
}
