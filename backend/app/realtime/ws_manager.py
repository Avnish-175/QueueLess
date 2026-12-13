"""WebSocket connection registry with organization/counter event filtering."""
import logging
from collections import defaultdict
from uuid import UUID

from fastapi import WebSocket

from app.realtime.redis_manager import CHANNEL_PREFIX

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Tracks local sockets and enforces counter visibility for staff streams."""

    def __init__(self) -> None:
        self._channels: dict[str, set[WebSocket]] = defaultdict(set)
        self._counter_access: dict[WebSocket, frozenset[str] | None] = {}

    @staticmethod
    def token_channel(token_id: UUID) -> str:
        return f"{CHANNEL_PREFIX}token:{token_id}"

    @staticmethod
    def org_channel(org_id: UUID) -> str:
        return f"{CHANNEL_PREFIX}org:{org_id}"

    def subscribe(
        self,
        channel: str,
        websocket: WebSocket,
        allowed_counter_ids: set[str] | None = None,
    ) -> None:
        self._channels[channel].add(websocket)
        self._counter_access[websocket] = (
            frozenset(allowed_counter_ids) if allowed_counter_ids is not None else None
        )

    def unsubscribe(self, channel: str, websocket: WebSocket) -> None:
        sockets = self._channels.get(channel)
        if sockets is not None:
            sockets.discard(websocket)
            if not sockets:
                self._channels.pop(channel, None)
        self._counter_access.pop(websocket, None)

    async def dispatch_message(self, channel: str, payload: dict) -> None:
        """Fan out events, filtering counter-specific data for assigned staff."""
        sockets = list(self._channels.get(channel, ()))
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        counter_id = data.get("counter_id")
        for ws in sockets:
            allowed = self._counter_access.get(ws)
            if counter_id is not None and allowed is not None and str(counter_id) not in allowed:
                continue
            try:
                await ws.send_json(payload)
            except Exception:
                logger.debug("Removing stale WebSocket connection.", exc_info=True)
                self.unsubscribe(channel, ws)


ws_manager = WebSocketManager()
