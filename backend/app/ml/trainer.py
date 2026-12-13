"""CPU-only scikit-learn training, chronological evaluation, and joblib persistence."""

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import (
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.ml.features import FEATURE_COLUMNS, FEATURE_SCHEMA_VERSION, build_training_dataframe

MIN_TRAINING_SAMPLES = 20
MODEL_FILENAME = "wait_time_model.joblib"


class HistoricalAverageBaseline(BaseEstimator, RegressorMixin):
    """Simple baseline predicting the training-set mean waiting time."""

    def fit(self, X, y):
        self.mean_ = float(np.mean(y))
        return self

    def predict(self, X):
        return np.full(shape=(len(X),), fill_value=self.mean_, dtype=float)


def get_model_path(organization_id: UUID) -> Path:
    return Path(settings.ML_MODEL_DIR) / f"org_{organization_id}" / MODEL_FILENAME


def train_and_select_model(df: pd.DataFrame, organization_id: UUID) -> dict:
    """Train candidate models on chronological split, evaluate, and persist best."""
    if len(df) < MIN_TRAINING_SAMPLES:
        return {
            "trained": False,
            "reason": (
                f"Insufficient completed samples ({len(df)}). "
                f"At least {MIN_TRAINING_SAMPLES} required."
            ),
            "sample_count": len(df),
        }

    split_idx = max(1, int(len(df) * 0.8))
    train_df = df.iloc[:split_idx]
    val_df = df.iloc[split_idx:]
    if val_df.empty:
        return {
            "trained": False,
            "reason": "Validation split is empty.",
            "sample_count": len(df),
        }

    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df["target_wait_minutes"]
    X_val = val_df[FEATURE_COLUMNS]
    y_val = val_df["target_wait_minutes"]

    candidates = {
        "historical_average_baseline": HistoricalAverageBaseline(),
        "random_forest": RandomForestRegressor(
            n_estimators=100, max_depth=10, random_state=42, n_jobs=-1
        ),
        "gradient_boosting": GradientBoostingRegressor(
            n_estimators=100, max_depth=4, random_state=42
        ),
        "hist_gradient_boosting": HistGradientBoostingRegressor(
            max_iter=100, max_depth=6, random_state=42
        ),
    }

    results: dict[str, dict] = {}
    best_name = None
    best_model = None
    best_mae = float("inf")

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        preds = np.clip(model.predict(X_val), 0.0, None)
        mae = float(mean_absolute_error(y_val, preds))
        rmse = float(root_mean_squared_error(y_val, preds))
        r2 = float(r2_score(y_val, preds)) if len(y_val) > 1 else 0.0
        results[name] = {"mae": mae, "rmse": rmse, "r2": r2}
        if mae < best_mae:
            best_mae = mae
            best_name = name
            best_model = model

    version = datetime.now(timezone.utc).strftime("v%Y%m%d%H%M%S")
    artifact = {
        "model": best_model,
        "model_name": best_name,
        "model_version": version,
        "feature_columns": FEATURE_COLUMNS,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "validation_metrics": results[best_name],
        "all_candidates": results,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": len(df),
    }

    model_path = get_model_path(organization_id)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_path)

    return {
        "trained": True,
        "selected_model": best_name,
        "model_version": version,
        "validation_metrics": results[best_name],
        "all_candidates": results,
        "sample_count": len(df),
    }


async def retrain_from_database(db: AsyncSession, organization_id: UUID) -> dict:
    """Extract historical data for an organization and run the training pipeline."""
    df = await build_training_dataframe(db, organization_id)
    return train_and_select_model(df, organization_id)
