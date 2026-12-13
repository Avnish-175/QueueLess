# QueueLess — Development Roadmap

## Phase 1: Project Foundation & Architecture
- Modular FastAPI backend and React/Vite JavaScript frontend.
- Architecture, database schema, API, and WebSocket documentation.

## Phase 2: Database, Authentication & Organization Models
- PostgreSQL models and Alembic migrations.
- JWT authentication, secure password hashing, refresh-token rotation, and organization-scoped RBAC.
- Organization, membership, service, and counter management.

## Phase 3: Digital Token Generation & Queue Engine
- Daily organization/service queues and sequential digital tokens.
- Customer join, token tracking, cancellation, queue status, and audit events.

## Phase 4: Queue Processing & Multi-Counter Operations
- Staff call-next, start, complete, skip, and recall operations.
- Counter assignment authorization and transaction-safe token transitions.

## Phase 5: Real-Time Queue Updates (Implemented)
- Redis Pub/Sub fanout and authenticated customer/staff WebSocket streams.
- Counter-scoped staff event visibility, reconnect handling, and frontend WebSocket client.

## Phase 6: ML Waiting-Time Prediction (Implemented; runtime verification pending)
- Organization-scoped CPU scikit-learn models, join-time feature reconstruction, remaining-wait inference, and fallback.

## Phase 7: Analytics & Reporting (Implemented; runtime verification pending)
- Staff daily summaries and admin historical reports up to 90 days.
- Organization timezone-aware date boundaries.

## Phase 8: Controlled AI Assistant
- Phase 8A backend implemented; runtime verification pending.
- Local Ollama/Qwen assistant with authenticated allow-listed read-only tools.
- Persistent five-minute approval workflow for queue mutations, membership revalidation, and single-use resolution.
- Phase 8B frontend chat interface and approval controls implemented.

## Phase 9: Frontend Portals & Integration (Implemented in Phase 9 / 9.2; runtime verification pending)
- Role-aware authentication (`AuthContext`, `ProtectedRoute`, `LoginPage`, `RegisterPage`).
- Customer Portal (`/customer`, `/customer/tokens/:tokenId`), Staff Console (`/staff`), Admin Portal (`/admin` with service, counter, staff management, and ML retraining), and AI Assistant (`/assistant`).

## Phase 9: Frontend Portals & Integration (Implemented; runtime verification pending)
- Customer organization/service discovery, queue joining, token tracking, cancellation, and ML wait-time display.
- Staff counter operations with organization WebSocket updates, assigned-counter authorization, initial queue snapshot, active-token restoration, and waiting-token lists.
- Admin service/counter creation, organization-scoped ML retraining, daily analytics, and historical charts.
- Authentication context with refresh-token rotation and responsive React + Tailwind UI.
- Remaining integration gaps: staff directory/membership provisioning UI and runtime end-to-end verification.

## Phase 10: Security, Optimization & Portfolio Readiness
- Review authorization, query performance, error handling, and documentation.
- Verify complete user flows and prepare demonstration materials.
