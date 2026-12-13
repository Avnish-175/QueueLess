"""Wait-time prediction service with org-isolated joblib loading and fallback."""

from datetime import timedelta
from uuid import UUID

import joblib
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import utc_now
from app.models.organization import Counter, CounterStatus, OrganizationMembership, Service
from app.models.queue import Queue, QueueToken, TokenStatus
from app.ml.features import FEATURE_COLUMNS, extract_live_features
from app.ml.trainer import get_model_path


def _load_artifact(organization_id: UUID) -> dict | None:
    path = get_model_path(organization_id)
    if not path.exists():
        return None
    try:
        artifact = joblib.load(path)
        if isinstance(artifact, dict) and "model" in artifact:
            return artifact
    except Exception:
        return None
    return None


async def predict_token_wait_time(
    db: AsyncSession, token_id: UUID, requester_id: UUID
) -> dict:
    """Predict waiting time in minutes for an active token (owner or org staff/admin)."""
    row = (
        await db.execute(
            select(QueueToken, Queue, Service)
            .join(Queue, QueueToken.queue_id == Queue.id)
            .join(Service, Queue.service_id == Service.id)
            .where(QueueToken.id == token_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Token not found.",
        )

    token, queue, service = row
    if token.customer_id != requester_id:
        membership = (
            await db.execute(
                select(OrganizationMembership.id).where(
                    OrganizationMembership.user_id == requester_id,
                    OrganizationMembership.organization_id == queue.organization_id,
                    OrganizationMembership.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this token's prediction.",
            )

    if token.status in (TokenStatus.SERVED, TokenStatus.CANCELLED, TokenStatus.SKIPPED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Predictions are only available for active tokens (current status: '{token.status.value}').",
        )

    now = utc_now()
    if token.status == TokenStatus.SERVING:
        return {
            "token_id": token.id,
            "token_code": token.token_code,
            "estimated_wait_minutes": 0.0,
            "expected_service_start_at": token.service_started_at or now,
            "uncertainty_range_minutes": [0.0, 0.0],
            "uncertainty_note": "Service has already started.",
            "source": "already_serving",
            "model_version": None,
        }

    if token.status == TokenStatus.CALLED:
        return {
            "token_id": token.id,
            "token_code": token.token_code,
            "estimated_wait_minutes": 0.0,
            "expected_service_start_at": now,
            "uncertainty_range_minutes": [0.0, 1.0],
            "uncertainty_note": "Token has been called; service expected imminently.",
            "source": "token_called",
            "model_version": None,
        }

    features = await extract_live_features(db, token, queue, service)
    artifact = _load_artifact(queue.organization_id)

    if artifact is not None:
        model = artifact["model"]
        X = pd.DataFrame(
            [[features[col] for col in FEATURE_COLUMNS]], columns=FEATURE_COLUMNS
        )
        pred_minutes = max(0.0, float(model.predict(X)[0]))
        mae = float(artifact.get("validation_metrics", {}).get("mae", 2.0))
        low = max(0.0, round(pred_minutes - mae, 1))
        high = round(pred_minutes + mae, 1)
        source = "ml_model"
        model_version = artifact.get("model_version", "unknown")
        uncertainty_note = "Approximate validation-error band (±1 validation MAE); not a calibrated confidence interval."
    else:
        open_counters = (
            await db.execute(
                select(func.count(Counter.id)).where(
                    Counter.organization_id == queue.organization_id,
                    Counter.primary_service_id == service.id,
                    Counter.status == CounterStatus.OPEN,
                )
            )
        ).scalar_one()
        pred_minutes = max(
            0.0, float(features["queue_workload"]) / max(open_counters, 1)
        )
        low = max(0.0, round(pred_minutes * 0.75, 1))
        high = round(pred_minutes * 1.25, 1)
        source = "fallback_estimate"
        model_version = None
        uncertainty_note = "Heuristic ±25% band based on queue workload and current open counters."

    est_rounded = round(pred_minutes, 1)
    expected_start = now + timedelta(minutes=pred_minutes)

    return {
        "token_id": token.id,
        "token_code": token.token_code,
        "estimated_wait_minutes": est_rounded,
        "expected_service_start_at": expected_start,
        "uncertainty_range_minutes": [low, high],
        "uncertainty_note": uncertainty_note,
        "source": source,
        "model_version": model_version,
    }
