# QueueLess — Database Schema Design

PostgreSQL is the **single source of truth** for persistent application state. UUID primary keys are used throughout. Timestamps are stored in UTC unless a field explicitly represents a local business date.

---

## 1. Entity-Relationship Overview

```text
User 1---* OrganizationMembership *---1 Organization
Organization 1---* Service 1---* Queue 1---* QueueToken
Organization 1---* Counter
Service 1---* Counter (primary service)
QueueToken 1---* QueueEvent
QueueToken 1---0..1 ServiceSession (planned)
QueueToken 1---* PredictionRecord (planned)
User 1---* Notification (planned)
```

## 2. Core Entities

### 2.1 `users`
Platform accounts for customers, staff, and administrators.
- `id` (UUID, PK)
- `email` (String, Unique, Not Null)
- `password_hash` (String, Not Null)
- `full_name` (String, Not Null)
- `phone` (String, Nullable)
- `is_active` (Boolean, Default: `true`)
- `created_at`, `updated_at` (Timestamp)
- **Note:** There is no global staff/admin role. Customer access is account-based; staff/admin authorization comes from an active organization membership.

### 2.2 `organizations`
- `id` (UUID, PK)
- `name` (String, Not Null)
- `slug` (String, Unique, Not Null)
- `description`, `address` (Nullable)
- `timezone` (String, Default: `UTC`; used to derive the queue's business date)
- `is_active` (Boolean, Default: `true`)
- `created_at`, `updated_at` (Timestamp)

### 2.3 `organization_memberships`
Organization-scoped staff/admin authorization.
- `id` (UUID, PK)
- `user_id` (UUID, FK -> `users.id`, Not Null)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null)
- `role` (Enum: `staff`, `admin`, Not Null)
- `is_active` (Boolean, Default: `true`)
- `created_at` (Timestamp)
- **Constraint:** Unique(`user_id`, `organization_id`)

### 2.4 `services`
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null)
- `name`, `code_prefix` (String, Not Null)
- `description` (Nullable)
- `estimated_service_minutes` (Integer, Default: `10`)
- `is_active` (Boolean, Default: `true`)
- `created_at`, `updated_at` (Timestamp)

### 2.5 `counters`
A counter serves one primary service in the initial implementation.
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null)
- `primary_service_id` (UUID, FK -> `services.id`, Not Null; deletion restricted)
- `name` (String, Not Null)
- `status` (Enum: `open`, `paused`, `closed`)
- `assigned_staff_id` (UUID, FK -> `users.id`, Nullable)
- `created_at`, `updated_at` (Timestamp)

### 2.6 `queues` (Phase 3)
One daily queue per organization/service/business date.
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null)
- `service_id` (UUID, FK -> `services.id`, Not Null)
- `queue_date` (Date, Not Null; derived using organization timezone)
- `status` (Enum: `open`, `paused`, `closed`)
- `last_token_number` (Integer, Default: `0`)
- `created_at`, `updated_at` (Timestamp)
- **Constraint:** Unique(`organization_id`, `service_id`, `queue_date`)

### 2.7 `queue_tokens` (Phase 3, updated in Phase 4)
- `id` (UUID, PK)
- `queue_id` (UUID, FK -> `queues.id`, Not Null)
- `customer_id` (UUID, FK -> `users.id`, Not Null)
- `counter_id` (UUID, FK -> `counters.id`, Nullable, On Delete `SET NULL` — assigned when called by a counter)
- `token_number` (Integer, Not Null)
- `token_code` (String(20), Not Null)
- `status` (Enum: `waiting`, `called`, `serving`, `served`, `skipped`, `cancelled`)
- `joined_at` (Timestamp, Not Null)
- `called_at`, `service_started_at`, `completed_at`, `cancelled_at` (Nullable timestamps)
- `created_at`, `updated_at` (Timestamp)
- **Constraints:**
  - Unique(`queue_id`, `token_number`)
  - Partial unique index `uq_active_customer_queue_token` on (`queue_id`, `customer_id`) while status is `waiting`, `called`, or `serving`.
  - Partial unique index `uq_active_counter_token` on (`counter_id`) while status is `called` or `serving` and `counter_id IS NOT NULL`.

### 2.8 `queue_events` (Phase 3)
Append-only application audit records for token lifecycle changes.
- `id` (UUID, PK)
- `queue_token_id` (UUID, FK -> `queue_tokens.id`, Not Null)
- `event_type` (Enum: `token_created`, `token_cancelled`, `token_called`, `service_started`, `service_completed`, `token_skipped`, `token_recalled`)
- `previous_status`, `new_status` (String)
- `performed_by` (UUID, FK -> `users.id`, Nullable)
- `metadata` (JSONB, Nullable)
- `created_at` (Timestamp, Not Null)

### 2.9 Future-phase entities
`service_sessions`, `notifications`, and `prediction_records` are planned for later phases and are not part of the Phase 2/3 schema migrations yet.
