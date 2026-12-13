# QueueLess — API Design & Contracts

All REST endpoints are versioned under /api/v1 and use JSON request/response bodies.

## Conventions
- **Authentication:** Bearer JWT (Authorization: Bearer access_token).
- **Authorization:** Organization staff/admin access is based on active OrganizationMembership.
- **AI safety:** The local model can invoke only backend-defined tools. Read-only tools are permission checked; mutation tools create pending approval records and never execute directly.

## Implemented Endpoint Groups

### Authentication (/api/v1/auth)
- POST /auth/register — Register a customer.
- POST /auth/login — Authenticate and receive access and refresh tokens.
- POST /auth/refresh — Rotate refresh token.
- POST /auth/logout — Revoke current refresh session.

### Queues (/api/v1/queues)
- POST /queues/join — Join a service queue.
- GET /queues/my-tokens — List the current user's active tokens.
- GET /queues/tokens/{token_id} — Get token details (owner or active organization staff/admin).
- POST /queues/tokens/{token_id}/cancel — Cancel an eligible waiting token owned by the user.
- GET /queues/{queue_id}/status — Get queue status and the current user's position.

### Organization, Service & Counter Management
- GET /organizations — Discover active organizations (public).
- GET /organizations/{org_id} — Get an active organization (public).
- GET /organizations/{org_id}/services — List active services (public).
- POST /organizations/{org_id}/services — Create a service (admin).
- PATCH /organizations/{org_id}/services/{service_id} — Update a service (admin).
- GET /organizations/{org_id}/counters — List counters (staff/admin).
- POST /organizations/{org_id}/counters — Create a counter (admin).
- PATCH /organizations/{org_id}/counters/{counter_id}/status — Update counter status (assigned staff/admin).
- PATCH /organizations/{org_id}/counters/{counter_id}/assign-staff — Assign/unassign an existing organization member (admin).
- GET /organizations/{org_id}/staff — List organization members with role, active status, and assigned counters (admin).
- POST /organizations/{org_id}/staff — Add an existing registered user as STAFF by email or reactivate an inactive membership (admin).
- PATCH /organizations/{org_id}/staff/{user_id}/deactivate — Deactivate an organization membership without deleting the user (admin).
- PATCH /organizations/{org_id}/staff/{user_id}/reactivate — Reactivate an inactive organization membership (admin).

### Staff Queue Operations (/api/v1/organizations/{org_id})
- POST /organizations/{org_id}/counters/{counter_id}/call-next
- POST /organizations/{org_id}/tokens/{token_id}/start-service
- POST /organizations/{org_id}/tokens/{token_id}/complete
- POST /organizations/{org_id}/tokens/{token_id}/skip
- POST /organizations/{org_id}/tokens/{token_id}/recall

Staff operations use active membership and counter assignment/state-transition checks. GET /organizations/{org_id}/queue-snapshot returns today's waiting tokens and active called/serving tokens for assigned counters (or all counters for admins). The waiting-token list is capped at 20 per service queue; waiting_count reports the full count.

### Analytics (/api/v1/organizations/{org_id}/analytics)
- GET /organizations/{org_id}/analytics/summary — Today's organization-local queue and counter metrics (staff/admin).
- GET /organizations/{org_id}/analytics/historical?from_date=YYYY-MM-DD&to_date=YYYY-MM-DD — Up to 90 inclusive days of daily metrics (admin).

### ML Predictions (/api/v1/predictions)
- GET /predictions/tokens/{token_id} — Remaining wait estimate for an active token (owner or active organization staff/admin).
- POST /predictions/organizations/{org_id}/retrain — Retrain the organization-scoped model (admin).

### AI Assistant (/api/v1/ai) — Phase 8A
- POST /ai/chat — Send a natural-language message to local Ollama/Qwen. Read-only tools execute after authorization; mutation tools create pending approvals only.
- GET /ai/approvals — List up to 50 approval records belonging to the authenticated user.
- POST /ai/approvals/{approval_id}/resolve — Explicitly approve or reject a request using {"approve": true} or {"approve": false}.

AI approvals expire after five minutes. Only the requesting user may resolve them. On approval, the backend revalidates active organization membership and claims the approval before calling the existing queue service. Status values are pending, approved, rejected, executed, expired, and failed. Failed execution is terminal and is not automatically retried to avoid duplicate mutations after ambiguous failures.
