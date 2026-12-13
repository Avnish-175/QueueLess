# QueueLess — WebSocket Event Contracts (Phase 5)

Real-time updates are delivered over WebSockets and fanned out across backend workers using **Redis Pub/Sub** (`queueless:events:*`). If Redis is unavailable, the application logs a warning and continues serving REST requests without crashing.

## 1. Endpoints & Authentication Flow

- **Customer Token Stream:** `ws://<host>/api/v1/ws/tokens/{token_id}`
- **Staff/Admin Organization Stream:** `ws://<host>/api/v1/ws/organizations/{org_id}`

### Initial-Message Authentication
Access tokens are **not** placed in URL query parameters. After the WebSocket opens, the client must send an initial JSON auth frame within 10 seconds:
```json
{
  "type": "auth",
  "token": "<jwt_access_token>"
}
```
- The server validates the JWT, checks `User.is_active`, and verifies database ownership (`QueueToken.customer_id == user.id` for token streams; active `OrganizationMembership` for organization streams).
- Unauthorized connections are closed with code `4001` (auth failed) or `4003` (forbidden).

---

## 2. Event Envelope

```json
{
  "event": "event.name",
  "timestamp": "2026-12-13T11:20:00Z",
  "organization_id": "uuid",
  "queue_id": "uuid",
  "token_id": "uuid-or-null",
  "data": {}
}
```

---

## 3. Published Events

- `token_joined` — Customer joined a queue (`org` + `token` channels).
- `token_called` — Staff called a token to a counter (`org` + `token` channels).
- `service_started` — Staff started serving a token (`org` + `token` channels).
- `service_completed` — Staff completed serving a token (`org` + `token` channels).
- `token_skipped` — Staff skipped a token (`org` + `token` channels).
- `token_recalled` — Staff recalled a called token (`org` + `token` channels).
- `queue_updated` — Queue state/counts changed (`org` channel).
- `queue_position_updated` — Individual waiting position recalculated (`token` channel only, never broadcast to the whole organization).

---

## 4. Frontend Reconnection Behavior

[wsClient.js](file:///c:/Users/ak789/Desktop/proj/QueueLess/frontend/src/api/wsClient.js) prevents duplicate connections, sends the initial auth frame on `onopen`, ignores malformed JSON frames, and reconnects on unexpected disconnects with bounded exponential backoff (1s up to 30s).
