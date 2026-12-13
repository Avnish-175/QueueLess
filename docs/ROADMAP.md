# QueueLess — Development Roadmap

## Phase 1: Project Foundation & Architecture (Complete)
- Modular monolithic FastAPI backend and React/Vite JavaScript frontend foundation.
- PostgreSQL/Redis local infrastructure configuration.
- Architecture, database schema, REST API and WebSocket contracts.

## Phase 2: Database, Authentication & Organization Setup
- Implement SQLAlchemy 2.x models and Alembic migration environment.
- Implement async PostgreSQL engine/session and declarative model registration.
- Implement customer registration/login, JWT access tokens, hashed/revocable refresh sessions, logout and current-user profile.
- Implement organization-scoped membership roles (staff/admin); never trust client-supplied role or organization scope.
- Add organization, service and counter CRUD with organization consistency checks.
- Seed one demo clinic, several services, one-service-per-counter mapping, and demo staff accounts through an explicit seed command/script (never hardcode production credentials).
- Add focused tests for auth, role isolation and core model constraints only.

## Phase 3: Queue Engine & Core REST APIs
- Implement transactional token issuance and duplicate-active-token prevention.
- Implement the queue token state machine and immutable QueueEvent history.
- Implement staff call/start/serve/skip/recall operations and NotificationService.

## Phase 4: Real-Time WebSockets & Redis Integration
- Implement authenticated WebSocket connections and server-authorized subscriptions.
- Implement Redis Pub/Sub fan-out and queue summary caching.
- Add rate limiting for sensitive endpoints.

## Phase 5: Frontend Portals (Customer, Staff, Admin)
- Build responsive customer, staff and admin experiences incrementally alongside their APIs.
- Integrate authentication, organization discovery, service selection and queue tracking.
- Add Recharts analytics views when analytics APIs are ready.

## Phase 6: ML Wait-Time Prediction Engine
- Build training data from actual join-to-service-start durations and historical queue/counter features.
- Compare regression models against a simple baseline; report MAE, RMSE and R².
- Use ML predictions only when data sufficiency and model quality checks pass; otherwise show a clearly labelled fallback/unavailable estimate.

## Phase 7: QueueLess AI Assistant (Ollama + Qwen)
- Integrate the local Qwen model with narrowly scoped, authenticated backend tools.
- Enforce authorization in tool functions; read-only by default and require confirmation for mutations.
- Add the customer/staff assistant UI and conversation history.

## Phase 8: Analytics, Security & Portfolio Readiness
- Complete historical analytics, auditability, security hardening, documentation and demo preparation.
