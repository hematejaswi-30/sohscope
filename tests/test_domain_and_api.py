"""Comprehensive tests for SoHScope domain engine, Pro CSV security/validation, and FastAPI endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sohscope.api.app import app, create_app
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
    MAX_PRO_CSV_BYTES,
    ProCSVValidationError,
    parse_and_validate_pro_csv,
)
from sohscope.domain.valuation import (
    compute_battery_passport,
    compute_health_grade,
    compute_valuation,
)
from sohscope.ml.features import FEATURE_BOUNDS, FEATURE_COLUMNS

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV_PATH = PROJECT_ROOT / "data" / "samples" / "sample_pro_telemetry.csv"


def _make_valid_csv(rows: int = 5, cycle_start: int = 500, cycle_step: int = 100) -> bytes:
    lines = [
        "cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
        "temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope"
    ]
    for i in range(rows):
        cyc = cycle_start + i * cycle_step
        lines.append(f"{cyc},{56.0 - i * 0.5:.2f},{3.72 - i * 0.01:.3f},0.235,39.5,41.2,2.5,-0.35")
    return ("\n".join(lines) + "\n").encode("utf-8")


# ---------------------------------------------------------------------------
# 1. Catalog & Mapper Tests
# ---------------------------------------------------------------------------


def test_catalog_contains_15_evs_and_required_metadata() -> None:
    assert len(EV_CATALOG) == 15
    in_evs = [ev for ev in EV_CATALOG.values() if ev.market == "IN"]
    global_evs = [ev for ev in EV_CATALOG.values() if ev.market == "GLOBAL"]
    assert len(in_evs) == 8
    assert len(global_evs) == 7
    assert all(ev.currency == "INR" and ev.currency_symbol == "₹" for ev in in_evs)
    assert all(ev.currency == "USD" and ev.currency_symbol == "$" for ev in global_evs)
    for ev in EV_CATALOG.values():
        assert ev.cell_format
        assert ev.nominal_voltage_v > 0
        assert ev.claimed_range_km > 0

    assert len(CLIMATES) == 5
    assert len(DRIVING_MIXES) == 3
    assert len(DEMO_PRESETS) >= 3
    markets = {p.market for p in DEMO_PRESETS}
    assert markets == {"IN", "GLOBAL"}


def test_buyer_mapper_bounds_and_monotonic_stress() -> None:
    ev = get_ev_model("mg_zs_ev")
    mild = map_buyer_to_features(
        ev=ev,
        age_years=1.5,
        odometer_km=15000,
        fast_charging_pct=10.0,
        climate=get_climate("temperate"),
        driving=get_driving_mix("city_heavy"),
    )
    stressed = map_buyer_to_features(
        ev=ev,
        age_years=6.0,
        odometer_km=110000,
        fast_charging_pct=85.0,
        climate=get_climate("hot_humid"),
        driving=get_driving_mix("highway_heavy"),
    )

    assert list(mild.keys()) == FEATURE_COLUMNS
    assert list(stressed.keys()) == FEATURE_COLUMNS
    for col in FEATURE_COLUMNS:
        lo, hi = FEATURE_BOUNDS[col]
        assert lo <= mild[col] <= hi
        assert lo <= stressed[col] <= hi

    assert stressed["cycle_progress"] > mild["cycle_progress"]
    assert stressed["discharge_duration_min"] < mild["discharge_duration_min"]
    assert stressed["temp_peak_c"] >= stressed["temp_mean_c"]

    leaf = get_ev_model("nissan_leaf_40")
    assert compute_proxy_margin_pct(ev, 2.0, 20000) == 1.6
    assert compute_proxy_margin_pct(ev, 5.5, 50000) == 2.0
    assert compute_proxy_margin_pct(leaf, 5.5, 110000) == 2.8


# ---------------------------------------------------------------------------
# 2. Pro CSV Validator & Security Tests
# ---------------------------------------------------------------------------


def test_pro_csv_valid_sample_and_cycle_scale() -> None:
    raw = SAMPLE_CSV_PATH.read_bytes()
    parsed = parse_and_validate_pro_csv(raw, filename="sample_pro_telemetry.csv")
    assert parsed.cycle_scale == 8000.0
    assert parsed.pro_telemetry["row_count"] == 12
    assert list(parsed.feature_row.keys()) == FEATURE_COLUMNS
    assert parsed.feature_row["voltage_slope"] < 0.0
    assert len(parsed.telemetry_digest) == 64

    # Accelerated cycler scale (max_cycle <= 300)
    nasa_scale_csv = _make_valid_csv(rows=4, cycle_start=20, cycle_step=25)
    parsed_nasa = parse_and_validate_pro_csv(nasa_scale_csv, filename="nasa_like.CSV")
    assert parsed_nasa.cycle_scale == 168.0


def test_pro_csv_accepts_optional_numeric_columns_and_bom() -> None:
    csv_text = (
        "\ufeffcycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
        "temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope,measured_capacity_pct,internal_resistance_mohm\n"
        "100,56.5,3.72,0.235,38.0,40.0,2.2,-0.32,94.2,48.5\n"
        "200,55.8,3.71,0.234,38.2,40.3,2.4,-0.34,93.1,49.8\n"
        "300,55.0,3.70,0.233,38.4,40.6,2.6,-0.36,92.0,51.2\n"
    ).encode("utf-8")
    parsed = parse_and_validate_pro_csv(csv_text, filename="bom.csv")
    assert parsed.pro_telemetry["row_count"] == 3


@pytest.mark.parametrize(
    ("payload", "filename", "expected_fragment"),
    [
        (_make_valid_csv(4), "bad.txt", "extension"),
        (b"", "empty.csv", "empty"),
        (b"a" * (MAX_PRO_CSV_BYTES + 1), "huge.csv", "2 MB"),
        (b"\xff\xfe\x00\x01", "binary.csv", "UTF-8"),
        (_make_valid_csv(rows=2), "too_short.csv", "at least 3"),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope,voltage_slope\n"
            b"1,50,3.7,0.23,35,38,2,-0.3,-0.3\n" * 3,
            "dup.csv",
            "Duplicate",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v\n1,50,3.7\n2,49,3.69\n3,48,3.68\n",
            "missing.csv",
            "Missing required",
        ),
        (
            (",".join([f"c{i}" for i in range(33)]) + "\n" + ",".join(["1"] * 33) + "\n" * 3).encode(),
            "too_many_cols.csv",
            "32",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
            b"10,55,3.7,0.23,35,38,2,-0.3\n"
            b"20,54,3.69,0.23,42,40,2,-0.32\n"
            b"30,53,3.68,0.23,36,39,2,-0.34\n",
            "bad_temp.csv",
            "temp_peak_c",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
            b"10,55,3.7,0.23,35,38,2,-0.3\n"
            b"5,54,3.69,0.23,35,38,2,-0.32\n"
            b"30,53,3.68,0.23,36,39,2,-0.34\n",
            "non_mono.csv",
            "non-decreasing",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
            b"10,55,3.7,0.23,35,38,2,-0.3\n"
            b"20,54,NaN,0.23,35,38,2,-0.32\n"
            b"30,53,3.68,0.23,36,39,2,-0.34\n",
            "nan.csv",
            "finite numeric",
        ),
        (
            b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
            b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope,notes\n"
            b"10,55,3.7,0.23,35,38,2,-0.3,ok\n"
            b"20,54,3.69,0.23,35,38,2,-0.32,=CMD|'calc'!A0\n"
            b"30,53,3.68,0.23,36,39,2,-0.34,ok\n",
            "formula.csv",
            "formula-like",
        ),
    ],
)
def test_pro_csv_rejects_invalid_and_malicious_inputs(
    payload: bytes, filename: str, expected_fragment: str
) -> None:
    with pytest.raises(ProCSVValidationError) as exc_info:
        parse_and_validate_pro_csv(payload, filename=filename)
    assert expected_fragment.lower() in str(exc_info.value).lower()


def test_pro_csv_sanitizes_echoed_xss_and_formula_tokens() -> None:
    bad_csv = (
        b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
        b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
        b"10,55,3.7,0.23,35,38,2,-0.3\n"
        b"20,54,=<script>alert(1)</script>,0.23,35,38,2,-0.32\n"
        b"30,53,3.68,0.23,36,39,2,-0.34\n"
    )
    with pytest.raises(ProCSVValidationError) as exc_info:
        parse_and_validate_pro_csv(bad_csv, filename="xss.csv")
    msg = str(exc_info.value)
    assert "<script>" not in msg
    assert "&lt;script&gt;" in msg


# ---------------------------------------------------------------------------
# 3. Physics, 3-Year Cliff, Valuation & Passport Tests
# ---------------------------------------------------------------------------


def test_physics_range_lie_detector_and_negative_epa_city_overstatement() -> None:
    nexon = get_ev_model("tata_nexon_ev_lr")
    r_hot = compute_range_analysis(nexon, soh_estimate=85.0, climate=get_climate("hot_humid"))
    assert r_hot["summer_range_km"] != r_hot["winter_range_km"]
    assert r_hot["city_range_km"] > r_hot["highway_range_km"]
    assert r_hot["worst_case_condition"] in ("summer", "winter", "city", "highway")
    assert r_hot["worst_case_overstatement_pct"] > 0.0

    # EPA with heat pump at 100% SoH has city_mult 1.08 * 0.95 = 1.026 -> negative overstatement (-2.6%)
    model3 = get_ev_model("tesla_model3_rwd")
    r_epa = compute_range_analysis(model3, soh_estimate=100.0, climate=get_climate("temperate"))
    assert r_epa["overstatement_pct_by_condition"]["city"] < 0.0

    # Heat pump beats non-heat pump proportionally in cold winter
    bolt = get_ev_model("chevy_bolt_ev")
    r_m3_cold = compute_range_analysis(model3, soh_estimate=90.0, climate=get_climate("cold_winter"))
    r_bolt_cold = compute_range_analysis(bolt, soh_estimate=90.0, climate=get_climate("cold_winter"))
    assert (r_m3_cold["winter_range_km"] / model3.claimed_range_km) > (
        r_bolt_cold["winter_range_km"] / bolt.claimed_range_km
    )


def test_warranty_cliff_and_what_if_anchor() -> None:
    leaf = get_ev_model("nissan_leaf_40")
    climate = get_climate("hot_humid")
    driving = get_driving_mix("highway_heavy")
    anchor = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)

    # Future cliff crossing
    fc_high = compute_warranty_forecast(
        ev=leaf,
        soh_estimate=75.0,
        soh_lower=68.5,
        soh_upper=81.5,
        fast_charging_pct=80.0,
        climate=climate,
        driving=driving,
        start_dt_utc=anchor,
    )
    fc_gentle = compute_warranty_forecast(
        ev=leaf,
        soh_estimate=75.0,
        soh_lower=68.5,
        soh_upper=81.5,
        fast_charging_pct=15.0,
        climate=climate,
        driving=driving,
        start_dt_utc=anchor,
    )
    assert fc_high["horizon_months"] == 36
    assert len(fc_high["points"]) == 37
    assert fc_high["cliff_crossed"] is True
    assert 1 <= fc_high["cliff_month"] <= 36
    assert fc_high["points"][0] == fc_gentle["points"][0]
    assert fc_gentle["points"][-1]["soh_projected"] > fc_high["points"][-1]["soh_projected"]

    # Already below 70% cliff at m=0
    fc_below = compute_warranty_forecast(
        ev=leaf,
        soh_estimate=68.0,
        soh_lower=61.0,
        soh_upper=75.0,
        fast_charging_pct=50.0,
        climate=climate,
        driving=driving,
        start_dt_utc=anchor,
    )
    assert fc_below["cliff_crossed"] is True
    assert fc_below["cliff_month"] == 0


def test_valuation_inr_usd_and_passport_determinism() -> None:
    nexon = get_ev_model("tata_nexon_ev_lr")
    val_in = compute_valuation(
        ev=nexon,
        age_years=3.5,
        odometer_km=58000,
        soh_estimate=86.0,
        soh_lower=80.0,
        soh_upper=92.0,
        cliff_crossed=False,
        cliff_month=None,
        seller_asking_price=1350000.0,
    )
    assert val_in["currency"] == "INR"
    assert val_in["currency_symbol"] == "₹"
    assert val_in["fair_resale_value"] > 0
    assert val_in["asking_vs_fair_delta"] == round(1350000.0 - val_in["fair_resale_value"], 2)

    leaf = get_ev_model("nissan_leaf_40")
    val_usd_cliff = compute_valuation(
        ev=leaf,
        age_years=6.0,
        odometer_km=90000,
        soh_estimate=68.0,
        soh_lower=60.0,
        soh_upper=76.0,
        cliff_crossed=True,
        cliff_month=0,
        seller_asking_price=None,
    )
    assert val_usd_cliff["currency"] == "USD"
    assert val_usd_cliff["currency_symbol"] == "$"
    assert val_usd_cliff["asking_vs_fair_delta"] is None

    assert compute_health_grade(92.0) == "A"
    assert compute_health_grade(85.0) == "B"
    assert compute_health_grade(74.0) == "C"
    assert compute_health_grade(68.0) == "D"

    ts = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    p1 = compute_battery_passport(
        mode="pro",
        ev=nexon,
        age_years=3.0,
        odometer_km=45000,
        fast_charging_pct=30.0,
        city_climate="moderate",
        driving_mix="mixed",
        soh_estimate=87.0,
        cliff_crossed=False,
        cliff_month=None,
        telemetry_digest="abc123",
        generated_at=ts,
    )
    p2 = compute_battery_passport(
        mode="pro",
        ev=nexon,
        age_years=3.0,
        odometer_km=45000,
        fast_charging_pct=30.0,
        city_climate="moderate",
        driving_mix="mixed",
        soh_estimate=87.0,
        cliff_crossed=False,
        cliff_month=None,
        telemetry_digest="def456",
        generated_at=ts,
    )
    p_buyer = compute_battery_passport(
        mode="buyer",
        ev=nexon,
        age_years=3.0,
        odometer_km=45000,
        fast_charging_pct=30.0,
        city_climate="moderate",
        driving_mix="mixed",
        soh_estimate=87.0,
        cliff_crossed=False,
        cliff_month=None,
        telemetry_digest=None,
        generated_at=ts,
    )
    assert p1["assessment_id"].startswith("SOHSCOPE-20261213-")
    assert p1["assessment_id"] != p2["assessment_id"]
    assert p1["assessment_id"] != p_buyer["assessment_id"]


# ---------------------------------------------------------------------------
# 4. FastAPI Integration Tests (Requires BypassSandbox: true on Windows)
# ---------------------------------------------------------------------------


def test_api_health_and_lifespan_and_lazy_load() -> None:
    bare_app = create_app()
    bare_client = TestClient(bare_app)
    res_bare = bare_client.get("/health")
    assert res_bare.status_code == 200
    assert res_bare.json() == {"ok": True, "model_loaded": True, "version": "1.0.0"}

    with TestClient(app) as client:
        res = client.get("/health")
        assert res.status_code == 200
        assert res.json()["model_loaded"] is True

        root_res = client.get("/")
        assert root_res.status_code == 200


def test_api_catalog_and_sample_csv() -> None:
    with TestClient(app) as client:
        cat_res = client.get("/api/v1/catalog")
        assert cat_res.status_code == 200
        cat = cat_res.json()
        assert len(cat["models"]) == 15
        assert len(cat["climates"]) == 5
        assert len(cat["driving_mixes"]) == 3
        assert len(cat["presets"]) >= 3
        assert len(cat["pro_csv_schema"]["required_columns"]) == 8

        sample_res = client.get("/api/v1/pro/sample-csv")
        assert sample_res.status_code == 200
        assert "text/csv" in sample_res.headers["content-type"]
        assert "sample_pro_telemetry.csv" in sample_res.headers.get("content-disposition", "")
        parsed = parse_and_validate_pro_csv(sample_res.content, filename="sample_pro_telemetry.csv")
        assert parsed.pro_telemetry["row_count"] == 12


@pytest.mark.parametrize("preset", DEMO_PRESETS, ids=[p.id for p in DEMO_PRESETS])
def test_api_buyer_evaluate_presets_and_simulator(preset) -> None:
    with TestClient(app) as client:
        payload = {
            "ev_model_id": preset.ev_model_id,
            "age_years": preset.age_years,
            "odometer_km": preset.odometer_km,
            "fast_charging_pct": preset.fast_charging_pct,
            "city_climate": preset.city_climate,
            "driving_mix": preset.driving_mix,
            "seller_asking_price": preset.seller_asking_price,
            "simulated_fast_charging_pct": 15.0 if preset.fast_charging_pct > 20 else 75.0,
        }
        res = client.post("/api/v1/evaluate/buyer", json=payload)
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["mode"] == "buyer"
        assert 0.0 <= body["soh_lower"] <= body["soh_estimate"] <= body["soh_upper"] <= 100.0
        assert body["confidence_level"] == 0.90
        assert body["uncertainty_posture"] in ("Low", "Moderate", "High")
        assert len(body["shap_attributions"]) == 8
        assert body["pro_telemetry"] is None
        assert body["valuation"]["currency"] == get_ev_model(preset.ev_model_id).currency
        assert body["simulated_forecast"] is not None
        assert body["simulated_forecast"]["points"][0] == body["forecast"]["points"][0]


def test_api_buyer_edge_bounds_and_422_rejections() -> None:
    with TestClient(app) as client:
        # Minimum and maximum boundary payloads
        for edge_payload in (
            {
                "ev_model_id": "byd_atto_3",
                "age_years": 0.1,
                "odometer_km": 100.0,
                "fast_charging_pct": 0.0,
                "city_climate": "temperate",
                "driving_mix": "city_heavy",
            },
            {
                "ev_model_id": "nissan_leaf_40",
                "age_years": 15.0,
                "odometer_km": 500000.0,
                "fast_charging_pct": 100.0,
                "city_climate": "extreme_seasonal",
                "driving_mix": "highway_heavy",
                "seller_asking_price": 5000.0,
                "simulated_fast_charging_pct": 10.0,
            },
        ):
            r = client.post("/api/v1/evaluate/buyer", json=edge_payload)
            assert r.status_code == 200, r.text

        # Invalid cases
        base = {
            "ev_model_id": "mg_zs_ev",
            "age_years": 3.0,
            "odometer_km": 45000.0,
            "fast_charging_pct": 30.0,
            "city_climate": "moderate",
            "driving_mix": "mixed",
        }
        bad_overrides = [
            {"ev_model_id": "unknown_ev"},
            {"age_years": 0.05},
            {"age_years": 16.0},
            {"odometer_km": 50.0},
            {"fast_charging_pct": 101.0},
            {"city_climate": "mars_dust"},
            {"driving_mix": "track_only"},
            {"seller_asking_price": 0.0},
            {"simulated_fast_charging_pct": -5.0},
            {"unexpected_field": 123},
        ]
        for override in bad_overrides:
            r = client.post("/api/v1/evaluate/buyer", json={**base, **override})
            assert r.status_code == 422


def test_api_pro_evaluate_valid_simulator_and_error_cases() -> None:
    sample_bytes = SAMPLE_CSV_PATH.read_bytes()
    alt_bytes = _make_valid_csv(rows=5, cycle_start=100, cycle_step=50)

    with TestClient(app) as client:
        r1 = client.post(
            "/api/v1/evaluate/pro",
            files={"file": ("sample_pro_telemetry.csv", sample_bytes, "text/csv")},
            data={
                "ev_model_id": "tesla_model3_rwd",
                "city_climate": "moderate",
                "driving_mix": "mixed",
                "fast_charging_pct": "40",
                "age_years": "3.0",
                "odometer_km": "60000",
                "seller_asking_price": "26000",
                "simulated_fast_charging_pct": "15",
            },
        )
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["mode"] == "pro"
        assert 0.0 <= d1["soh_lower"] <= d1["soh_estimate"] <= d1["soh_upper"] <= 100.0
        assert d1["pro_telemetry"]["row_count"] == 12
        assert d1["valuation"]["currency"] == "USD"
        assert d1["simulated_forecast"] is not None
        assert d1["simulated_forecast"]["points"][0] == d1["forecast"]["points"][0]

        r2 = client.post(
            "/api/v1/evaluate/pro",
            files={"file": ("alt.csv", alt_bytes, "text/csv")},
            data={"ev_model_id": "tesla_model3_rwd"},
        )
        assert r2.status_code == 200
        assert r2.json()["passport"]["assessment_id"] != d1["passport"]["assessment_id"]

        # Malformed CSVs -> 4xx JSON detail (no 500s)
        bad_csvs = [
            ("bad.txt", sample_bytes),
            ("empty.csv", b""),
            ("short.csv", _make_valid_csv(rows=2)),
            (
                "missing.csv",
                b"cycle_index,discharge_duration_min\n1,50\n2,49\n3,48\n",
            ),
            (
                "formula.csv",
                b"cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
                b"temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope,extra\n"
                b"1,55,3.7,0.23,35,38,2,-0.3,=1+1\n"
                b"2,54,3.69,0.23,35,38,2,-0.32,ok\n"
                b"3,53,3.68,0.23,36,39,2,-0.34,ok\n",
            ),
        ]
        for fname, content in bad_csvs:
            r_bad = client.post(
                "/api/v1/evaluate/pro",
                files={"file": (fname, content, "text/csv")},
            )
            assert r_bad.status_code in (400, 422)
            assert "detail" in r_bad.json()

        # Invalid Pro Mode form fields -> 422 JSON detail (no 500s)
        invalid_forms = [
            {"ev_model_id": "non_existent_ev"},
            {"city_climate": "sahara"},
            {"driving_mix": "offroad"},
            {"fast_charging_pct": "150"},
            {"age_years": "0.0"},
            {"odometer_km": "999999"},
            {"seller_asking_price": "-100"},
            {"simulated_fast_charging_pct": "120"},
            {"fast_charging_pct": "not_a_number"},
        ]
        for bad_form in invalid_forms:
            r_form = client.post(
                "/api/v1/evaluate/pro",
                files={"file": ("sample_pro_telemetry.csv", sample_bytes, "text/csv")},
                data=bad_form,
            )
            assert r_form.status_code == 422
            assert "detail" in r_form.json()
