# QueueLess — WebSocket Event Contracts

Real-time updates are delivered over WebSockets (`/ws`) and fanned out across backend workers using **Redis Pub/Sub**.

## 1. Connection & Authentication

- **Endpoint:** `ws://<host>/ws` (use `wss://` in production).
- Never place JWTs in the URL query string because URLs may be logged.
- After connecting, the client sends an initial `auth` message containing its access token. The server validates it before accepting subscriptions; unauthenticated sockets are closed after a short timeout.
- Clients may request queue/organization subscriptions, but the server derives `user_id` from the validated token and checks organization membership and queue visibility before subscribing. Clients cannot subscribe to arbitrary user channels.

---

## 2. Event Envelope

All WebSocket messages share a consistent JSON structure:

```json
{
  "event": "event.name",
  "timestamp": "2026-12-13T11:20:00Z",
  "organization_id": "uuid",
  "data": {}
}
```

---

## 3. Event Specifications

### 3.1 `queue.updated`
Emitted whenever a queue's waiting count, current token, or status changes.
- **Authorized Recipients:** Any authenticated user subscribed to `queue:{queue_id}` or `org:{organization_id}`.
- **Payload:**
  ```json
  {
    "event": "queue.updated",
    "timestamp": "2026-12-13T11:20:00Z",
    "organization_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "data": {
      "queue_id": "2c5ea4c0-4067-11e9-8bad-9b1deb4d3b7d",
      "status": "open",
      "waiting_count": 12,
      "current_token_display": "GC-014"
    }
  }
  ```

### 3.2 `token.called`
Emitted when staff calls a token to a specific counter.
- **Authorized Recipients:**
  - The token's owning customer (`user:{customer_id}`).
  - Staff/Admin members of `org:{organization_id}`.
- **Payload:**
  ```json
  {
    "event": "token.called",
    "timestamp": "2026-12-13T11:21:15Z",
    "organization_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "data": {
      "token_id": "7f9c24e0-...",
      "display_code": "GC-015",
      "queue_id": "2c5ea4c0-...",
      "counter_id": "4a1e8b10-...",
      "counter_name": "Room 204"
    }
  }
  ```

### 3.3 `token.served`
Emitted when a customer's service is completed.
- **Authorized Recipients:**
  - The token's owning customer (`user:{customer_id}`).
  - Staff/Admin members of `org:{organization_id}`.
- **Payload:**
  ```json
  {
    "event": "token.served",
    "timestamp": "2026-12-13T11:32:00Z",
    "organization_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "data": {
      "token_id": "7f9c24e0-...",
      "display_code": "GC-015",
      "queue_id": "2c5ea4c0-...",
      "duration_seconds": 645
    }
  }
  ```

### 3.4 `token.skipped`
Emitted when a called customer does not show up and staff skips the token.
- **Authorized Recipients:**
  - The token's owning customer (`user:{customer_id}`).
  - Staff/Admin members of `org:{organization_id}`.
- **Payload:**
  ```json
  {
    "event": "token.skipped",
    "timestamp": "2026-12-13T11:24:00Z",
    "organization_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "data": {
      "token_id": "7f9c24e0-...",
      "display_code": "GC-015",
      "queue_id": "2c5ea4c0-..."
    }
  }
  ```

### 3.5 `counter.status_changed`
Emitted when a counter is opened, paused, or closed.
- **Authorized Recipients:** Staff/Admin members of `org:{organization_id}` (and optionally customers viewing the organization's live status).
- **Payload:**
  ```json
  {
    "event": "counter.status_changed",
    "timestamp": "2026-12-13T11:25:00Z",
    "organization_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
    "data": {
      "counter_id": "4a1e8b10-...",
      "counter_name": "Room 204",
      "status": "paused",
      "service_id": "1d2f3a40-..."
    }
  }
  ```
