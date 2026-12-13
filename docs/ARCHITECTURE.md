# QueueLess — System Architecture

## 1. System Overview

**QueueLess** is a modular monolithic web application for smart queue management. It replaces physical waiting lines with digital tokens, live queue tracking, ML-based wait-time estimation, and an AI assistant.

The initial demonstration domain is a **hospital / clinic** (e.g., General Consultation, Blood Lab, Pharmacy, Radiology), while the data model and services are domain-agnostic so any multi-service organization (banks, government offices, universities) can use the same platform.

---

## 2. Architectural Principles

1. **Modular Monolith (No Microservices):** All backend modules live in a single FastAPI codebase with strict internal boundaries. This keeps deployment, local development, and debugging practical.
2. **Layered Backend:**
   - **API Layer (`app/api/`):** HTTP/WebSocket routing, request validation (Pydantic), and dependency injection. Must not contain business logic.
   - **Auth & RBAC (`app/auth/`):** JWT authentication, password hashing, and role/organization-scoped authorization.
   - **Service Layer (`app/services/`):** Domain orchestration, organization/service/counter management, notifications.
   - **Queue Engine (`app/queue/`):** Token issuance, state transitions (`waiting`, `called`, `serving`, `served`, `skipped`, `cancelled`), and queue ordering.
   - **Data Layer (`app/db/`, `app/models/`):** SQLAlchemy ORM models and async PostgreSQL session management.
3. **PostgreSQL as Single Source of Truth:** All authoritative queue state, tokens, events, and historical records are persisted in PostgreSQL.
4. **Redis for Ephemeral & Real-Time Concerns:** Redis is used strictly for:
   - Caching frequently read queue summaries
   - Pub/Sub event broadcasting across WebSocket workers
   - API rate limiting
   Redis must **never** be the authoritative store for queue tokens or queue state.
5. **Isolated ML Prediction Engine (`app/ml/`):** Predicts actual time until service begins using historical `ServiceSession` and `QueueEvent` data. It is decoupled from queue-processing logic and invoked via a clean interface.
6. **Controlled AI Assistant (`app/ai/`):** Uses Ollama (lightweight Qwen model) with a strict tool-calling boundary. The assistant retrieves live data only through authorized backend tools—it never has direct database access.

---

## 3. High-Level Component Diagram

```text
+-------------------------------------------------------------------+
|                        Frontend (React + Vite)                    |
|   Customer Portal  |  Staff Console  |  Admin Dashboard  |  AI UI |
|   (Tailwind CSS, Recharts, REST Client, WebSocket Client)         |
+---------------------------------+---------------------------------+
                                  | HTTPS (REST) + WSS (WebSockets)
                                  v
+-------------------------------------------------------------------+
|                   FastAPI Modular Monolith (Backend)              |
|                                                                   |
|  +-------------+   +-------------+   +-------------------------+  |
|  | API Routes  |-->| Auth / RBAC |-->| Domain Services         |  |
|  +-------------+   +-------------+   +------------+------------+  |
|                                                   |               |
|         +-------------------+---------------------+               |
|         v                   v                     v               |
|  +-------------+   +-----------------+   +---------------------+  |
|  |Queue Engine |   |Realtime Manager |   |Analytics / ML / AI  |  |
|  +------+------+   +--------+--------+   +----------+----------+  |
|         |                   |                       |             |
+---------+-------------------+-----------------------+-------------+
          |                   |                       |
          v                   v                       v
  +---------------+   +---------------+      +-------------------+
  |  PostgreSQL   |   |     Redis     |      |  Ollama (Qwen)    |
  | (Source of    |   | (Pub/Sub,     |      |  (Local LLM via   |
  |  Truth)       |   |  Cache, Rate) |      |   HTTP API)       |
  +---------------+   +---------------+      +-------------------+
```

---

## 4. Core Data Flows

### 4.1 Customer Joins a Queue
1. Customer sends `POST /api/v1/queues/{queue_id}/tokens` via the React frontend.
2. API layer authenticates the user and delegates to `QueueService`.
3. `QueueEngine` validates queue status (`open`), generates the next sequential token number (e.g., `A-014`), inserts `QueueToken` and `QueueEvent` (`joined`) into PostgreSQL.
4. `MLPredictor` (or fallback heuristic) estimates wait time and stores a `PredictionRecord`.
5. `RealtimeManager` publishes `queue.updated` to Redis Pub/Sub; connected WebSocket clients for that queue/organization receive the update.

### 4.2 Staff Calls Next Token
1. Staff sends `POST /api/v1/staff/queues/{queue_id}/call-next`.
2. API layer verifies `staff` or `admin` role for that organization.
3. `QueueEngine` atomically selects the next `waiting` token in PostgreSQL, transitions it to `called`, assigns it to the staff's `Counter`, and records a `QueueEvent` (`called`) and `ServiceSession`.
4. `RealtimeManager` broadcasts `token.called` and `queue.updated` via Redis Pub/Sub.
5. `NotificationService` creates a `Notification` record for the customer.

### 4.3 AI Assistant Query
1. Authenticated user sends a message to `POST /api/v1/ai/chat`.
2. `AIService` passes the prompt and user context (role, `organization_id`, `user_id`) to the Ollama Qwen model.
3. If the model requests a tool (e.g., `get_my_active_token` or `get_queue_status`), the backend executes the corresponding authorized service function—enforcing the user's permissions—and returns the structured result to the model.
4. The model formulates a natural-language response without ever touching SQL or database credentials.

---

## 5. Multi-Organization & Data Isolation

- Every `Organization` owns its `Service`, `Counter`, `Queue`, `QueueToken`, and `ServiceSession` records.
- Staff and Admin permissions are scoped via `OrganizationMembership` (`user_id`, `organization_id`, `role`).
- Customers can belong to the platform globally and join queues at any public organization, while their tokens and notifications remain isolated to their `user_id`.
