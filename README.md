# QueueLess

**QueueLess** is an AI-powered smart queue management system designed to replace physical waiting lines with digital tokens, live queue tracking, wait-time predictions, and an AI assistant. The initial demonstration scenario is a **hospital/clinic** environment, while the architecture is built to support any multi-service organization.

---

## Core Capabilities

- **Customers:** Register/log in, discover organizations and services, join digital queues, track live queue position and estimated wait time, cancel active tokens, and receive status notifications.
- **Staff / Operators:** View active queues, call the next token, mark customers as served, skip or recall tokens, manage counter availability, and view basic service statistics.
- **Administrators:** Manage organizations, services, counters, and staff; monitor live queue activity; and review historical analytics.

---

## Technology Stack

### Frontend
- **React** + **Vite** (JavaScript & JSX only — no TypeScript)
- **Tailwind CSS**
- **Recharts** (for analytics visualizations)

### Backend
- **Python 3.11+**
- **FastAPI**
- **SQLAlchemy** (ORM) + **Alembic** (migrations)
- **Pydantic** (validation & settings)

### Database & Infrastructure
- **PostgreSQL** (primary source of truth)
- **Redis** (caching, real-time Pub/Sub broadcasting, rate limiting)
- **WebSockets** (live queue and token updates)

### Future AI / ML Modules
- **NumPy**, **Pandas**, **Scikit-learn**, **Joblib** (wait-time prediction engine)
- **Ollama** with a lightweight **Qwen** model (QueueLess AI assistant backed by controlled backend tools)

---

## Project Structure

```text
QueueLess/
├── backend/                 # Modular monolithic FastAPI backend
│   ├── alembic/             # Database migrations
│   ├── app/
│   │   ├── ai/              # AI assistant & controlled tool definitions
│   │   ├── analytics/       # Historical & operational analytics
│   │   ├── api/             # Versioned API routes & dependencies
│   │   ├── auth/            # Authentication, JWT, RBAC
│   │   ├── core/            # Config, security, exceptions, logging
│   │   ├── db/              # SQLAlchemy base, session, PostgreSQL setup
│   │   ├── ml/              # Wait-time prediction engine (isolated module)
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── queue/           # Queue engine & token lifecycle logic
│   │   ├── realtime/        # WebSocket manager & Redis Pub/Sub bridge
│   │   ├── schemas/         # Pydantic request/response schemas
│   │   └── services/        # Domain business logic services
│   └── requirements.txt
├── frontend/                # React + Vite (JS/JSX) + Tailwind CSS
│   ├── src/
│   │   ├── api/             # HTTP & WebSocket client services
│   │   ├── components/      # Reusable UI components
│   │   ├── context/         # Auth & real-time state providers
│   │   ├── layouts/         # Role-based page layouts
│   │   ├── pages/           # Customer, Staff, Admin, and Auth pages
│   │   └── utils/           # Formatting and helper utilities
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── docs/                    # Architecture, schema, API, WS, and roadmap docs
├── infra/                   # Local infrastructure (Docker Compose for Postgres & Redis)
├── .env.example
└── .gitignore
```

---

## Setup Prerequisites

- **Node.js** (v18+ or v20+) and **npm**
- **Python** (3.11+)
- **PostgreSQL** (15+) installed natively on Windows (or your OS)
- *(Later phases)* **Redis** and **Ollama** for real-time broadcasting and local LLM inference

### Native PostgreSQL Setup (Windows)

1. Install PostgreSQL natively on Windows and ensure the PostgreSQL service is running.
2. Create the database and user (or use your existing PostgreSQL credentials):
   ```sql
   CREATE USER queueless WITH PASSWORD 'queueless_password';
   CREATE DATABASE queueless_db OWNER queueless;
   ```
3. Copy `.env.example` to `.env` and set `DATABASE_URL` to match your native PostgreSQL instance:
   ```env
   DATABASE_URL=postgresql+asyncpg://queueless:queueless_password@localhost:5432/queueless_db
   ```

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Design](docs/API_DESIGN.md)
- [WebSocket Events](docs/WEBSOCKET_EVENTS.md)
- [Development Roadmap](docs/ROADMAP.md)
