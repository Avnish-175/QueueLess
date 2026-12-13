"""Pydantic v2 schemas for ML wait-time predictions and retraining."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class TokenPredictionResponse(BaseModel):
    token_id: UUID
    token_code: str
    estimated_wait_minutes: float
    expected_service_start_at: datetime
    uncertainty_range_minutes: list[float]
    uncertainty_note: str | None = None
    source: str
    model_version: str | None = None


class RetrainResponse(BaseModel):
    trained: bool
    selected_model: str | None = None
    model_version: str | None = None
    validation_metrics: dict | None = None
    all_candidates: dict | None = None
    sample_count: int
    reason: str | None = None
