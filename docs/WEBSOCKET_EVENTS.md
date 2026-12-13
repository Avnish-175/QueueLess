# QueueLess — WebSocket Event Contracts (Phase 5)

Queue events are committed to PostgreSQL first and then published through Redis Pub/Sub (`queueless:events:*`) for cross-worker fanout. PostgreSQL remains the source of truth. Redis reconnects automatically with bounded backoff; while Redis is offline, REST requests continue and real-time delivery is best-effort.

## 1. Endpoints and Authentication

- **Customer token stream:** `ws://<host>/api/v1/ws/tokens/{token_id}`
- **Staff/admin organization stream:** `ws://<host>/api/v1/ws/organizations/{org_id}`

After the WebSocket opens, the client must send an initial JSON authentication frame within 10 seconds:

```json
{
  "type": "auth",
  "token": "<jwt_access_token>"
}
```

The JWT is never placed in the URL. The server validates the access token and active user, then checks:
- Customer token stream: the token belongs to the authenticated customer.
- Organization stream: the user has an active membership in the requested organization.
- Admins receive organization events. Staff receive counter-specific events only for counters currently assigned to them.

The server sends an `event: connected` acknowledgement only after authentication and authorization succeed. Unauthorized sockets close with code `4001` (authentication failure) or `4003` (forbidden).

## 2. Event Envelope

```json
{
  "event": "event.name",
  "timestamp": "ISO-8601 timestamp",
  "organization_id": "uuid",
  "queue_id": "uuid",
  "token_id": "uuid-or-null",
  "data": {}
}
```

## 3. Published Events

- `token_joined` — customer joined a queue.
- `token_called` — staff called a token; includes `counter_id` and `counter_name`.
- `service_started` — service started; includes `counter_id` when assigned.
- `service_completed` — service completed; includes `counter_id` when assigned.
- `token_skipped` — token skipped; includes `counter_id` when assigned.
- `token_recalled` — token recalled; includes `counter_id` when assigned.
- `queue_updated` — aggregate queue state changed; no customer-specific token details.
- `queue_position_updated` — individual waiting position; sent only to that token's private channel, never broadcast to the organization.

Counter-specific event payloads are filtered by the WebSocket manager for staff sockets. Admin sockets can receive all organization events.

## 4. Frontend Reconnection

The frontend WebSocket client:
- Sends the JWT as the initial JSON frame.
- Treats the server's `connected` event as confirmation of a successful connection.
- Ignores malformed JSON frames.
- Retries unexpected network disconnects with bounded exponential backoff (1–30 seconds).
- Stops retrying after authentication/authorization close codes `4001` and `4003`; the caller can explicitly invoke `reconnect()` after credentials or access have changed.
