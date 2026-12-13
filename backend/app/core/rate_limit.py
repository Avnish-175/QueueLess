"""Redis-backed atomic rate limiting dependency with graceful fallback."""

import logging

from fastapi import HTTPException, Request, status
from redis.exceptions import RedisError

from app.realtime.redis_manager import redis_manager

logger = logging.getLogger(__name__)

_RATE_LIMIT_LUA = """
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("EXPIRE", KEYS[1], tonumber(ARGV[1]))
end
return current
"""


def rate_limit(key_prefix: str, max_requests: int, window_seconds: int):
    """Return a FastAPI dependency enforcing an atomic per-IP rate limit via Redis."""

    async def _limiter(request: Request) -> None:
        client = redis_manager._client
        if client is None:
            return
        client_ip = request.client.host if request.client else "unknown"
        redis_key = f"queueless:rl:{key_prefix}:{client_ip}"
        try:
            count = int(await client.eval(_RATE_LIMIT_LUA, 1, redis_key, window_seconds))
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
