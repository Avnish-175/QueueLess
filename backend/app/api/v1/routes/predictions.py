"""ML waiting-time prediction and retraining routes."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_customer, require_org_admin
from app.db.session import get_db
from app.models.organization import OrganizationMembership
from app.models.user import User
from app.ml.predictor import predict_token_wait_time
from app.ml.trainer import retrain_from_database
from app.schemas.prediction import RetrainResponse, TokenPredictionResponse

router = APIRouter(prefix="/predictions", tags=["ML Predictions"])


@router.get("/tokens/{token_id}", response_model=TokenPredictionResponse)
async def get_token_prediction(
    token_id: UUID,
    current_user: User = Depends(get_current_customer),
    db: AsyncSession = Depends(get_db),
):
    """Get ML-predicted waiting time (or fallback) for a token."""
    return await predict_token_wait_time(db, token_id, current_user.id)


@router.post("/organizations/{org_id}/retrain", response_model=RetrainResponse)
async def retrain_model(
    org_id: UUID,
    _admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Trigger supervised model retraining from completed PostgreSQL records for this org."""
    return await retrain_from_database(db, org_id)
