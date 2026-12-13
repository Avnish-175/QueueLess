# QueueLess — System Architecture

## System Overview
QueueLess is a modular monolithic smart queue management application with digital tokens, real-time updates, wait-time prediction, analytics, and a controlled AI assistant.

## Architectural Principles
1. Modular FastAPI monolith; no unnecessary microservices.
2. Layered backend: routes, authentication, services, SQLAlchemy persistence.
3. PostgreSQL is the source of truth for organizations, queues, tokens, audit events, and AI approvals.
4. Redis provides ephemeral Pub/Sub fanout only.
5. Customer WebSockets are token-owner scoped; staff event visibility is counter scoped.
6. Phase 6 ML predicts total wait from join-time features and subtracts elapsed time for remaining wait.
7. Phase 8A uses local Ollama through HTTPX. The model receives only fixed tool definitions and has no direct database access.
8. Read-only tools run after authorization. Mutation tools only create five-minute AIActionApproval records.
9. Approval resolution revalidates active organization membership, claims the record before queue execution, and relies on existing staff queue services for counter authorization, state transitions, audit events, and WebSocket publishing. Failed executions are terminal and are not automatically retried.

## AI Assistant Flow
1. Authenticated user sends a message to POST /api/v1/ai/chat.
2. Backend sends the prompt and allow-listed tools to local Ollama.
3. Tool names, exact argument keys, and UUID values are validated server-side.
4. Read-only tools execute using existing permission-checked services or organization-scoped queries.
5. Mutation tools create pending approval records only; they never mutate queues directly.
6. The requesting user explicitly approves or rejects through the approval endpoint.
7. On approval, active membership is rechecked and the record is durably moved out of pending before invoking the existing queue service.
8. The queue service performs final counter authorization and state-transition validation.

## Multi-Organization Isolation
- Staff/admin access requires active OrganizationMembership.
- Staff operations remain restricted to assigned counters; admins are organization-scoped.
- Customers can access only their own token details and token WebSocket stream.
- AI approvals can only be listed or resolved by their requesting user.
