"""Async Redis connection manager for Pub/Sub real-time event distribution."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable

import redis.asyncio as aioredis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)

CHANNEL_PREFIX = "queueless:events:"


class RedisManager:
    """Manages async Redis connection and Pub/Sub listener lifecycle."""

    def __init__(self) -> None:
        self._client: aioredis.Redis | None = None
        self._pubsub: aioredis.client.PubSub | None = None
        self._listener_task: asyncio.Task | None = None
        self._message_handler: Callable[[str, dict], Awaitable[None]] | None = None

    async def connect(
        self, message_handler: Callable[[str, dict], Awaitable[None]]
    ) -> None:
        """Initialize Redis client and start background Pub/Sub listener."""
        self._message_handler = message_handler
        try:
            self._client = aioredis.from_url(
                settings.REDIS_URL, decode_responses=True
            )
            await self._client.ping()
            self._pubsub = self._client.pubsub()
            await self._pubsub.psubscribe(f"{CHANNEL_PREFIX}*")
            self._listener_task = asyncio.create_task(self._listen())
            logger.info("Connected to Redis for real-time event broadcasting.")
        except (RedisError, OSError) as exc:
            logger.warning("Redis unavailable; real-time fanout disabled: %s", exc)
            await self.disconnect()

    async def _listen(self) -> None:
        """Listen for Redis Pub/Sub messages and dispatch to WebSocket manager."""
        if self._pubsub is None:
            return
        try:
            async for message in self._pubsub.listen():
                if message.get("type") != "pmessage":
                    continue
                channel = message.get("channel", "")
                raw_data = message.get("data")
                if not isinstance(raw_data, str):
                    continue
                try:
                    payload = json.loads(raw_data)
                except json.JSONDecodeError:
                    continue
                if self._message_handler is not None:
                    await self._message_handler(channel, payload)
        except asyncio.CancelledError:
            pass
        except (RedisError, OSError) as exc:
            logger.warning("Redis Pub/Sub listener stopped: %s", exc)

    async def publish(self, channel: str, payload: dict) -> None:
        """Publish an event payload to a Redis channel; fail gracefully if offline."""
        if self._client is None:
            return
        try:
            await self._client.publish(channel, json.dumps(payload))
        except (RedisError, OSError) as exc:
            logger.warning("Failed to publish Redis event to %s: %s", channel, exc)

    async def disconnect(self) -> None:
        """Close Pub/Sub listener and Redis client cleanly."""
        if self._listener_task is not None:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
            self._listener_task = None

        if self._pubsub is not None:
            try:
                await self._pubsub.punsubscribe(f"{CHANNEL_PREFIX}*")
                await self._pubsub.close()
            except (RedisError, OSError):
                pass
            self._pubsub = None

        if self._client is not None:
            try:
                await self._client.close()
            except (RedisError, OSError):
                pass
            self._client = None


redis_manager = RedisManager()
