# QueueLess — API Design & Contracts

All REST endpoints are versioned under `/api/v1` and use JSON request/response bodies.

## 1. Conventions

- **Authentication:** Bearer JWT (`Authorization: Bearer <access_token>`).
- **Error Format:** Standard JSON envelope:
  ```json
  {
    "detail": "Human-readable error message",
    "code": "QUEUE_CLOSED"
  }
  ```
- **Authorization Scopes:**
  - `Public`: Unauthenticated access.
  - `Customer`: Authenticated user (`customer`, `staff`, or `admin`).
  - `Staff`: User with `staff` or `admin` membership in the target `organization_id`.
  - `Admin`: User with `admin` membership in the target `organization_id`.

---

## 2. Planned Endpoint Groups

### 2.1 Authentication (`/api/v1/auth`)
- `POST /auth/register` — Register a new customer account (`Public`).
- `POST /auth/login` — Authenticate and receive access + refresh tokens (`Public`).
- `POST /auth/refresh` — Refresh an expired access token (`Public` with refresh token).
- `POST /auth/logout` — Revoke current session/refresh token (`Customer`).

### 2.2 Users & Profiles (`/api/v1/users`)
- `GET /users/me` — Get current authenticated user profile and memberships (`Customer`).
- `PATCH /users/me` — Update profile details (`Customer`).

### 2.3 Organizations (`/api/v1/organizations`)
- `GET /organizations` — List active public organizations (`Public` / `Customer`).
- `GET /organizations/{org_id}` — Get organization details (`Public` / `Customer`).
- `POST /organizations` — Create an organization (`Admin`).
- `PATCH /organizations/{org_id}` — Update organization settings (`Admin`).
- `POST /organizations/{org_id}/staff` — Assign staff/admin membership (`Admin`).

### 2.4 Services (`/api/v1/organizations/{org_id}/services`)
- `GET /organizations/{org_id}/services` — List services for an organization (`Public` / `Customer`).
- `POST /organizations/{org_id}/services` — Create a new service (`Admin`).
- `PATCH /organizations/{org_id}/services/{service_id}` — Update service (`Admin`).

### 2.5 Counters (`/api/v1/organizations/{org_id}/counters`)
- `GET /organizations/{org_id}/counters` — List counters and their statuses (`Staff`).
- `POST /organizations/{org_id}/counters` — Create a counter (`Admin`).
- `PATCH /organizations/{org_id}/counters/{counter_id}/status` — Open, pause, or close a counter (`Staff`).

### 2.6 Queue Joining & Token Management (`/api/v1/queues` — Implemented in Phase 3)
- `POST /queues/join` — Join a service queue (`organization_id`, `service_id`) and receive a sequential digital token (`Customer`).
- `GET /queues/my-tokens` — List current user's active tokens (`waiting`, `called`, `serving`) with dynamic positions (`Customer`).
- `GET /queues/tokens/{token_id}` — Get token details (`Customer` owner or active `Staff`/`Admin` in that organization).
- `POST /queues/tokens/{token_id}/cancel` — Cancel an active `waiting` token (`Customer` owner).
- `GET /queues/{queue_id}/status` — Get live queue status, service info, waiting count, and customer's position if active (`Customer`).

### 2.7 Staff Queue Operations (`/api/v1/organizations/{org_id}` — Implemented in Phase 4)
- `POST /organizations/{org_id}/counters/{counter_id}/call-next` — Atomically call the next `waiting` token for the counter's primary service (`Staff`).
- `POST /organizations/{org_id}/tokens/{token_id}/start-service` — Transition `called -> serving` (`Staff`).
- `POST /organizations/{org_id}/tokens/{token_id}/complete` — Transition `serving -> served` (`Staff`).
- `POST /organizations/{org_id}/tokens/{token_id}/skip` — Transition `waiting`/`called -> skipped` (`Staff`).
- `POST /organizations/{org_id}/tokens/{token_id}/recall` — Recall a `called` token (`called -> called` with `token_recalled` event) (`Staff`).

### 2.8 Notifications (`/api/v1/notifications`)
- `GET /notifications` — List notifications for the authenticated user (`Customer`).
- `PATCH /notifications/{notification_id}/read` — Mark a notification as read (`Customer` owner).

### 2.9 Analytics (`/api/v1/organizations/{org_id}/analytics` — Implemented in Phase 7)
- `GET /organizations/{org_id}/analytics/summary` — Organization-local business-day token counts by status, average join-to-service-start wait, average service duration, and open/total counters (`Staff` / `Admin`).
- `GET /organizations/{org_id}/analytics/historical?from_date=YYYY-MM-DD&to_date=YYYY-MM-DD` — Daily token totals, served/skipped/cancelled counts, average wait, and average service duration for an inclusive range of up to 90 days. Empty dates are returned with zero counts (`Admin`).

### 2.10 ML Predictions (`/api/v1/predictions` — Implemented in Phase 6)
- `GET /predictions/tokens/{token_id}` — Estimate **remaining** minutes until service starts. The ML model predicts total wait from `joined_at` using join-time features, then subtracts elapsed time; the heuristic fallback uses current waiting/called tokens and currently open counters. Returns `expected_service_start_at`, an approximate `uncertainty_range_minutes`, `source` (`ml_model`, `fallback_estimate`, `token_called`, or `already_serving`), and `model_version` (`Customer` owner or active `Staff`/`Admin`).
- `POST /predictions/organizations/{org_id}/retrain` — Trigger supervised model retraining from completed PostgreSQL `QueueToken` records (`Admin`).

### 2.11 AI Assistant (`/api/v1/ai` — Implemented in Phase 8A)
- `POST /ai/chat` — Send a natural-language query to the local Ollama (`qwen2.5:1.5b`) assistant; executes allow-listed read-only tools immediately and creates 5-minute pending `AIActionApproval` records for staff mutation tools (`Customer` / `Staff` / `Admin`).
- `GET /ai/approvals` — List AI action approval requests for the authenticated user.
- `POST /ai/approvals/{approval_id}/resolve` — Explicitly approve (`{"approve": true}`) or reject (`{"approve": false}`) a pending AI-proposed mutation; executes approved staff actions once via `staff_queue_service` after revalidating membership.
