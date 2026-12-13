# QueueLess — AI-Powered Smart Queue Management System

## Problem Statement & Solution

Physical waiting lines in clinics, hospitals, and service centers cause overcrowding, uncertainty, and inefficient counter utilization. **QueueLess** replaces physical queues with digital tokens, live WebSocket position tracking, CPU-friendly ML wait-time predictions, and a controlled local AI assistant.

---

## Core Features

- **Customer Portal (`/customer`):** Discover organizations and services, join digital queues, receive sequential tokens (`GC001`), track live queue position and ML-predicted wait time via WebSockets, and cancel waiting tokens.
- **Staff Console (`/staff`):** Open/pause/close assigned counters, call the next waiting token atomically, start/complete service, skip or recall tokens, and receive live organization queue updates.
- **Admin Portal (`/admin`):** Manage services, counters, and staff memberships (add by email, deactivate/reactivate, assign to counters), view Recharts analytics, and retrain organization-scoped ML models.
- **Controlled AI Assistant (`/assistant`):** Powered by local **Ollama (`qwen2.5:1.5b`)** with allow-listed read-only tools and a 5-minute human-in-the-loop `AIActionApproval` workflow for staff mutations.

---

## Technology Stack

- **Frontend:** React 18, Vite 6, JavaScript/JSX, Tailwind CSS 4, React Router, Recharts
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.x (async), Alembic, Pydantic v2
- **Database & Real-Time:** PostgreSQL (source of truth), Redis (Pub/Sub fanout & rate limiting), WebSockets
- **ML & AI:** NumPy, Pandas, Scikit-learn, Joblib (CPU-only), Ollama (`qwen2.5:1.5b`)

---

## Setup Prerequisites (Native Windows / Local)

1. **PostgreSQL 15+** running natively:
   ```sql
   CREATE USER queueless WITH PASSWORD 'queueless_password';
   CREATE DATABASE queueless_db OWNER queueless;
   ```
2. **Redis 7+** (optional for local dev; if offline, real-time Pub/Sub and rate limiting degrade gracefully).
3. **Ollama** with `qwen2.5:1.5b` pulled locally for `/assistant`.
4. **Environment:** Copy `.env.example` to `.env` and configure `DATABASE_URL`, `SECRET_KEY`, `REDIS_URL`, and `OLLAMA_BASE_URL`.

---

## Demo Workflow

1. **Admin:** Sign in, create/verify clinic services and counters, add staff by email, and assign staff to counters.
2. **Staff:** Open an assigned counter in `/staff` and click **Call Next Token** as customers join.
3. **Customer:** Register/sign in at `/customer`, join a service queue, and watch live position + ML wait-time updates on `/customer/tokens/:tokenId`.
4. **AI Assistant:** Visit `/assistant` to query queue status or propose a staff action (requires explicit **Approve** click).

---

## Screenshots

- *Customer Portal & Live Token Tracker* — `[Placeholder: docs/screenshots/customer-portal.png]`
- *Staff Console* — `[Placeholder: docs/screenshots/staff-console.png]`
- *Admin Portal & Analytics* — `[Placeholder: docs/screenshots/admin-portal.png]`
- *AI Assistant & Approval Cards* — `[Placeholder: docs/screenshots/ai-assistant.png]`

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Design](docs/API_DESIGN.md)
- [WebSocket Events](docs/WEBSOCKET_EVENTS.md)
- [Development Roadmap](docs/ROADMAP.md)

---

## Limitations & Future Improvements

- Historical open-counter counts are not logged as events, so ML training excludes `active_counters` while live fallback estimates use current open counters.
- Runtime verification (migrations, automated test suite, and end-to-end server checks) is pending.
