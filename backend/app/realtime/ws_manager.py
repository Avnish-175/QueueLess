"""WebSocket connection manager for customer token and staff org channels."""

import logging
from collections import defaultdict
from uuid import UUID

from fastapi import WebSocket

from app.realtime.redis_manager import CHANNEL_PREFIX

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Tracks local WebSocket connections and routes Redis Pub/Sub events."""

    def __init__(self) -> None:
        self._channels: dict[str, set[WebSocket]] = defaultdict(set)

    @staticmethod
    def token_channel(token_id: UUID) -> str:
        return f"{CHANNEL_PREFIX}token:{token_id}"

    @staticmethod
    def org_channel(org_id: UUID) -> str:
        return f"{CHANNEL_PREFIX}org:{org_id}"

    def subscribe(self, channel: str, websocket: WebSocket) -> None:
        self._channels[channel].add(websocket)

    def unsubscribe(self, channel: str, websocket: WebSocket) -> None:
        sockets = self._channels.get(channel)
        if sockets is not None:
            sockets.discard(websocket)
            if not sockets:
                self._channels.pop(channel, None)

    async def dispatch_message(self, channel: str, payload: dict) -> None:
        """Send a Redis Pub/Sub payload to all local sockets subscribed to channel."""
        sockets = list(self._channels.get(channel, ()))
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                self.unsubscribe(channel, ws)


ws_manager = WebSocketManager()
