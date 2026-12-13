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
- Phase 8B implemented: frontend chat interface and approval controls.

## Phase 9: Frontend Portals & Integration
- Customer queue discovery and token tracking.
- Staff operations console and admin management/analytics dashboard.
- Responsive React + Tailwind UI connected to REST and WebSocket APIs.

## Phase 10: Security, Optimization & Portfolio Readiness
- Review authorization, query performance, error handling, and documentation.
- Verify complete user flows and prepare demonstration materials.
