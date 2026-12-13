"""Wait-time prediction service with joblib model loading and fallback."""

from datetime import timedelta
from uuid import UUID

import joblib
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import utc_now
from app.models.organization import OrganizationMembership, Service
from app.models.queue import Queue, QueueToken
from app.ml.features import FEATURE_COLUMNS, extract_live_features
from app.ml.trainer import get_model_path


def _load_artifact() -> dict | None:
    path = get_model_path()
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
    """Predict waiting time in minutes for a token (owner or org staff/admin)."""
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

    features = await extract_live_features(db, token, queue, service)
    now = utc_now()
    artifact = _load_artifact()

    if artifact is not None:
        model = artifact["model"]
        X = pd.DataFrame([[features[col] for col in FEATURE_COLUMNS]], columns=FEATURE_COLUMNS)
        pred_minutes = max(0.0, float(model.predict(X)[0]))
        mae = float(artifact.get("validation_metrics", {}).get("mae", 2.0))
        low = max(0.0, round(pred_minutes - mae, 1))
        high = round(pred_minutes + mae, 1)
        source = "ml_model"
        model_version = artifact.get("model_version", "unknown")
    else:
        pred_minutes = max(0.0, float(features["queue_workload"]))
        low = max(0.0, round(pred_minutes * 0.75, 1))
        high = round(pred_minutes * 1.25, 1)
        source = "fallback_estimate"
        model_version = None

    est_rounded = round(pred_minutes, 1)
    expected_start = now + timedelta(minutes=pred_minutes)

    return {
        "token_id": token.id,
        "token_code": token.token_code,
        "estimated_wait_minutes": est_rounded,
        "expected_service_start_at": expected_start,
        "uncertainty_range_minutes": [low, high],
        "source": source,
        "model_version": model_version,
    }
