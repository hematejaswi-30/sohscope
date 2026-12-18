"""Milestone 1 verification tests for SoHScope ML core, dataset ingestion, training, and inference."""

from __future__ import annotations

import json
import math
from pathlib import Path

import joblib
import pytest

from sohscope.ml.datasets import load_nasa_pcoe, load_oxford, load_unified_dataset
from sohscope.ml.features import FEATURE_COLUMNS, FEATURE_METADATA
from sohscope.ml.inference import (
    _classify_uncertainty_posture,
    ensure_bundle_loaded,
    is_bundle_loaded,
    predict_soh,
    reload_bundle,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "models"


def test_dataset_ingestion_counts_and_hygiene() -> None:
    nasa_df = load_nasa_pcoe()
    oxford_df = load_oxford()
    unified_df = load_unified_dataset()

    assert len(nasa_df) == 468
    assert nasa_df["cell_id"].nunique() == 3
    assert set(nasa_df["cell_id"].unique()) == {"NASA_B0005", "NASA_B0006", "NASA_B0018"}

    assert len(oxford_df) == 518
    assert oxford_df["cell_id"].nunique() == 8
    assert (oxford_df["temp_mean_c"] >= 10.0).all()

    assert len(unified_df) == 986
    assert unified_df["cell_id"].nunique() == 11
    assert list(unified_df.columns) == ["cell_id", "dataset_source", *FEATURE_COLUMNS, "soh_pct"]
    assert int(unified_df.isna().sum().sum()) == 0
    assert unified_df["soh_pct"].between(0.0, 100.0).all()


def test_canonical_feature_contract_and_metadata() -> None:
    expected_features = [
        "cycle_progress",
        "discharge_duration_min",
        "voltage_mean_v",
        "voltage_std_v",
        "temp_mean_c",
        "temp_peak_c",
        "delta_temp_c",
        "voltage_slope",
    ]
    assert FEATURE_COLUMNS == expected_features

    required_keys = {
        "pro_label",
        "pro_explanation_pos",
        "pro_explanation_neg",
        "buyer_label",
        "buyer_explanation_pos",
        "buyer_explanation_neg",
    }
    assert set(FEATURE_METADATA.keys()) == set(FEATURE_COLUMNS)
    for col, meta in FEATURE_METADATA.items():
        assert required_keys.issubset(meta.keys()), f"Missing metadata keys for {col}"
        for k in required_keys:
            assert isinstance(meta[k], str) and len(meta[k].strip()) > 0


def test_trained_artifacts_and_metrics() -> None:
    bundle_path = MODELS_DIR / "soh_bundle.joblib"
    metrics_path = MODELS_DIR / "metrics.json"
    assert bundle_path.exists()
    assert metrics_path.exists()

    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    benchmarks = metrics["benchmarks"]
    assert set(benchmarks.keys()) == {
        "Ridge",
        "RandomForestRegressor",
        "GradientBoostingRegressor",
        "XGBRegressor",
    }
    selected = metrics["selected_model"]
    assert selected in {"RandomForestRegressor", "GradientBoostingRegressor", "XGBRegressor"}
    assert benchmarks[selected]["r2"] >= 0.90
    assert benchmarks[selected]["mae"] <= 2.5

    conformal_eval = metrics["conformal_evaluation"]
    assert conformal_eval["confidence_level"] == pytest.approx(0.90)
    assert 0.80 <= conformal_eval["empirical_coverage"] <= 1.0
    assert conformal_eval["mean_interval_width"] > 0.0

    bundle = joblib.load(bundle_path)
    assert "explainer" not in bundle
    assert bundle["feature_columns"] == FEATURE_COLUMNS
    assert bundle["confidence_level"] == pytest.approx(0.90)


def test_inference_pro_and_buyer_modes_and_invariants() -> None:
    bundle = reload_bundle()
    assert is_bundle_loaded()
    assert ensure_bundle_loaded() is bundle

    healthy_row = {
        "cycle_progress": 0.12,
        "discharge_duration_min": 57.0,
        "voltage_mean_v": 3.72,
        "voltage_std_v": 0.24,
        "temp_mean_c": 39.2,
        "temp_peak_c": 40.1,
        "delta_temp_c": 1.6,
        "voltage_slope": -0.32,
    }
    aged_row = {
        "cycle_progress": 0.92,
        "discharge_duration_min": 38.5,
        "voltage_mean_v": 3.48,
        "voltage_std_v": 0.23,
        "temp_mean_c": 33.5,
        "temp_peak_c": 41.2,
        "delta_temp_c": 14.5,
        "voltage_slope": -0.68,
    }

    expected_keys = {
        "soh_estimate",
        "soh_lower",
        "soh_upper",
        "interval_width",
        "confidence_level",
        "uncertainty_posture",
        "shap_attributions",
    }

    for row in (healthy_row, aged_row):
        pro_res = predict_soh(row, mode="pro", proxy_margin_pct=0.0)
        buyer_res = predict_soh(row, mode="buyer", proxy_margin_pct=2.0)

        assert set(pro_res.keys()) == expected_keys
        assert set(buyer_res.keys()) == expected_keys

        for res in (pro_res, buyer_res):
            assert 0.0 <= res["soh_lower"] <= res["soh_estimate"] <= res["soh_upper"] <= 100.0
            assert res["interval_width"] == pytest.approx(
                round(res["soh_upper"] - res["soh_lower"], 2)
            )
            assert res["confidence_level"] == pytest.approx(0.90)
            assert res["uncertainty_posture"] in {"Low", "Moderate", "High"}

            attrs = res["shap_attributions"]
            assert len(attrs) == 8
            assert {a["feature"] for a in attrs} == set(FEATURE_COLUMNS)
            abs_vals = [abs(a["shap_value"]) for a in attrs]
            assert abs_vals == sorted(abs_vals, reverse=True)
            for a in attrs:
                expected_dir = "positive" if a["shap_value"] >= 0.0 else "negative"
                assert a["direction"] == expected_dir
                assert isinstance(a["display_label"], str) and len(a["display_label"]) > 0
                assert isinstance(a["explanation"], str) and len(a["explanation"]) > 0

        assert buyer_res["soh_estimate"] == pytest.approx(pro_res["soh_estimate"])
        assert buyer_res["interval_width"] >= pro_res["interval_width"]
        assert pro_res["shap_attributions"][0]["display_label"] in {
            meta["pro_label"] for meta in FEATURE_METADATA.values()
        }
        assert buyer_res["shap_attributions"][0]["display_label"] in {
            meta["buyer_label"] for meta in FEATURE_METADATA.values()
        }

    assert healthy_row != aged_row
    healthy_est = predict_soh(healthy_row, mode="pro")["soh_estimate"]
    aged_est = predict_soh(aged_row, mode="pro")["soh_estimate"]
    assert healthy_est > aged_est


def test_uncertainty_posture_thresholds_and_validation() -> None:
    assert _classify_uncertainty_posture(10.5) == "Low"
    assert _classify_uncertainty_posture(10.51) == "Moderate"
    assert _classify_uncertainty_posture(14.0) == "Moderate"
    assert _classify_uncertainty_posture(14.01) == "High"

    valid_row = {col: 1.0 for col in FEATURE_COLUMNS}
    with pytest.raises(ValueError, match="Missing required feature"):
        predict_soh({k: v for k, v in valid_row.items() if k != "voltage_slope"})

    bad_nan = dict(valid_row)
    bad_nan["voltage_mean_v"] = math.nan
    with pytest.raises(ValueError, match="finite"):
        predict_soh(bad_nan)

    with pytest.raises(ValueError, match="Unsupported mode"):
        predict_soh(valid_row, mode="invalid")  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="proxy_margin_pct"):
        predict_soh(valid_row, proxy_margin_pct=-0.5)
