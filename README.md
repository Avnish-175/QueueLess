# QueueLess

**QueueLess** is an AI-powered smart queue management system designed to replace physical waiting lines with digital tokens, live queue tracking, wait-time predictions, and an AI assistant. The initial demonstration scenario is a **hospital/clinic** environment, while the architecture is built to support any multi-service organization.

---

## Core Capabilities

- **Customers:** Register/log in, discover organizations and services, join digital queues, track queue position and estimated wait time, cancel eligible tokens, and receive status notifications.
- **Staff / Operators:** View active queues, call the next token, mark customers as served, skip or recall tokens, manage counter availability, and view service statistics.
- **Administrators:** Manage organizations, services, counters, and staff; monitor queue activity; and review historical analytics.

---

## Technology Stack

### Frontend
- **React** + **Vite** (JavaScript & JSX only — no TypeScript)
- **Tailwind CSS**
- **Recharts** (analytics visualizations)

### Backend
- **Python 3.11+**
- **FastAPI**
- **SQLAlchemy 2.x** (async ORM) + **Alembic**
- **Pydantic v2**

### Database & Infrastructure
- **PostgreSQL** (primary source of truth; native local installation)
- **Redis** (planned for a later phase: caching, real-time Pub/Sub, and rate limiting)
- **WebSockets** (planned for real-time queue and token updates)

### Future AI / ML Modules
- **NumPy**, **Pandas**, **Scikit-learn**, **Joblib** (wait-time prediction)
- **Ollama** with a lightweight **Qwen** model (AI assistant backed by controlled backend tools)

---

## Project Structure

```text
QueueLess/
├── backend/                 # Modular monolithic FastAPI backend
│   ├── alembic/             # Database migrations
│   ├── app/
│   │   ├── ai/              # AI assistant & controlled tool definitions
│   │   ├── analytics/       # Historical & operational analytics
│   │   ├── api/              # Versioned API routes & dependencies
│   │   ├── auth/             # Authentication, JWT, RBAC
│   │   ├── core/             # Configuration and shared infrastructure
│   │   ├── db/               # SQLAlchemy base, session, PostgreSQL setup
│   │   ├── ml/               # Wait-time prediction engine
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── queue/            # Queue-related package extensions
│   │   ├── realtime/         # Future WebSocket / Redis integration
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   └── services/         # Domain business logic services
│   └── requirements.txt
├── frontend/                # React + Vite (JS/JSX)
├── docs/                    # Architecture, schema, API, WS, and roadmap docs
├── .env.example
└── .gitignore
```

---

## Setup Prerequisites

- **Node.js** (v18+ or v20+) and **npm**
- **Python** (3.11+)
- **PostgreSQL** (15+) installed natively on Windows (or your OS)
- *(Later phases)* Redis and Ollama, when those integrations are implemented

### Native PostgreSQL Setup (Windows)

1. Install PostgreSQL natively on Windows and ensure its service is running.
2. Create the database and user (or use your existing PostgreSQL credentials):

   ```sql
   CREATE USER queueless WITH PASSWORD 'queueless_password';
   CREATE DATABASE queueless_db OWNER queueless;
   ```

3. Copy `.env.example` to `.env` and set `DATABASE_URL` to match your native PostgreSQL instance:

   ```env
   DATABASE_URL=postgresql+asyncpg://queueless:queueless_password@localhost:5432/queueless_db
   ```

No Docker or container runtime is required for the current development setup.

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Design](docs/API_DESIGN.md)
- [WebSocket Events](docs/WEBSOCKET_EVENTS.md)
- [Development Roadmap](docs/ROADMAP.md)
