"""Async HTTP client for local Ollama /api/chat."""

import logging

import httpx
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)


async def chat_with_ollama(
    messages: list[dict],
    tools: list[dict] | None = None,
) -> dict:
    """Send a chat completion request to local Ollama and validate its response."""
    url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
    payload: dict = {
        "model": settings.OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
    }
    if tools:
        payload["tools"] = tools

    try:
        async with httpx.AsyncClient(
            timeout=float(settings.OLLAMA_TIMEOUT_SECONDS)
        ) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            if (
                not isinstance(data, dict)
                or not isinstance(data.get("message"), dict)
                or not isinstance(data["message"].get("content", ""), str)
                or (
                    "tool_calls" in data["message"]
                    and not isinstance(data["message"]["tool_calls"], list)
                )
            ):
                raise ValueError("Unexpected Ollama response structure.")
            return data
    except httpx.TimeoutException as exc:
        logger.warning("Ollama request timed out: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Local AI assistant timed out. Please try again.",
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Ollama unavailable or returned invalid response: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local AI assistant is currently unavailable.",
        ) from exc
