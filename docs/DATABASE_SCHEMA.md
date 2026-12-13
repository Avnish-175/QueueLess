# QueueLess — Database Schema Design

PostgreSQL is the **single source of truth** for all persistent application state. Tables use UUID primary keys and UTC timestamps. Append-only event records use `created_at` without an `updated_at` field. Refresh tokens are stored only as hashes.

---

## 1. Entity-Relationship Overview

```text
User 1---* OrganizationMembership *---1 Organization
Organization 1---* Service 1---* Queue 1---* QueueToken
Organization 1---* Counter
Service 1---* Counter (one primary service per counter in the initial implementation)
QueueToken 1---* QueueEvent
QueueToken 1---0..1 ServiceSession
QueueToken 1---* PredictionRecord
User 1---* Notification
User 1---* RefreshSession
```

---

## 2. Core Entities

### 2.1 `users`
Stores all platform accounts (customers, staff, administrators).
- `id` (UUID, PK)
- `email` (String, Unique, Not Null, Indexed)
- `password_hash` (String, Not Null)
- `full_name` (String, Not Null)
- `phone` (String, Nullable)
- Staff/admin permissions are not stored as global user roles. They come exclusively from active `OrganizationMembership` records; ordinary accounts act as customers outside an organization.
- `is_active` (Boolean, Default: `true`)
- `created_at`, `updated_at` (Timestamp)

### 2.2 `organizations`
Represents a clinic, hospital, or service center.
- `id` (UUID, PK)
- `name` (String, Not Null)
- `slug` (String, Unique, Not Null, Indexed)
- `description` (Text, Nullable)
- `address` (String, Nullable)
- `timezone` (String, Default: `UTC`)
- `is_active` (Boolean, Default: `true`)
- `created_at`, `updated_at` (Timestamp)

### 2.3 `organization_memberships`
Maps users to organizations with organization-scoped roles for data isolation.
- `id` (UUID, PK)
- `user_id` (UUID, FK -> `users.id`, Not Null)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null)
- `role` (Enum: `staff`, `admin`, Not Null)
- `is_active` (Boolean, Default: `true`)
- `created_at` (Timestamp)
- **Constraint:** Unique(`user_id`, `organization_id`)

### 2.4 `services`
Services offered by an organization (e.g., *General Consultation*, *Blood Lab*, *Pharmacy*).
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null, Indexed)
- `name` (String, Not Null)
- `code_prefix` (String(5), Not Null — e.g., `"GC"`, `"LAB"`)
- `description` (Text, Nullable)
- `estimated_service_minutes` (Integer, Default: `10`)
- `is_active` (Boolean, Default: `true`)
- `created_at`, `updated_at` (Timestamp)

### 2.5 `counters`
Physical or virtual service counters/rooms within an organization.
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null, Indexed)
- `service_id` (UUID, FK -> `services.id`, Nullable)
- `name` (String, Not Null — e.g., `"Counter 1"`, `"Room 204"`)
- `status` (Enum: `open`, `paused`, `closed`, Default: `closed`)
- `assigned_staff_id` (UUID, FK -> `users.id`, Nullable)
- `created_at`, `updated_at` (Timestamp)

### 2.6 `queues`
Active queue instances for a service (e.g., daily queue or shift queue).
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null, Indexed)
- `service_id` (UUID, FK -> `services.id`, Not Null, Indexed)
- `name` (String, Not Null)
- `status` (Enum: `open`, `paused`, `closed`, Default: `open`)
- `current_token_number` (Integer, Default: `0`)
- `queue_date` (Date, Not Null, Indexed)
- `created_at`, `updated_at` (Timestamp)
- **Constraint:** Unique(`service_id`, `queue_date`, `name`)

### 2.7 `queue_tokens`
Individual customer tickets in a queue.
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null, Indexed)
- `service_id` (UUID, FK -> `services.id`, Not Null)
- `queue_id` (UUID, FK -> `queues.id`, Not Null, Indexed)
- `customer_id` (UUID, FK -> `users.id`, Not Null, Indexed)
- `token_number` (Integer, Not Null)
- `display_code` (String(16), Not Null — e.g., `"GC-014"`)
- `status` (Enum: `waiting`, `called`, `serving`, `served`, `skipped`, `cancelled`, Default: `waiting`, Indexed)
- `priority` (Integer, Default: `0`)
- `joined_at` (Timestamp, Not Null)
- `called_at` (Timestamp, Nullable)
- `served_at` (Timestamp, Nullable)
- `cancelled_at` (Timestamp, Nullable)
- **Constraint:** Unique(`queue_id`, `token_number`)

### 2.8 `queue_events`
Immutable audit log of all token status transitions for analytics and ML training.
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null, Indexed)
- `queue_id` (UUID, FK -> `queues.id`, Not Null, Indexed)
- `token_id` (UUID, FK -> `queue_tokens.id`, Not Null, Indexed)
- `actor_id` (UUID, FK -> `users.id`, Nullable)
- `event_type` (Enum: `joined`, `called`, `recalled`, `serving_started`, `served`, `skipped`, `cancelled`, Not Null)
- `metadata_json` (JSONB, Nullable)
- `created_at` (Timestamp, Not Null, Indexed)

### 2.9 `service_sessions`
Tracks actual service duration at a counter for staff metrics and ML feature engineering.
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null, Indexed)
- `service_id` (UUID, FK -> `services.id`, Not Null)
- `counter_id` (UUID, FK -> `counters.id`, Not Null)
- `staff_id` (UUID, FK -> `users.id`, Not Null)
- `token_id` (UUID, FK -> `queue_tokens.id`, Unique, Not Null)
- `started_at` (Timestamp, Not Null)
- `ended_at` (Timestamp, Nullable)
- `duration_seconds` (Integer, Nullable)

### 2.10 `notifications`
In-app notifications delivered to customers.
- `id` (UUID, PK)
- `user_id` (UUID, FK -> `users.id`, Not Null, Indexed)
- `organization_id` (UUID, FK -> `organizations.id`, Nullable)
- `token_id` (UUID, FK -> `queue_tokens.id`, Nullable)
- `title` (String, Not Null)
- `message` (Text, Not Null)
- `is_read` (Boolean, Default: `false`)
- `created_at` (Timestamp, Not Null)

### 2.11 `refresh_sessions`\nStores revocable refresh-token sessions; only a hash of the refresh token is persisted.\n- `id` (UUID, PK)\n- `user_id` (UUID, FK -> `users.id`, Not Null, Indexed)\n- `token_hash` (String, Unique, Not Null)\n- `expires_at` (Timestamp, Not Null)\n- `revoked_at` (Timestamp, Nullable)\n- `created_at` (Timestamp, Not Null)\n\n### 2.12 `prediction_records`
Stores ML wait-time predictions alongside actual outcomes for model evaluation.
- `id` (UUID, PK)
- `organization_id` (UUID, FK -> `organizations.id`, Not Null, Indexed)
- `service_id` (UUID, FK -> `services.id`, Not Null)
- `token_id` (UUID, FK -> `queue_tokens.id`, Not Null, Indexed)
- `predicted_wait_seconds` (Integer, Not Null)
- `actual_wait_seconds` (Integer, Nullable)
- `model_version` (String, Not Null)
- `features_json` (JSONB, Nullable)
- `created_at` (Timestamp, Not Null)
