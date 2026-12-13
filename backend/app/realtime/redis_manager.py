"""Async Redis connection manager with bounded automatic reconnection."""
import asyncio
import json
import logging
from collections.abc import Awaitable, Callable

import redis.asyncio as aioredis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)
CHANNEL_PREFIX = "queueless:events:"
INITIAL_RETRY_SECONDS = 1
MAX_RETRY_SECONDS = 30


class RedisManager:
    """Owns the Redis client and reconnecting Pub/Sub listener lifecycle."""

    def __init__(self) -> None:
        self._client: aioredis.Redis | None = None
        self._pubsub: aioredis.client.PubSub | None = None
        self._listener_task: asyncio.Task | None = None
        self._message_handler: Callable[[str, dict], Awaitable[None]] | None = None
        self._stopping = False

    async def connect(self, message_handler: Callable[[str, dict], Awaitable[None]]) -> None:
        """Start a background connection loop; startup never depends on Redis."""
        self._message_handler = message_handler
        self._stopping = False
        if self._listener_task is None or self._listener_task.done():
            self._listener_task = asyncio.create_task(self._connection_loop())

    async def _close_connection(self) -> None:
        if self._pubsub is not None:
            try:
                await self._pubsub.punsubscribe(f"{CHANNEL_PREFIX}*")
                await self._pubsub.aclose()
            except (RedisError, OSError):
                logger.debug("Error closing Redis Pub/Sub connection.", exc_info=True)
            self._pubsub = None
        if self._client is not None:
            try:
                await self._client.aclose()
            except (RedisError, OSError):
                logger.debug("Error closing Redis client.", exc_info=True)
            self._client = None

    async def _connection_loop(self) -> None:
        delay = INITIAL_RETRY_SECONDS
        while not self._stopping:
            try:
                client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
                self._client = client
                await client.ping()
                pubsub = client.pubsub()
                await pubsub.psubscribe(f"{CHANNEL_PREFIX}*")
                self._pubsub = pubsub
                delay = INITIAL_RETRY_SECONDS
                logger.info("Redis Pub/Sub connected.")
                async for message in pubsub.listen():
                    if self._stopping:
                        break
                    if message.get("type") != "pmessage":
                        continue
                    raw_data = message.get("data")
                    if not isinstance(raw_data, str):
                        continue
                    try:
                        payload = json.loads(raw_data)
                    except (json.JSONDecodeError, TypeError):
                        logger.warning("Ignoring malformed Redis event payload.")
                        continue
                    if isinstance(payload, dict) and self._message_handler is not None:
                        await self._message_handler(message.get("channel", ""), payload)
                if not self._stopping:
                    raise RedisError("Redis Pub/Sub listener ended unexpectedly.")
            except asyncio.CancelledError:
                break
            except (RedisError, OSError) as exc:
                if not self._stopping:
                    logger.warning("Redis unavailable; retrying in %s seconds: %s", delay, exc)
            finally:
                await self._close_connection()
            if not self._stopping:
                await asyncio.sleep(delay)
                delay = min(delay * 2, MAX_RETRY_SECONDS)

    async def publish(self, channel: str, payload: dict) -> None:
        """Publish best-effort events; PostgreSQL remains the source of truth."""
        client = self._client
        if client is None:
            return
        try:
            await client.publish(channel, json.dumps(payload))
        except (RedisError, OSError) as exc:
            logger.warning("Redis publish failed for %s: %s", channel, exc)

    async def disconnect(self) -> None:
        """Stop reconnection and close all Redis resources."""
        self._stopping = True
        task = self._listener_task
        self._listener_task = None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        await self._close_connection()


redis_manager = RedisManager()
