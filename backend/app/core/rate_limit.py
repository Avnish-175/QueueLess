"""Redis-backed rate limiting dependency with graceful fallback if Redis is offline."""

import logging

from fastapi import HTTPException, Request, status
from redis.exceptions import RedisError

from app.realtime.redis_manager import redis_manager

logger = logging.getLogger(__name__)


def rate_limit(key_prefix: str, max_requests: int, window_seconds: int):
    """Return a FastAPI dependency enforcing a per-IP rate limit via Redis."""

    async def _limiter(request: Request) -> None:
        client = redis_manager._client
        if client is None:
            return
        client_ip = request.client.host if request.client else "unknown"
        redis_key = f"queueless:rl:{key_prefix}:{client_ip}"
        try:
            count = await client.incr(redis_key)
            if count == 1:
                await client.expire(redis_key, window_seconds)
            if count > max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please try again shortly.",
                )
        except HTTPException:
            raise
        except (RedisError, OSError) as exc:
            logger.warning("Rate limiter skipped due to Redis error: %s", exc)

    return _limiter
