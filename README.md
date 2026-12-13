# QueueLess

**QueueLess** is an AI-powered smart queue management system designed to replace physical waiting lines with digital tokens, live queue tracking, wait-time predictions, and a controlled AI assistant. The initial demonstration scenario is a **hospital/clinic**, while the architecture supports multi-service organizations.

## Core Capabilities
- **Customers:** Register/log in, discover organizations and services, join digital queues, track token status and waiting position in real time, and cancel eligible tokens.
- **Staff / Operators:** View assigned counters and their active tokens, inspect waiting queues, call the next token, start/complete service, skip or recall tokens, and manage assigned counter availability.
- **Administrators:** Manage services and counters, retrain organization-scoped ML models, and monitor daily queue performance and historical analytics. Staff membership provisioning and counter assignment are available in the admin portal.
- **Real-time updates:** Authenticated WebSocket streams deliver token and queue events. Redis Pub/Sub distributes events across backend workers.
- **Wait-time prediction:** Organization-scoped CPU scikit-learn models estimate remaining wait; a transparent heuristic is used when a compatible trained model is unavailable.
- **Analytics & reporting:** Staff can access daily queue summaries; administrators can view daily trends for up to 90 days through the admin dashboard.
- **Controlled AI assistant (Phase 8A):** Local Ollama/Qwen chat with allow-listed read-only tools and explicit five-minute approval requests for queue mutations. The backend model has no direct database access.

## Current Integration Notes
- The staff console loads an initial queue snapshot, restores active called/serving tokens after refresh, and displays the first 20 waiting tokens per service queue.
- Organization admins can list members, add existing registered users as STAFF, deactivate/reactivate memberships, and assign active staff to counters. Phase 9 frontend integration is implemented; end-to-end runtime verification remains pending.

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
- HTTPX for local Ollama requests

### Database & Real-time Infrastructure
- PostgreSQL — primary source of truth for users, organizations, queues, tokens, audit events, and AI approvals
- Redis — ephemeral Pub/Sub fanout for real-time events; not authoritative queue storage
- WebSockets — authenticated customer-token and staff-organization streams

### AI / ML
- NumPy, Pandas, Scikit-learn, Joblib for CPU-only, organization-scoped wait-time prediction
- Local Ollama with Qwen 2.5 1.5B for the controlled tool-enabled assistant

## Project Structure
```text
QueueLess/
├── backend/
│   ├── alembic/             # Database migrations
│   ├── app/
│   │   ├── ai/              # Ollama client, prompts, allow-listed tools
│   │   ├── api/             # Versioned REST and WebSocket routes
│   │   ├── auth/            # Authentication and authorization
│   │   ├── core/             # Configuration
│   │   ├── db/               # PostgreSQL session and base
│   │   ├── ml/               # Wait-time prediction
│   │   ├── models/           # SQLAlchemy models
│   │   ├── realtime/         # Redis Pub/Sub and WebSocket fanout
│   │   └── services/         # Queue, approval, and organization logic
│   └── requirements.txt
├── frontend/                 # React + Vite (JS/JSX)
├── docs/
├── .env.example
└── .gitignore
```

## Setup Prerequisites
- Node.js 18+ and npm
- Python 3.11+
- PostgreSQL 15+ installed natively
- Redis 5+ server for cross-worker real-time fanout
- Ollama with qwen2.5:1.5b pulled to use Phase 8A chat

### Native PostgreSQL, Redis, and Ollama
1. Install PostgreSQL natively and create a database/user, or use existing local credentials.
2. Install/run Redis natively (no Docker is required by this project).
3. Install Ollama and pull the configured qwen2.5:1.5b model.
4. Copy .env.example to .env and set DATABASE_URL, REDIS_URL, and other local settings.
5. PostgreSQL remains the source of truth. If Redis is unavailable, REST requests continue; real-time delivery is best-effort and resumes after Redis reconnects.

Example local settings:
```env
DATABASE_URL=postgresql+asyncpg://queueless:queueless_password@localhost:5432/queueless_db
REDIS_URL=redis://localhost:6379/0
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:1.5b
OLLAMA_TIMEOUT_SECONDS=60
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
