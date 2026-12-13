# QueueLess — Development Roadmap

## Phase 1: Project Foundation & Architecture (Current)
- Repository structure (modular monolithic backend, React/Vite JS/JSX frontend, infra compose).
- Architecture, database schema, API, and WebSocket documentation.

## Phase 2: Database, Auth & Core Organization Models
- Implement SQLAlchemy models and Alembic migrations in PostgreSQL.
- Implement JWT authentication, password hashing, and organization-scoped RBAC.
- Seed initial hospital/clinic demonstration data (services, counters, staff).

## Phase 3: Queue Engine & Core REST APIs
- Implement `QueueEngine` state machine (`joined`, `called`, `served`, `skipped`, `cancelled`).
- Implement customer queue-joining, token tracking, and staff queue operations.
- Implement `NotificationService`.

## Phase 4: Real-Time WebSockets & Redis Integration
- Implement Redis Pub/Sub broadcaster and WebSocket connection manager.
- Implement Redis caching for queue summaries and rate limiting.
- Connect frontend React views to live WebSocket updates.

## Phase 5: Frontend Portals (Customer, Staff, Admin)
- Build responsive Tailwind CSS interfaces for:
  - Customer Portal (discover clinics, join queue, live token tracker)
  - Staff Console (call next, serve, skip, recall, counter toggle)
  - Admin Dashboard (manage services/counters/staff, Recharts analytics)

## Phase 6: ML Wait-Time Prediction Engine (Implemented)
- Target variable: actual elapsed minutes between `joined_at` and `service_started_at`.
- Chronological train/validation split comparing Historical-Average baseline, `RandomForestRegressor`, `GradientBoostingRegressor`, and `HistGradientBoostingRegressor` (MAE, RMSE, R²).
- Joblib model persistence with workload-based fallback when no trained model artifact exists.

## Phase 7: QueueLess AI Assistant (Ollama + Qwen)
- Integrate local Ollama Qwen model with controlled backend tool-calling.
- Build chat UI in the frontend for customers and staff.
