"""Wait-time prediction service with org-isolated ML and remaining-wait fallback."""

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
from app.ml.features import (
    FEATURE_COLUMNS,
    FEATURE_SCHEMA_VERSION,
    count_current_waiting_ahead,
    extract_live_features,
)
from app.ml.trainer import get_model_path


def _load_artifact(organization_id: UUID) -> dict | None:
    path = get_model_path(organization_id)
    if not path.exists():
        return None
    try:
        artifact = joblib.load(path)
        if (
            isinstance(artifact, dict)
            and "model" in artifact
            and artifact.get("feature_columns") == FEATURE_COLUMNS
            and artifact.get("feature_schema_version") == FEATURE_SCHEMA_VERSION
        ):
            return artifact
    except Exception:
        return None
    return None


async def predict_token_wait_time(
    db: AsyncSession, token_id: UUID, requester_id: UUID
) -> dict:
    """Return estimated remaining time until service starts."""
    row = (
        await db.execute(
            select(QueueToken, Queue, Service)
            .join(Queue, QueueToken.queue_id == Queue.id)
            .join(Service, Queue.service_id == Service.id)
            .where(QueueToken.id == token_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found.")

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
    elapsed_minutes = max(0.0, (now - token.joined_at).total_seconds() / 60.0)

    if artifact is not None:
        model_input = pd.DataFrame(
            [[features[column] for column in FEATURE_COLUMNS]],
            columns=FEATURE_COLUMNS,
        )
        predicted_total_wait = max(
            0.0, float(artifact["model"].predict(model_input)[0])
        )
        pred_minutes = max(0.0, predicted_total_wait - elapsed_minutes)
        mae = float(artifact.get("validation_metrics", {}).get("mae", 2.0))
        low = max(0.0, round(pred_minutes - mae, 1))
        high = round(pred_minutes + mae, 1)
        source = "ml_model"
        model_version = artifact.get("model_version", "unknown")
        uncertainty_note = (
            "Approximate remaining-wait band: total-wait validation MAE is "
            "subtracted from the join-time prediction; not a calibrated interval."
        )
    else:
        current_ahead = await count_current_waiting_ahead(db, token)
        open_counters = (
            await db.execute(
                select(func.count(Counter.id)).where(
                    Counter.organization_id == queue.organization_id,
                    Counter.primary_service_id == service.id,
                    Counter.status == CounterStatus.OPEN,
                )
            )
        ).scalar_one()
        historical_avg = features["hist_avg_duration_minutes"]
        pred_minutes = max(
            0.0,
            (float(current_ahead) * historical_avg) / max(open_counters, 1),
        )
        low = max(0.0, round(pred_minutes * 0.75, 1))
        high = round(pred_minutes * 1.25, 1)
        source = "fallback_estimate"
        model_version = None
        uncertainty_note = (
            "Heuristic remaining-wait estimate using current waiting/called "
            "tokens, historical service duration, and currently open counters; "
            "the ±25% band is approximate, not statistically calibrated."
        )

    rounded = round(pred_minutes, 1)
    return {
        "token_id": token.id,
        "token_code": token.token_code,
        "estimated_wait_minutes": rounded,
        "expected_service_start_at": now + timedelta(minutes=pred_minutes),
        "uncertainty_range_minutes": [low, high],
        "uncertainty_note": uncertainty_note,
        "source": source,
        "model_version": model_version,
    }
