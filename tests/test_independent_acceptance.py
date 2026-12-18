"""Independent Black-Box Acceptance & Regression Test Suite for SoHScope.

Covers normal runs, boundary edge cases, and malformed/adversarial inputs across:
1. ML Core (datasets, features, trained artifacts, inference bounds & SHAP)
2. Domain Engine (15-EV INR/USD catalog, V2C mapper, Pro CSV validator/security,
   Dashboard Lie Detector physics, 36-month warranty cliff & What-If simulator,
   INR/USD valuation, and Battery Passport determinism)
3. Direct FastAPI route-handler & schema black-box verification (sandbox-safe,
   no loopback socketpair/uvicorn binding required)
4. Live Node.js DOM execution of `frontend/app.js` bridged over stdio to the
   real Python `sohscope` FastAPI route handlers (Buyer INR/USD presets,
   What-If simulator, Pro CSV upload + 4xx error card, Negotiation Brief copy,
   Print Passport, and Chart.js fallback + `.destroy()` lifecycle).
"""

from __future__ import annotations

import io
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from sohscope.api.app import create_app
from sohscope.api.schemas import BuyerEvaluateRequest, ProFormParams
from sohscope.domain.catalog import (
    CLIMATES,
    DEMO_PRESETS,
    DRIVING_MIXES,
    EV_CATALOG,
    get_climate,
    get_driving_mix,
    get_ev_model,
)
from sohscope.domain.mapper import compute_proxy_margin_pct, map_buyer_to_features
from sohscope.domain.physics import compute_range_analysis, compute_warranty_forecast
from sohscope.domain.pro_csv import (
    COLUMN_BOUNDS,
    MAX_PRO_CSV_BYTES,
    MAX_PRO_CSV_ROWS,
    MIN_PRO_CSV_ROWS,
    REQUIRED_PRO_COLUMNS,
    ProCSVValidationError,
    parse_and_validate_pro_csv,
)
from sohscope.domain.valuation import (
    compute_battery_passport,
    compute_health_grade,
    compute_valuation,
)
from sohscope.ml.datasets import load_nasa_pcoe, load_oxford, load_unified_dataset
from sohscope.ml.features import FEATURE_BOUNDS, FEATURE_COLUMNS
from sohscope.ml.inference import predict_soh

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "models"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
SAMPLE_CSV_PATH = PROJECT_ROOT / "data" / "samples" / "sample_pro_telemetry.csv"

REQUIRED_DOM_IDS = [
    "hero-confidence-gauge",
    "mode-switcher",
    "tab-buyer-mode",
    "tab-pro-mode",
    "demo-presets-bar",
    "dashboard-lie-detector",
    "chart-lie-detector",
    "lie-detector-callout",
    "shap-forensics",
    "chart-shap-drivers",
    "shap-narrative-list",
    "warranty-cliff-section",
    "chart-warranty-forecast",
    "cliff-status-badge",
    "habit-simulator-controls",
    "resale-valuation-card",
    "btn-copy-negotiation",
    "copy-toast",
    "battery-passport-card",
    "btn-print-passport",
    "pro-mode-panel",
    "btn-download-sample-csv",
    "pro-schema-guide",
    "chart-pro-telemetry",
    "pro-upload-error",
]


def _build_csv_bytes(
    rows: int,
    *,
    cycle_start: int = 100,
    cycle_step: int = 10,
    extra_cols: dict[str, str] | None = None,
) -> bytes:
    headers = list(REQUIRED_PRO_COLUMNS) + (list(extra_cols.keys()) if extra_cols else [])
    lines = [",".join(headers)]
    for i in range(rows):
        cyc = cycle_start + i * cycle_step
        base_vals = [
            str(cyc),
            f"{58.0 - (i % 20) * 0.2:.2f}",
            f"{3.72 - (i % 15) * 0.005:.3f}",
            "0.238",
            "38.5",
            "40.2",
            "2.1",
            "-0.34",
        ]
        if extra_cols:
            base_vals.extend(extra_cols.values())
        lines.append(",".join(base_vals))
    return ("\n".join(lines) + "\n").encode("utf-8")


def _get_endpoint(app_obj: Any, path: str, method: str) -> Any:
    for route in app_obj.routes:
        if getattr(route, "path", None) == path and method in getattr(route, "methods", set()):
            return route.endpoint
    raise AssertionError(f"Route {method} {path} not found on FastAPI app")


class _InMemoryUploadFile:
    """Socket-free UploadFile-compatible object for direct FastAPI handler calls."""

    def __init__(self, content: bytes, filename: str, content_type: str = "text/csv") -> None:
        self._buf = io.BytesIO(content)
        self.filename = filename
        self.content_type = content_type

    async def read(self, size: int = -1) -> bytes:
        return self._buf.read(size)


def _make_upload_file(content: bytes, filename: str, content_type: str = "text/csv") -> Any:
    return _InMemoryUploadFile(content=content, filename=filename, content_type=content_type)


def _run_coro_no_loop(coro: Any) -> Any:
    """Drive a non-blocking coroutine to completion without creating an asyncio event loop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as stop:
        return stop.value


def _call_evaluate_pro(endpoint: Any, file_obj: Any, **overrides: Any) -> Any:
    kwargs: dict[str, Any] = {
        "ev_model_id": "mg_zs_ev",
        "city_climate": "moderate",
        "driving_mix": "mixed",
        "fast_charging_pct": "30.0",
        "age_years": "3.0",
        "odometer_km": "45000.0",
        "seller_asking_price": None,
        "simulated_fast_charging_pct": None,
    }
    kwargs.update(overrides)
    return _run_coro_no_loop(endpoint(file=file_obj, **kwargs))


# ---------------------------------------------------------------------------
# 1. Software-Only Constraint, Datasets & ML Artifacts
# ---------------------------------------------------------------------------


def test_software_only_and_grounded_datasets_present() -> None:
    req_text = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    for hw_token in ("pyserial", "python-can", "obd", "bleak", "pyusb"):
        assert hw_token not in req_text

    for rel in (
        "data/raw/nasa_pcoe/B0005.mat",
        "data/raw/nasa_pcoe/B0006.mat",
        "data/raw/nasa_pcoe/B0018.mat",
        "data/raw/oxford/Oxford_Battery_Summary_Features_Test=C1dc.csv",
    ):
        assert (PROJECT_ROOT / rel).is_file(), f"Missing dataset file: {rel}"

    nasa = load_nasa_pcoe()
    oxford = load_oxford()
    unified = load_unified_dataset()
    assert len(nasa) == 468
    assert len(oxford) == 518
    assert (oxford["temp_mean_c"] >= 10.0).all()
    assert len(unified) == 986
    assert unified["cell_id"].nunique() == 11


def test_ml_artifacts_metrics_and_inference_edge_cases() -> None:
    metrics = json.loads((MODELS_DIR / "metrics.json").read_text(encoding="utf-8"))
    selected = metrics["selected_model"]
    assert metrics["cv_strategy"].startswith("GroupKFold")
    assert metrics["benchmarks"][selected]["r2"] >= 0.90
    assert metrics["conformal_evaluation"]["confidence_level"] == pytest.approx(0.90)
    assert metrics["conformal_evaluation"]["empirical_coverage"] >= 0.80

    bundle = joblib.load(MODELS_DIR / "soh_bundle.joblib")
    assert bundle["confidence_level"] == pytest.approx(0.90)
    assert bundle["feature_columns"] == FEATURE_COLUMNS
    assert "explainer" not in bundle

    # Boundary min and max feature rows within FEATURE_BOUNDS
    min_row = {col: lo for col, (lo, _) in FEATURE_BOUNDS.items()}
    max_row = {col: hi for col, (_, hi) in FEATURE_BOUNDS.items()}
    typical_row = {
        "cycle_progress": 0.45,
        "discharge_duration_min": 51.0,
        "voltage_mean_v": 3.65,
        "voltage_std_v": 0.23,
        "temp_mean_c": 37.0,
        "temp_peak_c": 40.0,
        "delta_temp_c": 4.2,
        "voltage_slope": -0.40,
    }

    for row in (min_row, max_row, typical_row):
        pro_res = predict_soh(row, mode="pro", proxy_margin_pct=0.0)
        buyer_res = predict_soh(row, mode="buyer", proxy_margin_pct=2.0)
        for res in (pro_res, buyer_res):
            assert 0.0 <= res["soh_lower"] <= res["soh_estimate"] <= res["soh_upper"] <= 100.0
            assert res["interval_width"] == pytest.approx(round(res["soh_upper"] - res["soh_lower"], 2))
            assert res["uncertainty_posture"] in {"Low", "Moderate", "High"}
            assert len(res["shap_attributions"]) == 8
            assert all(a["explanation"] for a in res["shap_attributions"])

        # Buyer Mode with positive proxy margin must never be narrower than Pro Mode
        assert buyer_res["interval_width"] >= pro_res["interval_width"]

    # Bad inputs to predict_soh
    for bad_val in (math.nan, math.inf, -math.inf):
        bad = dict(typical_row)
        bad["temp_mean_c"] = bad_val
        with pytest.raises(ValueError, match="finite"):
            predict_soh(bad)

    with pytest.raises(ValueError, match="proxy_margin_pct"):
        predict_soh(typical_row, proxy_margin_pct=math.nan)


# ---------------------------------------------------------------------------
# 2. Buyer Mode (INR & USD), Pro Mode CSV & Domain Physics/Valuation/Passport
# ---------------------------------------------------------------------------


def test_all_15_evs_climates_and_driving_mixes_buyer_pipeline() -> None:
    for ev in EV_CATALOG.values():
        climate = get_climate("hot_humid" if ev.market == "IN" else "cold_winter")
        driving = get_driving_mix("mixed")
        feats = map_buyer_to_features(
            ev=ev,
            age_years=3.0,
            odometer_km=50000.0,
            fast_charging_pct=40.0,
            climate=climate,
            driving=driving,
        )
        for col, (lo, hi) in FEATURE_BOUNDS.items():
            assert lo <= feats[col] <= hi

        margin = compute_proxy_margin_pct(ev, age_years=3.0, odometer_km=50000.0)
        pred = predict_soh(feats, mode="buyer", proxy_margin_pct=margin)
        ra = compute_range_analysis(ev, soh_estimate=pred["soh_estimate"], climate=climate)
        assert len({ra["summer_range_km"], ra["winter_range_km"], ra["city_range_km"], ra["highway_range_km"]}) >= 3
        assert ra["city_range_km"] > ra["highway_range_km"]

        fc = compute_warranty_forecast(
            ev=ev,
            soh_estimate=pred["soh_estimate"],
            soh_lower=pred["soh_lower"],
            soh_upper=pred["soh_upper"],
            fast_charging_pct=40.0,
            climate=climate,
            driving=driving,
        )
        assert len(fc["points"]) == 37
        assert fc["points"][0]["soh_projected"] == pytest.approx(pred["soh_estimate"])

        val = compute_valuation(
            ev=ev,
            age_years=3.0,
            odometer_km=50000.0,
            soh_estimate=pred["soh_estimate"],
            soh_lower=pred["soh_lower"],
            soh_upper=pred["soh_upper"],
            cliff_crossed=fc["cliff_crossed"],
            cliff_month=fc["cliff_month"],
        )
        assert val["currency"] == ("INR" if ev.market == "IN" else "USD")
        assert val["currency_symbol"] == ("₹" if ev.market == "IN" else "$")
        assert val["fair_resale_value"] >= round(0.30 * ev.baseline_used_price, 2)


def test_pro_csv_boundary_3_rows_5000_rows_2mb_and_bad_inputs() -> None:
    # Exact minimum (3 rows) and maximum (5000 rows)
    csv_3 = _build_csv_bytes(MIN_PRO_CSV_ROWS, cycle_start=1, cycle_step=1)
    p3 = parse_and_validate_pro_csv(csv_3, filename="min_3.csv")
    assert p3.pro_telemetry["row_count"] == 3
    assert p3.cycle_scale == 168.0

    csv_5000 = _build_csv_bytes(MAX_PRO_CSV_ROWS, cycle_start=1, cycle_step=1)
    assert len(csv_5000) < MAX_PRO_CSV_BYTES
    p5000 = parse_and_validate_pro_csv(csv_5000, filename="max_5000.csv")
    assert p5000.pro_telemetry["row_count"] == 5000
    assert p5000.cycle_scale == 8000.0

    # Exact negative float accepted in voltage_slope (-2.50 boundary) and equal temp_peak_c == temp_mean_c
    boundary_csv = (
        "cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
        "temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
        "1,15.0,2.80,0.02,5.0,5.0,0.0,-2.50\n"
        "1,50.0,3.50,0.30,35.0,35.0,15.0,-0.42\n"
        "10000,90.0,4.25,0.60,65.0,75.0,35.0,0.05\n"
    ).encode("utf-8")
    p_bound = parse_and_validate_pro_csv(boundary_csv, filename="bounds.CSV")
    assert p_bound.pro_telemetry["row_count"] == 3
    assert p_bound.feature_row["cycle_progress"] == pytest.approx(1.25)

    # Bad row counts (5001 rows), jagged rows, out-of-bounds per column, Inf, non-int cycle_index, formula prefixes
    bad_cases: list[tuple[bytes, str]] = [
        (_build_csv_bytes(MAX_PRO_CSV_ROWS + 1, cycle_start=1, cycle_step=1), "5001.csv"),
        (b"   \n  \r\n", "whitespace.csv"),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
            b"1,55,3.7,0.23,35,38,2,-0.3\n"
            b"2,54,3.69,0.23,35,38,2\n"
            b"3,53,3.68,0.23,36,39,2,-0.34\n",
            "jagged.csv",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
            b"1.5,55,3.7,0.23,35,38,2,-0.3\n"
            b"2,54,3.69,0.23,35,38,2,-0.32\n"
            b"3,53,3.68,0.23,36,39,2,-0.34\n",
            "float_cycle.csv",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
            b"1,55,3.7,0.23,35,38,2,-0.3\n"
            b"2,54,inf,0.23,35,38,2,-0.32\n"
            b"3,53,3.68,0.23,36,39,2,-0.34\n",
            "inf.csv",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
            b"0,55,3.7,0.23,35,38,2,-0.3\n"
            b"2,54,3.69,0.23,35,38,2,-0.32\n"
            b"3,53,3.68,0.23,36,39,2,-0.34\n",
            "zero_cycle.csv",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
            b"1,55,3.7,0.23,35,38,2,-0.3\n"
            b"2,54,3.69,0.23,35,38,2,-0.32\n"
            b"10001,53,3.68,0.23,36,39,2,-0.34\n",
            "over_max_cycle.csv",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope,note\n"
            b"1,55,3.7,0.23,35,38,2,-0.3,@SUM(1+1)\n"
            b"2,54,3.69,0.23,35,38,2,-0.32,ok\n"
            b"3,53,3.68,0.23,36,39,2,-0.34,ok\n",
            "at_formula.csv",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope,note\n"
            b"1,55,3.7,0.23,35,38,2,-0.3,+cmd\n"
            b"2,54,3.69,0.23,35,38,2,-0.32,ok\n"
            b"3,53,3.68,0.23,36,39,2,-0.34,ok\n",
            "plus_formula.csv",
        ),
    ]
    for payload, fname in bad_cases:
        with pytest.raises(ProCSVValidationError) as exc_info:
            parse_and_validate_pro_csv(payload, filename=fname)
        assert exc_info.value.status_code in (400, 422)

    # Every physical bound violation rejected with 422
    for col, (lo, hi) in COLUMN_BOUNDS.items():
        if col == "cycle_index":
            continue
        for bad_val in (lo - 0.1, hi + 0.1):
            row = {
                "cycle_index": "10",
                "discharge_duration_min": "55.0",
                "voltage_mean_v": "3.70",
                "voltage_std_v": "0.24",
                "temp_mean_c": "35.0",
                "temp_peak_c": "38.0",
                "delta_temp_c": "2.0",
                "voltage_slope": "-0.3",
            }
            row[col] = f"{bad_val:.4f}"
            if col == "temp_mean_c" and bad_val > 38.0:
                row["temp_peak_c"] = f"{bad_val + 1.0:.4f}"
            header_line = ",".join(REQUIRED_PRO_COLUMNS)
            good_line = "1,55.0,3.70,0.24,35.0,38.0,2.0,-0.3"
            bad_line = ",".join(row[c] for c in REQUIRED_PRO_COLUMNS)
            tail_line = "20,54.0,3.69,0.24,35.0,38.0,2.0,-0.31"
            csv_bytes = f"{header_line}\n{good_line}\n{bad_line}\n{tail_line}\n".encode("utf-8")
            with pytest.raises(ProCSVValidationError) as exc_info:
                parse_and_validate_pro_csv(csv_bytes, filename=f"oob_{col}.csv")
            assert exc_info.value.status_code == 422


def test_pydantic_request_schemas_reject_invalid_and_nan_inputs() -> None:
    valid_buyer = {
        "ev_model_id": "tata_nexon_ev_lr",
        "age_years": 3.5,
        "odometer_km": 58000.0,
        "fast_charging_pct": 65.0,
        "city_climate": "hot_humid",
        "driving_mix": "highway_heavy",
    }
    assert BuyerEvaluateRequest(**valid_buyer).ev_model_id == "tata_nexon_ev_lr"

    for bad_patch in (
        {"ev_model_id": ""},
        {"ev_model_id": "does_not_exist"},
        {"age_years": 0.09},
        {"age_years": 15.1},
        {"age_years": math.nan},
        {"odometer_km": 99.0},
        {"odometer_km": 500001.0},
        {"fast_charging_pct": -0.1},
        {"fast_charging_pct": 100.1},
        {"city_climate": "desert"},
        {"driving_mix": "drag_strip"},
        {"seller_asking_price": 0.0},
        {"seller_asking_price": -500.0},
        {"simulated_fast_charging_pct": -1.0},
        {"simulated_fast_charging_pct": 105.0},
        {"extra_param": "injected"},
    ):
        with pytest.raises(ValidationError):
            BuyerEvaluateRequest(**{**valid_buyer, **bad_patch})

    for bad_pro in (
        {"ev_model_id": "bad_ev"},
        {"city_climate": "tundra"},
        {"driving_mix": "rally"},
        {"fast_charging_pct": 101.0},
        {"age_years": 0.05},
        {"odometer_km": 50.0},
        {"seller_asking_price": 0.0},
        {"simulated_fast_charging_pct": -2.0},
        {"unknown": 1},
    ):
        with pytest.raises(ValidationError):
            ProFormParams(**bad_pro)


# ---------------------------------------------------------------------------
# 3. Direct FastAPI Route-Handler Black-Box Verification (No Loopback Socket)
# ---------------------------------------------------------------------------


def test_fastapi_routes_and_handlers_buyer_pro_and_errors() -> None:
    app_obj = create_app()

    serve_index = _get_endpoint(app_obj, "/", "GET")
    health_check = _get_endpoint(app_obj, "/health", "GET")
    get_catalog = _get_endpoint(app_obj, "/api/v1/catalog", "GET")
    download_sample_csv = _get_endpoint(app_obj, "/api/v1/pro/sample-csv", "GET")
    evaluate_buyer = _get_endpoint(app_obj, "/api/v1/evaluate/buyer", "POST")
    evaluate_pro = _get_endpoint(app_obj, "/api/v1/evaluate/pro", "POST")

    # Verify /static mount exists
    assert any(getattr(r, "path", None) == "/static" for r in app_obj.routes)

    index_resp = serve_index()
    assert Path(index_resp.path).resolve() == (FRONTEND_DIR / "index.html").resolve()

    health = health_check()
    assert health.ok is True
    assert health.model_loaded is True
    assert health.version == "1.0.0"

    catalog = get_catalog()
    assert len(catalog.models) == 15
    assert len(catalog.climates) == 5
    assert len(catalog.driving_mixes) == 3
    assert len(catalog.presets) >= 3
    assert len(catalog.pro_csv_schema["required_columns"]) == 8

    sample_resp = download_sample_csv()
    assert "text/csv" in sample_resp.media_type
    assert "sample_pro_telemetry.csv" in sample_resp.headers.get("Content-Disposition", "")

    # Buyer Mode INR & USD presets + What-If positive/negative habit deltas
    for preset in DEMO_PRESETS:
        req = BuyerEvaluateRequest(
            ev_model_id=preset.ev_model_id,
            age_years=preset.age_years,
            odometer_km=preset.odometer_km,
            fast_charging_pct=preset.fast_charging_pct,
            city_climate=preset.city_climate,
            driving_mix=preset.driving_mix,
            seller_asking_price=preset.seller_asking_price,
            simulated_fast_charging_pct=15.0 if preset.fast_charging_pct > 20 else 80.0,
        )
        res = evaluate_buyer(req)
        assert res.mode == "buyer"
        assert 0.0 <= res.soh_lower <= res.soh_estimate <= res.soh_upper <= 100.0
        assert res.pro_telemetry is None
        assert res.simulated_forecast is not None
        assert res.simulated_forecast.points[0] == res.forecast.points[0]
        assert res.valuation.currency == get_ev_model(preset.ev_model_id).currency
        assert res.passport.assessment_id.startswith("SOHSCOPE-")

    # Pro Mode valid upload (INR & USD) + telemetry digest passport uniqueness
    sample_bytes = SAMPLE_CSV_PATH.read_bytes()
    alt_bytes = _build_csv_bytes(6, cycle_start=100, cycle_step=50)

    res_pro_inr = _call_evaluate_pro(
        evaluate_pro,
        _make_upload_file(sample_bytes, "sample_pro_telemetry.csv"),
        ev_model_id="tata_nexon_ev_lr",
        city_climate="hot_humid",
        driving_mix="mixed",
        fast_charging_pct="45",
        age_years="3.0",
        odometer_km="45000",
        seller_asking_price="1200000",
        simulated_fast_charging_pct="15",
    )
    assert res_pro_inr.mode == "pro"
    assert res_pro_inr.valuation.currency == "INR"
    assert res_pro_inr.pro_telemetry is not None
    assert res_pro_inr.pro_telemetry.row_count == 12
    assert res_pro_inr.simulated_forecast is not None
    assert res_pro_inr.simulated_forecast.points[0] == res_pro_inr.forecast.points[0]

    res_pro_alt = _call_evaluate_pro(
        evaluate_pro,
        _make_upload_file(alt_bytes, "alt.csv"),
        ev_model_id="tata_nexon_ev_lr",
        city_climate="hot_humid",
        driving_mix="mixed",
        fast_charging_pct="45",
        age_years="3.0",
        odometer_km="45000",
        seller_asking_price="1200000",
        simulated_fast_charging_pct="15",
    )
    assert res_pro_alt.passport.assessment_id != res_pro_inr.passport.assessment_id

    # Pro Mode error handling -> HTTPException 400/422 (no unhandled 500s)
    for bad_bytes, fname in (
        (b"", "empty.csv"),
        (sample_bytes, "wrong.txt"),
        (b"\xff\xfe\x00", "bad_utf8.csv"),
        (b"cycle_index,voltage_mean_v\n1,3.7\n2,3.6\n3,3.5\n", "missing.csv"),
    ):
        with pytest.raises(HTTPException) as exc_info:
            _call_evaluate_pro(evaluate_pro, _make_upload_file(bad_bytes, fname))
        assert exc_info.value.status_code in (400, 422)
        assert exc_info.value.detail

    for bad_kwargs in (
        {"ev_model_id": "unknown_ev"},
        {"city_climate": "sahara"},
        {"driving_mix": "track"},
        {"fast_charging_pct": "not_float"},
        {"fast_charging_pct": "<script>alert(1)</script>"},
        {"age_years": "=CMD|'calc'!A0"},
        {"seller_asking_price": "@SUM(1+1)"},
        {"fast_charging_pct": "150"},
        {"age_years": "0.0"},
        {"odometer_km": "999999"},
        {"seller_asking_price": "-10"},
        {"simulated_fast_charging_pct": "120"},
    ):
        with pytest.raises(HTTPException) as exc_info:
            _call_evaluate_pro(
                evaluate_pro,
                _make_upload_file(sample_bytes, "sample_pro_telemetry.csv"),
                **bad_kwargs,
            )
        assert exc_info.value.status_code == 422
        assert exc_info.value.detail
        assert "<script>" not in exc_info.value.detail
        assert "=CMD" not in exc_info.value.detail

    # Verify HTTP security headers middleware is registered and applies SEC-03 headers
    assert len(app_obj.user_middleware) >= 1
    sec_dispatch = app_obj.user_middleware[0].kwargs["dispatch"]
    from fastapi import Response as FastAPIResponse

    async def _dummy_call_next(_req: Any) -> FastAPIResponse:
        return FastAPIResponse(content="ok")

    sec_resp = _run_coro_no_loop(sec_dispatch(object(), _dummy_call_next))
    assert sec_resp.headers["X-Content-Type-Options"] == "nosniff"
    assert sec_resp.headers["X-Frame-Options"] == "DENY"
    assert sec_resp.headers["Referrer-Policy"] == "no-referrer"


# ---------------------------------------------------------------------------
# 4. Node.js DOM Execution Test of `frontend/app.js` Bridged to Real Python Backend
# ---------------------------------------------------------------------------


def test_frontend_static_assets_and_node_dom_against_real_backend() -> None:
    html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    css = (FRONTEND_DIR / "styles.css").read_text(encoding="utf-8")
    js = (FRONTEND_DIR / "app.js").read_text(encoding="utf-8")

    for dom_id in REQUIRED_DOM_IDS:
        assert f'id="{dom_id}"' in html, f"Missing DOM ID #{dom_id}"
    assert "SOHSCOPE-" not in html and "SOHSCOPE-" not in js
    assert "innerHTML" not in js
    assert ".destroy()" in js
    assert 'typeof Chart === "undefined"' in js
    for css_rule in ("@media print", "@page", "#battery-passport-card", "display: none !important"):
        assert css_rule in css

    all_ids = sorted(set(re.findall(r'id="([^"]+)"', html)))
    sample_csv_text = SAMPLE_CSV_PATH.read_text(encoding="utf-8")

    # Stdio Python bridge script: invokes real FastAPI route handlers without opening TCP sockets
    python_bridge = r"""
import io
import json
import sys
from fastapi import HTTPException

from sohscope.api.app import create_app
from sohscope.api.schemas import BuyerEvaluateRequest

class MemUpload:
    def __init__(self, data, filename):
        self._buf = io.BytesIO(data)
        self.filename = filename
    async def read(self, size=-1):
        return self._buf.read(size)

def run_coro(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as stop:
        return stop.value

app_obj = create_app()
endpoints = {}
for r in app_obj.routes:
    path = getattr(r, "path", None)
    for m in getattr(r, "methods", set()):
        endpoints[(m, path)] = r.endpoint

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    req = json.loads(line)
    req_id = req["id"]
    method = req["method"]
    url = req["url"]
    try:
        if method == "GET" and url == "/api/v1/catalog":
            res = endpoints[("GET", "/api/v1/catalog")]()
            out = {"id": req_id, "status": 200, "body": res.model_dump()}
        elif method == "POST" and url == "/api/v1/evaluate/buyer":
            payload = BuyerEvaluateRequest(**req["json"])
            res = endpoints[("POST", "/api/v1/evaluate/buyer")](payload)
            out = {"id": req_id, "status": 200, "body": res.model_dump()}
        elif method == "POST" and url == "/api/v1/evaluate/pro":
            form = req["form"]
            up = MemUpload(form["file_text"].encode("utf-8"), form["filename"])
            kwargs = {
                "ev_model_id": "mg_zs_ev",
                "city_climate": "moderate",
                "driving_mix": "mixed",
                "fast_charging_pct": "30.0",
                "age_years": "3.0",
                "odometer_km": "45000.0",
                "seller_asking_price": None,
                "simulated_fast_charging_pct": None,
            }
            for k, v in form["fields"].items():
                if v is not None:
                    kwargs[k] = v
            res = run_coro(endpoints[("POST", "/api/v1/evaluate/pro")](file=up, **kwargs))
            out = {"id": req_id, "status": 200, "body": res.model_dump()}
        else:
            out = {"id": req_id, "status": 404, "body": {"detail": f"Unknown route {method} {url}"}}
    except HTTPException as exc:
        out = {"id": req_id, "status": exc.status_code, "body": {"detail": exc.detail}}
    except Exception as exc:
        out = {"id": req_id, "status": 422, "body": {"detail": str(exc)}}
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()
"""

    node_runner = r"""
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const readline = require("node:readline");

const PYTHON_EXE = process.env.SOHSCOPE_PYTHON;
const BRIDGE_CODE = process.env.SOHSCOPE_BRIDGE_CODE;
const APP_JS_PATH = process.env.SOHSCOPE_APP_JS;
const ALL_IDS = JSON.parse(process.env.SOHSCOPE_ALL_IDS);
const SAMPLE_CSV = process.env.SOHSCOPE_SAMPLE_CSV;

const pyProc = spawn(PYTHON_EXE, ["-c", BRIDGE_CODE], {
  stdio: ["pipe", "pipe", "pipe"],
});

let stderrBuf = "";
pyProc.stderr.on("data", (d) => { stderrBuf += d.toString(); });

const rl = readline.createInterface({ input: pyProc.stdout });
const pending = new Map();
let nextReqId = 1;
rl.on("line", (line) => {
  const msg = JSON.parse(line);
  const resolver = pending.get(msg.id);
  if (resolver) {
    pending.delete(msg.id);
    resolver(msg);
  }
});

function callPythonBridge(req) {
  return new Promise((resolve, reject) => {
    const id = nextReqId++;
    pending.set(id, resolve);
    pyProc.stdin.write(JSON.stringify({ id, ...req }) + "\n");
  });
}

class ClassList {
  constructor(initial = []) { this._set = new Set(initial); }
  add(...tokens) { for (const t of tokens) if (t) this._set.add(t); }
  remove(...tokens) { for (const t of tokens) this._set.delete(t); }
  toggle(token, force) {
    if (force === undefined) {
      if (this._set.has(token)) { this._set.delete(token); return false; }
      this._set.add(token); return true;
    }
    if (force) { this._set.add(token); return true; }
    this._set.delete(token); return false;
  }
  contains(token) { return this._set.has(token); }
  toString() { return Array.from(this._set).join(" "); }
}

class MockFile {
  constructor(parts, name, opts = {}) {
    this._text = parts.map((p) => String(p)).join("");
    this.name = name;
    this.type = opts.type || "text/csv";
    this.size = Buffer.byteLength(this._text, "utf8");
  }
}

class MockFormData {
  constructor() { this._entries = []; }
  append(k, v) { this._entries.push([k, v]); }
}

class MockElement {
  constructor(tagName = "div", id = null) {
    this.tagName = tagName.toUpperCase();
    this.id = id;
    this.children = [];
    this.parentNode = null;
    this.listeners = Object.create(null);
    this.attributes = Object.create(null);
    this.dataset = Object.create(null);
    this.style = Object.create(null);
    this._textContent = "";
    this._value = "";
    this._classList = new ClassList();
    this.disabled = false;
    this.files = [];
    this.type = "";
    this.title = "";
  }
  set className(val) { this._classList = new ClassList(String(val || "").split(/\s+/).filter(Boolean)); }
  get className() { return this._classList.toString(); }
  get classList() { return this._classList; }
  set textContent(val) { this._textContent = String(val ?? ""); this.children = []; }
  get textContent() {
    if (this.children.length === 0) return this._textContent;
    return this._textContent + this.children.map((c) => c.textContent).join("");
  }
  set value(val) { this._value = String(val ?? ""); }
  get value() {
    if (this.tagName === "SELECT" && !this._value && this.children.length > 0) {
      return this.children[0].value;
    }
    return this._value;
  }
  get firstChild() { return this.children[0] || null; }
  appendChild(child) {
    child.parentNode = this;
    this.children.push(child);
    if (child.id) elementsById.set(child.id, child);
    if (this.tagName === "SELECT" && !this._value && child.value) this._value = child.value;
    return child;
  }
  removeChild(child) {
    const idx = this.children.indexOf(child);
    if (idx >= 0) { this.children.splice(idx, 1); child.parentNode = null; }
    return child;
  }
  setAttribute(k, v) {
    this.attributes[k] = String(v);
    if (k === "id") { this.id = String(v); elementsById.set(this.id, this); }
  }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null; }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  async dispatchEvent(evt) {
    evt.target = evt.target || this;
    evt.preventDefault = evt.preventDefault || (() => {});
    const list = this.listeners[evt.type] || [];
    for (const fn of list) await fn(evt);
  }
  querySelectorAll(selector) {
    const matches = [];
    const wantClass = selector.startsWith(".") ? selector.slice(1) : null;
    const walk = (node) => {
      for (const child of node.children) {
        if (wantClass && child.classList.contains(wantClass)) matches.push(child);
        walk(child);
      }
    };
    walk(this);
    return matches;
  }
  getContext(ctxType) { return ctxType === "2d" ? { canvas: this } : null; }
  select() {}
}

const elementsById = new Map();
const bodyEl = new MockElement("body");
for (const id of ALL_IDS) {
  const tag = id.startsWith("chart-") ? "canvas"
    : id.includes("ev-model") || id.includes("city-climate") || id.includes("driving-mix") ? "select"
    : id.endsWith("-form") ? "form"
    : id.startsWith("btn-") || id.startsWith("tab-") ? "button"
    : id.includes("age") || id.includes("odometer") || id.includes("fast-charging") || id.includes("asking-price") || id.includes("csv-file") || id.includes("slider") ? "input"
    : "div";
  const node = new MockElement(tag, id);
  if (["pro-mode-panel", "copy-toast", "pro-upload-error", "pro-telemetry-card", "buyer-error-banner", "val-asking-row"].includes(id)) {
    node.classList.add("hidden");
  }
  if (id.includes("fast-charging") || id.includes("slider")) node.type = "range";
  elementsById.set(id, node);
  bodyEl.appendChild(node);
}

let chartDestroyCount = 0;
class MockChart {
  constructor(ctx, config) { this.ctx = ctx; this.config = config; this.destroyed = false; }
  destroy() { if (!this.destroyed) { this.destroyed = true; chartDestroyCount += 1; } }
}

let clipboardText = null;
let printCallCount = 0;
const consoleErrors = [];

async function bridgedFetch(url, opts = {}) {
  const method = (opts.method || "GET").toUpperCase();
  let req;
  if (url === "/api/v1/evaluate/pro" && opts.body instanceof MockFormData) {
    let fileText = "";
    let filename = "upload.csv";
    const fields = {};
    for (const [k, v] of opts.body._entries) {
      if (k === "file") {
        fileText = v._text;
        filename = v.name;
      } else {
        fields[k] = String(v);
      }
    }
    req = { method, url, form: { filename, file_text: fileText, fields } };
  } else {
    req = { method, url, json: opts.body ? JSON.parse(opts.body) : null };
  }
  const resp = await callPythonBridge(req);
  return {
    ok: resp.status >= 200 && resp.status < 300,
    status: resp.status,
    async json() { return resp.body; },
  };
}

const sandbox = {
  window: null,
  document: {
    readyState: "complete",
    body: bodyEl,
    getElementById(id) { return elementsById.get(id) || null; },
    createElement(tag) { return new MockElement(tag); },
    addEventListener() {},
    execCommand() { return false; },
  },
  navigator: {
    clipboard: { async writeText(txt) { clipboardText = String(txt); } },
  },
  fetch: bridgedFetch,
  FormData: MockFormData,
  File: MockFile,
  Chart: MockChart,
  print() { printCallCount += 1; },
  setTimeout,
  clearTimeout,
  console: {
    log: () => {},
    warn: () => {},
    error: (...args) => { consoleErrors.push(args.map(String).join(" ")); },
  },
  Number, String, Boolean, Array, Object, Math, JSON, Set, Map, Error,
};
sandbox.window = sandbox;
sandbox.globalThis = sandbox;

async function main() {
  const code = fs.readFileSync(APP_JS_PATH, "utf8");
  vm.runInContext(code, vm.createContext(sandbox), { filename: "frontend/app.js" });

  for (let i = 0; i < 250; i++) {
    if (sandbox.__SOHSCOPE__.state.lastEvaluation) break;
    await new Promise((r) => setTimeout(r, 100));
  }

  const state = sandbox.__SOHSCOPE__.state;
  assert.ok(state.catalog, `Catalog must load (err=${elementsById.get("buyer-error-banner").textContent}, pyStderr=${stderrBuf})`);
  assert.ok(state.lastEvaluation, "Initial preset must evaluate");
  assert.equal(state.lastEvaluation.valuation.currency, "INR");
  assert.ok(elementsById.get("val-fair-value").textContent.includes("Lakhs"));

  // Switch to Global USD preset
  const usdBtn = elementsById.get("demo-presets-bar").children.find((b) => b.dataset.presetId === "california_lfp_mileage");
  assert.ok(usdBtn);
  await usdBtn.dispatchEvent({ type: "click" });
  for (let i = 0; i < 100; i++) {
    if (state.lastEvaluation && state.lastEvaluation.valuation.currency === "USD") break;
    await new Promise((r) => setTimeout(r, 20));
  }
  assert.equal(state.lastEvaluation.valuation.currency, "USD");
  assert.ok(elementsById.get("val-fair-value").textContent.startsWith("$"));

  // What-If Habit Simulator + Reset
  const dBefore = chartDestroyCount;
  await elementsById.get("btn-apply-gentle-habit").dispatchEvent({ type: "click" });
  for (let i = 0; i < 100; i++) {
    if (state.lastEvaluation && state.lastEvaluation.simulated_forecast) break;
    await new Promise((r) => setTimeout(r, 20));
  }
  assert.ok(state.lastEvaluation.simulated_forecast);
  assert.ok(chartDestroyCount > dBefore);

  await elementsById.get("btn-reset-habit").dispatchEvent({ type: "click" });
  for (let i = 0; i < 100; i++) {
    if (state.lastEvaluation && state.lastEvaluation.simulated_forecast === null) break;
    await new Promise((r) => setTimeout(r, 20));
  }
  assert.equal(state.lastEvaluation.simulated_forecast, null);

  // Copy Negotiation Brief & Print Passport
  await elementsById.get("btn-copy-negotiation").dispatchEvent({ type: "click" });
  assert.ok(clipboardText && clipboardText.includes("SoHScope Buyer Negotiation Brief"));
  await elementsById.get("btn-print-passport").dispatchEvent({ type: "click" });
  assert.equal(printCallCount, 1);

  // Pro Mode CSV upload (valid)
  await elementsById.get("tab-pro-mode").dispatchEvent({ type: "click" });
  elementsById.get("pro-csv-file").files = [new MockFile([SAMPLE_CSV], "sample_pro_telemetry.csv")];
  await elementsById.get("pro-csv-file").dispatchEvent({ type: "change" });
  await elementsById.get("pro-form").dispatchEvent({ type: "submit" });
  for (let i = 0; i < 100; i++) {
    if (state.lastEvaluation && state.lastEvaluation.mode === "pro") break;
    await new Promise((r) => setTimeout(r, 20));
  }
  assert.equal(state.lastEvaluation.mode, "pro");
  assert.equal(elementsById.get("pro-upload-error").classList.contains("hidden"), true);
  assert.equal(elementsById.get("pro-telemetry-card").classList.contains("hidden"), false);

  // Pro Mode CSV upload (422 malformed error card)
  elementsById.get("pro-csv-file").files = [new MockFile(["cycle_index,voltage_mean_v\n1,3.7\n2,3.6\n3,3.5\n"], "bad.csv")];
  await elementsById.get("pro-csv-file").dispatchEvent({ type: "change" });
  await elementsById.get("pro-form").dispatchEvent({ type: "submit" });
  for (let i = 0; i < 100; i++) {
    if (!elementsById.get("pro-upload-error").classList.contains("hidden")) break;
    await new Promise((r) => setTimeout(r, 20));
  }
  assert.equal(elementsById.get("pro-upload-error").classList.contains("hidden"), false);
  assert.ok(elementsById.get("pro-upload-error").textContent.includes("Missing required"));

  // Chart.js offline fallback
  sandbox.Chart = undefined;
  const fallbackRes = await sandbox.__SOHSCOPE__.submitBuyerEvaluation(null);
  assert.ok(fallbackRes);
  assert.equal(elementsById.get("lie-detector-fallback").classList.contains("hidden"), false);
  assert.equal(elementsById.get("shap-drivers-fallback").classList.contains("hidden"), false);
  assert.equal(elementsById.get("warranty-forecast-fallback").classList.contains("hidden"), false);

  assert.equal(consoleErrors.length, 0, `Unexpected console.error: ${consoleErrors.join(" | ")}`);
  console.log(JSON.stringify({ ok: true, chartDestroyCount, printCallCount }));
}

main()
  .finally(() => {
    rl.close();
    pyProc.kill();
  })
  .catch((err) => {
    console.error(err);
    if (stderrBuf) console.error("PY_STDERR:", stderrBuf);
    process.exit(1);
  });
"""

    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    env["SOHSCOPE_PYTHON"] = sys.executable
    env["SOHSCOPE_BRIDGE_CODE"] = python_bridge
    env["SOHSCOPE_APP_JS"] = str(FRONTEND_DIR / "app.js")
    env["SOHSCOPE_ALL_IDS"] = json.dumps(all_ids)
    env["SOHSCOPE_SAMPLE_CSV"] = sample_csv_text

    proc = subprocess.run(
        ["node", "-"],
        input=node_runner,
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )
    assert proc.returncode == 0, f"Node DOM bridge test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    summary = json.loads(proc.stdout.strip().splitlines()[-1])
    assert summary["ok"] is True
    assert summary["chartDestroyCount"] > 0
    assert summary["printCallCount"] == 1
