# QueueLess — System Architecture

## 1. System Overview

**QueueLess** is a modular monolithic web application for smart queue management. It replaces physical waiting lines with digital tokens, queue tracking, future wait-time prediction, and a controlled AI assistant.

The initial demonstration domain is a **hospital / clinic**, while the data model is designed for other multi-service organizations.

---

## 2. Architectural Principles

1. **Modular Monolith:** All backend modules live in one FastAPI codebase. No microservices are required for this portfolio project.
2. **Layered Backend:**
   - **API Layer (`app/api/`):** HTTP routing, Pydantic validation, and dependency injection.
   - **Auth & RBAC (`app/auth/`):** JWT authentication, password hashing, and organization-scoped authorization.
   - **Service Layer (`app/services/`):** Business logic for authentication, organizations, queues, and tokens.
   - **Data Layer (`app/db/`, `app/models/`):** SQLAlchemy ORM models and async PostgreSQL session management.
   - Future `app/realtime/`, `app/ml/`, and `app/ai/` modules provide WebSocket, prediction, and assistant capabilities in their respective phases.
3. **PostgreSQL as Single Source of Truth:** Queue records, tokens, and audit events are persisted in PostgreSQL.
4. **Redis is Deferred:** Redis is not required by the current Phase 1–3 implementation. It is planned for a later real-time phase for ephemeral caching, Pub/Sub fanout, and rate limiting; it will not become the authoritative queue store.
5. **Wait-Time Prediction:** The planned predictor estimates actual time from joining until service begins, using historical service and queue-event data. It remains isolated from core queue processing.
6. **Controlled AI Assistant:** The planned Ollama-based assistant will use authorized backend tools. It will not have direct database access or unrestricted mutation privileges.

---

## 3. High-Level Component Diagram

```text
+-----------------------------------------------+
|             Frontend (React + Vite)           |
|       Customer | Staff | Admin interfaces    |
+----------------------+------------------------+
                       | HTTPS / REST
                       v
+-----------------------------------------------+
|              FastAPI Modular Monolith         |
|                                               |
|  API Routes -> Auth / RBAC -> Services        |
|                            |                  |
|                            v                  |
|                    SQLAlchemy ORM             |
+----------------------------+------------------+
                             |
                             v
                    +----------------+
                    |   PostgreSQL   |
                    | Source of Truth|
                    +----------------+

Later phases:
  Redis       -> WebSocket Pub/Sub, cache, rate limits
  Scikit-learn-> Wait-time prediction
  Ollama      -> Tool-enabled AI assistant
```

---

## 4. Implemented Phase 3 Data Flow: Customer Joins a Queue

1. An authenticated customer sends `POST /api/v1/queues/join` with `organization_id` and `service_id`.
2. The API authenticates the customer and delegates to the queue service.
3. The service validates the active organization and service, then derives the business date using the organization's timezone.
4. The service safely obtains the daily queue row and locks it with PostgreSQL `SELECT ... FOR UPDATE`.
5. The next sequential token number is allocated while holding the lock. The token and its `token_created` audit event are committed in the same transaction.
6. A partial unique index prevents a customer from holding more than one active token in the same daily queue.
7. The API returns the token code and dynamically calculated waiting position.

## 5. Future Staff Queue Operations

### 4.2 Staff Token Processing & Multi-Counter Flow (Phase 4)
1. Staff sends `POST /api/v1/organizations/{org_id}/counters/{counter_id}/call-next`.
2. API layer verifies active `staff` or `admin` `OrganizationMembership` for `org_id`.
3. `staff_queue_service` locks the `Counter` row (`SELECT ... FOR UPDATE`), verifies it is `open` and has no active (`called`/`serving`) token, and locks the next `waiting` `QueueToken` (`FOR UPDATE SKIP LOCKED`) for the counter's `primary_service_id` and current business date.
4. The token transitions `waiting -> called` with `counter_id` set, and a `QueueEvent` (`token_called`) is committed in the same transaction.
5. Subsequent staff actions enforce strict state transitions (`called -> serving`, `serving -> served`, `waiting/called -> skipped`, `called -> called` for recall) under row-level locks, with PostgreSQL partial unique index `uq_active_counter_token` guaranteeing at most one active token per counter.

## 6. Future Real-Time, ML, and AI Flows

- **Real-time:** Redis Pub/Sub will fan out queue changes to WebSocket connections after the Redis integration phase.
- **ML:** Historical service-start and completion timestamps will support wait-time model training and evaluation.
- **AI:** Authenticated user requests will be routed through backend tools that enforce the same user and organization permissions as REST endpoints.

## 7. Multi-Organization & Data Isolation

- Each organization owns its services, counters, and daily queues.
- Staff/admin access is granted only through an active `OrganizationMembership` for the target organization.
- Customers can join queues at active organizations and can access their own token details.
- Queue status responses expose aggregate waiting counts and only the requesting customer's own token details.
