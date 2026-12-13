const DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1";

function getErrorMessage(status, data) {
  if (status === 401) return "Session expired or unauthorized. Please sign in again.";
  if (status === 403) return "You are not authorized to perform this action.";
  if (status === 404) return "Requested resource or approval was not found.";
  if (status === 409) return data?.detail || "This action conflicts with the current state.";
  if (status === 410) return "This approval request has expired.";
  if (status === 422) return "Invalid request input. Please check your message.";
  if (status === 503) return "Local AI assistant is currently unavailable.";
  if (status === 504) return "Local AI assistant timed out. Please try again.";
  return data?.detail || "An unexpected error occurred.";
}

async function requestJson(path, { method = "GET", body, token } = {}) {
  const baseUrl = import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL;
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Unable to reach the QueueLess backend.");
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    throw new Error(getErrorMessage(response.status, data));
  }

  return data;
}

export function sendAiChat(message, token) {
  return requestJson("/ai/chat", {
    method: "POST",
    body: { message },
    token,
  });
}

export function fetchAiApprovals(token) {
  return requestJson("/ai/approvals", {
    method: "GET",
    token,
  });
}

export function resolveAiApproval(approvalId, approve, token) {
  return requestJson(`/ai/approvals/${approvalId}/resolve`, {
    method: "POST",
    body: { approve },
    token,
  });
}
