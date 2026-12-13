"""AI conversation orchestration and server-side tool execution."""

import json
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.ollama_client import chat_with_ollama
from app.ai.prompts import SYSTEM_PROMPT
from app.ai.tool_registry import ALLOWED_TOOLS, MUTATION_TOOLS, OLLAMA_TOOLS
from app.ml.predictor import predict_token_wait_time
from app.models.organization import Organization, OrganizationMembership, Service
from app.models.queue import Queue, QueueToken, TokenStatus
from app.models.user import User
from app.services import ai_approval_service, queue_service


MAX_TOOL_ROUNDS = 4
_READ_ONLY_ARGUMENTS = {
    "get_my_active_tokens": set(),
    "get_queue_status": {"queue_id"},
    "get_token_details": {"token_id"},
    "get_wait_time_estimate": {"token_id"},
    "get_organization_queue_summary": {"organization_id"},
}


def _validate_read_only_arguments(tool_name: str, arguments: object) -> dict:
    expected = _READ_ONLY_ARGUMENTS.get(tool_name)
    if expected is None or not isinstance(arguments, dict) or set(arguments) != expected:
        raise ValueError("Invalid tool arguments.")
    validated = {}
    for key in expected:
        validated[key] = str(UUID(str(arguments[key])))
    return validated


async def _execute_read_only_tool(
    db: AsyncSession, user: User, tool_name: str, args: dict
) -> dict:
    """Execute an allow-listed read-only tool with strict authorization."""
    if tool_name == "get_my_active_tokens":
        tokens = await queue_service.get_my_active_tokens(db, user.id)
        return {"tokens": [t.model_dump(mode="json") for t in tokens]}

    if tool_name == "get_queue_status":
        status_res = await queue_service.get_queue_status(
            db, UUID(args["queue_id"]), user.id
        )
        return status_res.model_dump(mode="json")

    if tool_name == "get_token_details":
        details = await queue_service.get_token_details(
            db, UUID(args["token_id"]), user.id
        )
        return details.model_dump(mode="json")

    if tool_name == "get_wait_time_estimate":
        pred = await predict_token_wait_time(db, UUID(args["token_id"]), user.id)
        return json.loads(json.dumps(pred, default=str))

    if tool_name == "get_organization_queue_summary":
        org_id = UUID(args["organization_id"])
        membership = (
            await db.execute(
                select(OrganizationMembership.id).where(
                    OrganizationMembership.user_id == user.id,
                    OrganizationMembership.organization_id == org_id,
                    OrganizationMembership.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if membership is None:
            raise HTTPException(
                status_code=403,
                detail="Staff or admin membership required for this organization.",
            )
        org = (
            await db.execute(
                select(Organization).where(
                    Organization.id == org_id, Organization.is_active.is_(True)
                )
            )
        ).scalar_one_or_none()
        if org is None:
            raise HTTPException(status_code=404, detail="Organization not found or inactive.")
        try:
            today = datetime.now(ZoneInfo(org.timezone)).date()
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise HTTPException(
                status_code=500, detail="The organization's timezone configuration is invalid."
            ) from exc

        rows = (
            await db.execute(
                select(
                    Queue.id,
                    Service.name,
                    Queue.status,
                    func.count(QueueToken.id).filter(
                        QueueToken.status == TokenStatus.WAITING
                    ),
                )
                .join(Service, Queue.service_id == Service.id)
                .outerjoin(QueueToken, QueueToken.queue_id == Queue.id)
                .where(
                    Queue.organization_id == org_id,
                    Queue.queue_date == today,
                )
                .group_by(Queue.id, Service.name, Queue.status)
            )
        ).all()
        return {
            "organization_id": str(org_id),
            "date": today.isoformat(),
            "queues": [
                {
                    "queue_id": str(q_id),
                    "service_name": svc_name,
                    "status": q_status.value,
                    "waiting_count": waiting_count,
                }
                for q_id, svc_name, q_status, waiting_count in rows
            ],
        }

    return {"error": "Unsupported read-only tool."}


async def run_ai_chat(
    db: AsyncSession, user: User, user_message: str
) -> dict:
    """Orchestrate Ollama chat with bounded tool-calling rounds and approvals."""
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    pending_approvals: list[dict] = []
    final_reply = ""

    for _ in range(MAX_TOOL_ROUNDS):
        response = await chat_with_ollama(messages=messages, tools=OLLAMA_TOOLS)
        assistant_msg = response["message"]
        messages.append(assistant_msg)
        tool_calls = assistant_msg.get("tool_calls") or []

        if not tool_calls:
            final_reply = assistant_msg.get("content", "")
            break

        for call in tool_calls:
            fn = call.get("function", {}) if isinstance(call, dict) else {}
            tool_name = fn.get("name", "") if isinstance(fn, dict) else ""
            raw_args = fn.get("arguments", {}) if isinstance(fn, dict) else {}
            if isinstance(raw_args, str):
                try:
                    raw_args = json.loads(raw_args)
                except json.JSONDecodeError:
                    raw_args = None

            if tool_name not in ALLOWED_TOOLS:
                tool_result = {"error": "Requested tool is not allowed."}
            elif tool_name in MUTATION_TOOLS:
                try:
                    if not isinstance(raw_args, dict):
                        raise ValueError("Invalid arguments.")
                    org_id = UUID(str(raw_args.get("organization_id", "")))
                    approval = await ai_approval_service.create_pending_approval(
                        db=db,
                        user_id=user.id,
                        organization_id=org_id,
                        tool_name=tool_name,
                        arguments=raw_args,
                    )
                    summary = {
                        "approval_id": str(approval.id),
                        "tool_name": approval.tool_name,
                        "arguments": approval.arguments,
                        "status": approval.status.value,
                        "expires_at": approval.expires_at.isoformat(),
                    }
                    pending_approvals.append(summary)
                    tool_result = {
                        "pending_approval": summary,
                        "message": "Action requires explicit user approval before execution.",
                    }
                except HTTPException as exc:
                    tool_result = {"error": exc.detail}
                except (ValueError, TypeError, KeyError):
                    tool_result = {"error": "Invalid arguments for mutation tool."}
            else:
                try:
                    validated_args = _validate_read_only_arguments(tool_name, raw_args)
                    tool_result = await _execute_read_only_tool(
                        db, user, tool_name, validated_args
                    )
                except HTTPException as exc:
                    tool_result = {"error": exc.detail}
                except (ValueError, TypeError, KeyError):
                    tool_result = {"error": "Invalid arguments for read-only tool."}

            messages.append(
                {
                    "role": "tool",
                    "content": json.dumps(tool_result),
                }
            )
    else:
        final_reply = (
            "Reached maximum tool-execution rounds. "
            "Please review any pending approvals or refine your request."
        )

    return {
        "reply": final_reply,
        "pending_approvals": pending_approvals,
    }
