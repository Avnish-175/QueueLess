# QueueLess — System Architecture

## 1. System Overview

QueueLess is a modular monolithic web application for smart queue management. It replaces physical waiting lines with digital tokens, queue tracking, real-time updates, wait-time prediction, operational analytics, and a controlled AI assistant. The initial demonstration domain is a hospital/clinic.

## 2. Architectural Principles

1. **Modular Monolith:** All backend modules live in one FastAPI codebase; microservices are unnecessary for this portfolio project.
2. **Layered Backend:** API routes handle transport and validation; authentication enforces identity and organization-scoped access; services implement business rules; SQLAlchemy manages persistence.
3. **PostgreSQL as Source of Truth:** Organizations, services, counters, queues, tokens, and audit events are persisted in PostgreSQL.
4. **Redis for Ephemeral Fanout:** Redis Pub/Sub distributes committed queue events across backend workers. It is not the authoritative store. Redis connection attempts run in the background with bounded reconnection backoff; REST APIs remain available when Redis is offline, while real-time delivery is best-effort.
5. **Authenticated WebSockets:** Customers can subscribe only to their own token stream. Organization members can connect to their organization's stream; admins receive organization events, while staff receive counter-specific events only for counters assigned to them. Waiting-position updates are sent only to each customer's token channel.
6. **Wait-Time Prediction (Phase 6):** The organization-scoped ML model predicts total wait from the token's join-time snapshot. Live inference subtracts elapsed time to return remaining wait. If no compatible model artifact exists, a heuristic estimates remaining wait from current waiting/called tokens, historical service duration, and currently open counters. Historical counter availability is not fabricated.
7. **Controlled AI Assistant (planned):** The Ollama-based assistant will use authorized backend tools and will not have direct database access or unrestricted mutation privileges.

## 3. High-Level Data Flow

```text
React + Vite (JS/JSX)
    | HTTPS / REST             | WebSocket
    v                          v
FastAPI Modular Monolith <--- authenticated socket handlers
    |                              ^
    | SQLAlchemy                   | Redis Pub/Sub fanout
    v                              |
PostgreSQL                    Redis
(Source of Truth)        (ephemeral events)

Future: Scikit-learn -> wait-time prediction
Future: Ollama       -> controlled AI assistant
```

## 4. Customer Queue Join (Phase 3)

1. An authenticated customer requests a token for an active organization and service.
2. The service derives the business date from the organization's timezone.
3. The daily queue row is safely obtained and locked before allocating the next token number.
4. The token and its audit event are committed in one transaction.
5. The API returns the token and its current waiting position.
6. After commit, the service publishes token/queue events and recalculates waiting positions. Each waiting-position event is sent to the affected token's private channel.

## 5. Staff Queue Processing (Phase 4)

1. Staff must have an active organization membership.
2. Counter operations lock the counter row and verify it is open and assigned to the staff member; admins can operate any counter in their organization.
3. The next waiting token is selected for the counter's primary service using row-level locking.
4. Token transitions and audit events are committed atomically.
5. Subsequent actions enforce valid state transitions under row-level locks. A partial unique index prevents more than one active called/serving token per counter.

## 6. Real-Time Event Flow (Phase 5)

1. Queue services commit state changes and audit events to PostgreSQL.
2. Only after a successful commit, the event publisher builds a standard event envelope and publishes it to Redis.
3. Each backend worker's Redis pattern subscription receives the event and dispatches it to its local WebSocket registry.
4. Customer sockets subscribe to a single token channel. Staff/admin sockets subscribe to an organization channel; counter-specific payloads are filtered against the staff member's assigned counter IDs. Admins can receive all organization events.
5. The frontend sends its JWT in the first WebSocket JSON frame, never in the URL. The server validates the active user and resource authorization before sending a `connected` acknowledgement.
6. Redis reconnects automatically with bounded backoff after outages. During an outage, REST operations continue and real-time delivery is best-effort; PostgreSQL remains authoritative.

## 7. Multi-Organization Isolation

- Each organization owns its services, counters, and daily queues.
- Staff/admin access is granted only through an active `OrganizationMembership`.
- Staff counter visibility and operations are restricted to assigned counters; admins are organization-scoped.
- Customers can access only their own token details and token WebSocket stream.
