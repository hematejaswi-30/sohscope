"""Leakage-free GroupKFold benchmarking, MAPIE CrossConformal calibration, and bundle persistence."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from mapie.regression import CrossConformalRegressor
from sklearn.base import clone
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from sohscope.ml.datasets import load_unified_dataset
from sohscope.ml.features import FEATURE_COLUMNS

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODELS_DIR = PROJECT_ROOT / "models"
BUNDLE_FILENAME = "soh_bundle.joblib"
METRICS_FILENAME = "metrics.json"
CONFIDENCE_LEVEL = 0.90
N_SPLITS = 5

TREE_MODEL_NAMES: frozenset[str] = frozenset(
    {"RandomForestRegressor", "GradientBoostingRegressor", "XGBRegressor"}
)


def build_candidate_models() -> dict[str, Any]:
    """Instantiate candidate models for GroupKFold cross-cell benchmarking."""
    return {
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "RandomForestRegressor": RandomForestRegressor(
            n_estimators=200, max_depth=8, random_state=42
        ),
        "GradientBoostingRegressor": GradientBoostingRegressor(
            n_estimators=200, max_depth=3, learning_rate=0.05, random_state=42
        ),
        "XGBRegressor": XGBRegressor(
            n_estimators=200,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.9,
            random_state=42,
        ),
    }


def train_and_persist(
    models_dir: Path | str | None = None,
    data_raw_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Run full training, GroupKFold benchmarking, nested conformal eval, and save bundle + metrics."""
    out_dir = Path(models_dir) if models_dir is not None else DEFAULT_MODELS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    df = load_unified_dataset(data_raw_dir=data_raw_dir)
    X = df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y = df["soh_pct"].to_numpy(dtype=float)
    groups = df["cell_id"].to_numpy()

    candidates = build_candidate_models()
    gkf = GroupKFold(n_splits=N_SPLITS)

    benchmarks: dict[str, dict[str, float | bool]] = {}
    for model_name, estimator in candidates.items():
        oof_pred = np.zeros_like(y, dtype=float)
        for tr_idx, te_idx in gkf.split(X, y, groups):
            est_fold = clone(estimator)
            est_fold.fit(X[tr_idx], y[tr_idx])
            oof_pred[te_idx] = est_fold.predict(X[te_idx])

        benchmarks[model_name] = {
            "mae": round(float(mean_absolute_error(y, oof_pred)), 4),
            "rmse": round(float(root_mean_squared_error(y, oof_pred)), 4),
            "r2": round(float(r2_score(y, oof_pred)), 4),
            "is_tree_model": model_name in TREE_MODEL_NAMES,
        }

    # Select best tree-based model by highest GroupKFold R2 so TreeSHAP runs natively.
    selected_name = max(TREE_MODEL_NAMES, key=lambda name: float(benchmarks[name]["r2"]))
    selected_r2 = float(benchmarks[selected_name]["r2"])
    if selected_r2 < 0.90:
        raise RuntimeError(
            f"Selected tree model '{selected_name}' GroupKFold R2={selected_r2:.4f} < 0.90"
        )
    selected_estimator = candidates[selected_name]

    # Nested GroupKFold unseen-cell conformal evaluation using MAPIE 1.6.0 CrossConformalRegressor.
    oof_lo = np.zeros_like(y, dtype=float)
    oof_hi = np.zeros_like(y, dtype=float)
    for tr_idx, te_idx in gkf.split(X, y, groups):
        nested_ccr = CrossConformalRegressor(
            estimator=clone(selected_estimator),
            confidence_level=CONFIDENCE_LEVEL,
            cv=GroupKFold(n_splits=N_SPLITS),
        )
        nested_ccr.fit_conformalize(X[tr_idx], y[tr_idx], groups=groups[tr_idx])
        _, y_pis = nested_ccr.predict_interval(X[te_idx])
        oof_lo[te_idx] = np.clip(y_pis[:, 0, 0], 0.0, 100.0)
        oof_hi[te_idx] = np.clip(y_pis[:, 1, 0], 0.0, 100.0)

    empirical_coverage = float(np.mean((y >= oof_lo) & (y <= oof_hi)))
    mean_interval_width = float(np.mean(oof_hi - oof_lo))

    # Fit full-dataset CrossConformalRegressor & full-dataset point/TreeSHAP model.
    full_ccr = CrossConformalRegressor(
        estimator=clone(selected_estimator),
        confidence_level=CONFIDENCE_LEVEL,
        cv=GroupKFold(n_splits=N_SPLITS),
    )
    full_ccr.fit_conformalize(X, y, groups=groups)

    fitted_model = clone(selected_estimator)
    fitted_model.fit(X, y)

    trained_at_utc = datetime.now(timezone.utc).isoformat()
    source_counts = {
        str(k): int(v) for k, v in df["dataset_source"].value_counts().to_dict().items()
    }
    dataset_stats: dict[str, Any] = {
        "total_rows": int(len(df)),
        "n_cells": int(df["cell_id"].nunique()),
        "sources": source_counts,
        "soh_min_pct": round(float(np.min(y)), 2),
        "soh_max_pct": round(float(np.max(y)), 2),
        "feature_ranges": {
            col: {
                "min": round(float(df[col].min()), 4),
                "max": round(float(df[col].max()), 4),
            }
            for col in FEATURE_COLUMNS
        },
    }

    bundle: dict[str, Any] = {
        "model": fitted_model,
        "model_name": selected_name,
        "conformal": full_ccr,
        "feature_columns": list(FEATURE_COLUMNS),
        "confidence_level": CONFIDENCE_LEVEL,
        "dataset_stats": dataset_stats,
        "trained_at_utc": trained_at_utc,
    }
    bundle_path = out_dir / BUNDLE_FILENAME
    joblib.dump(bundle, bundle_path, compress=3)

    metrics: dict[str, Any] = {
        "selected_model": selected_name,
        "selection_criterion": (
            "Highest GroupKFold R2 among tree-based models "
            "(RandomForestRegressor, GradientBoostingRegressor, XGBRegressor)"
        ),
        "cv_strategy": f"GroupKFold(n_splits={N_SPLITS}, group_by='cell_id')",
        "confidence_level": CONFIDENCE_LEVEL,
        "dataset": dataset_stats,
        "benchmarks": benchmarks,
        "conformal_evaluation": {
            "confidence_level": CONFIDENCE_LEVEL,
            "empirical_coverage": round(empirical_coverage, 4),
            "mean_interval_width": round(mean_interval_width, 4),
            "n_outer_splits": N_SPLITS,
        },
        "trained_at_utc": trained_at_utc,
    }
    metrics_path = out_dir / METRICS_FILENAME
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    return metrics


def main() -> None:
    metrics = train_and_persist()
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
