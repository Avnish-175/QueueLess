# QueueLess

**QueueLess** is an AI-powered smart queue management system designed to replace physical waiting lines with digital tokens, live queue tracking, wait-time predictions, and a controlled AI assistant. The initial demonstration scenario is a **hospital/clinic**, while the architecture supports multi-service organizations.

---

## Core Capabilities

- **Customers:** Register/log in, discover organizations and services, join digital queues, track token status and waiting position in real time, and cancel eligible tokens.
- **Staff / Operators:** View active queues, call the next token, start/complete service, skip or recall tokens, and manage counter availability.
- **Administrators:** Manage organizations, services, counters, and staff; monitor daily queue performance and historical analytics.
- **Real-time updates:** Authenticated WebSocket streams deliver token and queue events. Redis Pub/Sub distributes events across backend workers.
- **Wait-time prediction:** Organization-scoped CPU scikit-learn models estimate remaining wait; a transparent heuristic is used when a compatible trained model is unavailable.
- **Analytics & reporting:** Staff can view daily queue summaries; administrators can inspect daily trends for up to 90 days.
- **Planned intelligence:** A controlled AI assistant is a future phase.

## Technology Stack

### Frontend
- React + Vite (JavaScript and JSX only; no TypeScript)
- Tailwind CSS
- Recharts

### Backend
- Python 3.11+
- FastAPI
- SQLAlchemy 2.x (async ORM) + Alembic
- Pydantic v2

### Database & Real-time Infrastructure
- PostgreSQL — primary source of truth for users, organizations, queues, tokens, and audit events
- Redis — ephemeral Pub/Sub fanout for real-time events; not authoritative queue storage
- WebSockets — authenticated customer-token and staff-organization streams

### AI / ML
- NumPy, Pandas, Scikit-learn, Joblib for CPU-only, organization-scoped wait-time prediction
- Ollama with a lightweight Qwen model for the planned tool-enabled AI assistant

## Project Structure

```text
QueueLess/
├── backend/
│   ├── alembic/             # Database migrations
│   ├── app/
│   │   ├── api/             # Versioned REST and WebSocket routes
│   │   ├── auth/            # Authentication and authorization
│   │   ├── core/            # Configuration
│   │   ├── db/              # PostgreSQL session and base
│   │   ├── models/          # SQLAlchemy models
│   │   ├── realtime/        # Redis Pub/Sub and WebSocket fanout
│   │   └── services/        # Queue and organization business logic
│   └── requirements.txt
├── frontend/                # React + Vite (JS/JSX)
├── docs/
├── .env.example
└── .gitignore
```

## Setup Prerequisites

- Node.js 18+ and npm
- Python 3.11+
- PostgreSQL 15+ installed natively
- Redis 5+ server for cross-worker real-time fanout
- Ollama is needed only when the AI assistant phase is implemented

### Native PostgreSQL and Redis

1. Install PostgreSQL natively and create a database/user, or use existing local credentials.
2. Install/run Redis natively (no Docker is required by this project).
3. Copy `.env.example` to `.env` and set `DATABASE_URL`, `REDIS_URL`, and the other local settings.
4. PostgreSQL remains the source of truth. If Redis is unavailable, the API continues to serve REST requests; real-time events are best-effort and resume after Redis reconnects.

Example local settings:

```env
DATABASE_URL=postgresql+asyncpg://queueless:queueless_password@localhost:5432/queueless_db
REDIS_URL=redis://localhost:6379/0
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_WS_BASE_URL=ws://localhost:8000/api/v1/ws
```

No Docker or container runtime is required.

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Design](docs/API_DESIGN.md)
- [WebSocket Events](docs/WEBSOCKET_EVENTS.md)
- [Development Roadmap](docs/ROADMAP.md)
