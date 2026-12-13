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
    """Send a chat completion request to local Ollama and return the response JSON."""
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
            return response.json()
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
