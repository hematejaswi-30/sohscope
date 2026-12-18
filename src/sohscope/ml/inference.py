"""Lazy-loaded SoH inference with MAPIE conformal intervals and TreeSHAP attributions."""

from __future__ import annotations

import math
import threading
from pathlib import Path
from typing import Any, Literal

import joblib
import numpy as np
import shap

from sohscope.ml.features import FEATURE_COLUMNS, FEATURE_METADATA

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_BUNDLE_PATH = PROJECT_ROOT / "models" / "soh_bundle.joblib"

_LOCK = threading.RLock()
_BUNDLE_STATE: dict[str, Any] | None = None
_EXPLAINER: shap.TreeExplainer | None = None
_LOADED_BUNDLE_PATH: Path | None = None


def is_bundle_loaded() -> bool:
    """Return True if the model bundle and TreeExplainer are currently cached in memory."""
    with _LOCK:
        return _BUNDLE_STATE is not None and _EXPLAINER is not None


def _load_bundle_into_cache(bundle_path: Path | str | None = None) -> dict[str, Any]:
    global _BUNDLE_STATE, _EXPLAINER, _LOADED_BUNDLE_PATH
    resolved_path = Path(bundle_path) if bundle_path is not None else DEFAULT_BUNDLE_PATH
    if not resolved_path.exists():
        raise FileNotFoundError(
            f"Trained SoH bundle not found at {resolved_path}. "
            "Run `python -m sohscope.ml.train` first."
        )
    bundle = joblib.load(resolved_path)
    explainer = shap.TreeExplainer(bundle["model"])
    _BUNDLE_STATE = bundle
    _EXPLAINER = explainer
    _LOADED_BUNDLE_PATH = resolved_path
    return bundle


def ensure_bundle_loaded(bundle_path: Path | str | None = None) -> dict[str, Any]:
    """Ensure the model bundle and TreeExplainer are loaded; return cached bundle."""
    with _LOCK:
        target_path = Path(bundle_path) if bundle_path is not None else DEFAULT_BUNDLE_PATH
        if (
            _BUNDLE_STATE is not None
            and _EXPLAINER is not None
            and (bundle_path is None or _LOADED_BUNDLE_PATH == target_path)
        ):
            return _BUNDLE_STATE
        return _load_bundle_into_cache(target_path)


def reload_bundle(bundle_path: Path | str | None = None) -> dict[str, Any]:
    """Force reload of the model bundle and TreeExplainer from disk."""
    with _LOCK:
        return _load_bundle_into_cache(bundle_path)


def _classify_uncertainty_posture(interval_width: float) -> Literal["Low", "Moderate", "High"]:
    if interval_width <= 10.5:
        return "Low"
    if interval_width <= 14.0:
        return "Moderate"
    return "High"


def predict_soh(
    feature_row: dict[str, float],
    mode: Literal["buyer", "pro"] = "pro",
    proxy_margin_pct: float = 0.0,
    bundle_path: Path | str | None = None,
) -> dict[str, Any]:
    """Predict State of Health (%), MAPIE conformal interval, and sorted TreeSHAP attributions."""
    if mode not in ("buyer", "pro"):
        raise ValueError(f"Unsupported mode {mode!r}; expected 'buyer' or 'pro'.")

    margin = float(proxy_margin_pct)
    if not math.isfinite(margin) or margin < 0.0:
        raise ValueError(f"proxy_margin_pct must be finite and >= 0.0, got {proxy_margin_pct!r}.")

    ordered_values: list[float] = []
    for col in FEATURE_COLUMNS:
        if col not in feature_row:
            raise ValueError(f"Missing required feature {col!r} in feature_row.")
        val = float(feature_row[col])
        if not math.isfinite(val):
            raise ValueError(f"Feature {col!r} must be finite, got {feature_row[col]!r}.")
        ordered_values.append(val)

    with _LOCK:
        bundle = ensure_bundle_loaded(bundle_path=bundle_path)
        explainer = _EXPLAINER
        assert explainer is not None

    X = np.asarray([ordered_values], dtype=float)
    model = bundle["model"]
    conformal = bundle["conformal"]
    confidence_level = float(bundle.get("confidence_level", 0.90))

    raw_estimate = float(np.clip(model.predict(X)[0], 0.0, 100.0))
    _, y_pis = conformal.predict_interval(X)
    raw_lo = float(y_pis[0, 0, 0])
    raw_hi = float(y_pis[0, 1, 0])

    soh_estimate = round(raw_estimate, 2)
    soh_lower = round(min(soh_estimate, max(0.0, raw_lo - margin)), 2)
    soh_upper = round(max(soh_estimate, min(100.0, raw_hi + margin)), 2)
    # Re-clamp defensively against floating-point edge rounding.
    soh_lower = max(0.0, min(soh_estimate, soh_lower))
    soh_upper = min(100.0, max(soh_estimate, soh_upper))

    interval_width = round(soh_upper - soh_lower, 2)
    uncertainty_posture = _classify_uncertainty_posture(interval_width)

    raw_shap = np.asarray(explainer.shap_values(X), dtype=float).reshape(-1)
    attributions: list[tuple[float, float, dict[str, Any]]] = []
    for col, raw_val in zip(FEATURE_COLUMNS, raw_shap, strict=True):
        rounded_val = round(float(raw_val), 2)
        if rounded_val == 0.0:
            rounded_val = 0.0
        direction: Literal["positive", "negative"] = "positive" if rounded_val >= 0.0 else "negative"
        meta = FEATURE_METADATA[col]
        display_label = meta[f"{mode}_label"]
        explanation = meta[f"{mode}_explanation_pos"] if direction == "positive" else meta[f"{mode}_explanation_neg"]
        attributions.append(
            (
                abs(rounded_val),
                abs(float(raw_val)),
                {
                    "feature": col,
                    "display_label": display_label,
                    "shap_value": rounded_val,
                    "direction": direction,
                    "explanation": explanation,
                },
            )
        )

    attributions.sort(key=lambda item: (item[0], item[1]), reverse=True)
    shap_attributions = [item[2] for item in attributions]

    return {
        "soh_estimate": soh_estimate,
        "soh_lower": soh_lower,
        "soh_upper": soh_upper,
        "interval_width": interval_width,
        "confidence_level": confidence_level,
        "uncertainty_posture": uncertainty_posture,
        "shap_attributions": shap_attributions,
    }
