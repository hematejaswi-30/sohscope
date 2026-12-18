"""Tests for in-memory evidence extraction, EXIF forensics, smooth SoH fusion, red-flag checks, and verdict."""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from sohscope.api.app import create_app
from sohscope.domain.catalog import get_climate, get_ev_model
from sohscope.domain.evidence import (
    MAX_EVIDENCE_IMAGE_BYTES,
    EvidenceValidationError,
    extract_ev_evidence,
    extract_exif_signals,
    validate_and_preprocess_image,
)
from sohscope.domain.trust import (
    compute_buyer_verdict,
    compute_charging_session_soh,
    compute_seller_red_flags,
    fuse_ml_and_evidence_soh,
)


def _make_test_jpeg(exif_bytes: bytes | None = None) -> bytes:
    img = Image.new("RGB", (320, 200), color=(24, 48, 82))
    buf = io.BytesIO()
    if exif_bytes:
        img.save(buf, format="JPEG", exif=exif_bytes)
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


def test_image_validation_rejects_bad_inputs() -> None:
    try:
        validate_and_preprocess_image(b"")
        assert False, "Expected EvidenceValidationError for empty bytes"
    except EvidenceValidationError as exc:
        assert exc.status_code == 400

    try:
        validate_and_preprocess_image(b"x" * (MAX_EVIDENCE_IMAGE_BYTES + 1))
        assert False, "Expected EvidenceValidationError for oversized bytes"
    except EvidenceValidationError as exc:
        assert exc.status_code == 413

    try:
        validate_and_preprocess_image(b"not-an-image", filename="bad.gif", content_type="image/gif")
        assert False, "Expected EvidenceValidationError for unsupported type"
    except EvidenceValidationError as exc:
        assert exc.status_code == 415


def test_missing_exif_is_neutral_and_gps_is_stripped() -> None:
    raw = _make_test_jpeg()
    jpeg_bytes, signals = validate_and_preprocess_image(raw, filename="whatsapp.jpg", content_type="image/jpeg")
    assert signals["exif_present"] is False
    assert signals["contradiction_reason"] is None

    # Preprocessed output should also have no EXIF/GPS metadata
    out_img = Image.open(io.BytesIO(jpeg_bytes))
    assert len(out_img.getexif()) == 0


def test_positive_exif_contradiction_flags_stale_and_edited() -> None:
    img = Image.new("RGB", (100, 100))
    exif = Image.Exif()
    old_dt = (datetime.now(timezone.utc) - timedelta(days=150)).strftime("%Y:%m:%d %H:%M:%S")
    exif[0x9003] = old_dt  # DateTimeOriginal
    exif[0x0131] = "Adobe Photoshop 25.0"  # Software
    raw = _make_test_jpeg(exif_bytes=exif.tobytes())

    loaded = Image.open(io.BytesIO(raw))
    signals = extract_exif_signals(loaded)
    assert signals["exif_present"] is True
    assert signals["editing_software_detected"] is True
    assert signals["is_stale_capture"] is True
    assert signals["contradiction_reason"] is not None


def test_hybrid_extraction_and_local_only_fallback() -> None:
    raw = _make_test_jpeg()

    with (
        patch.dict("os.environ", {"GEMINI_API_KEY": "fake-key"}),
        patch("sohscope.domain.evidence.run_rapidocr_lines", return_value=["21.5 kWh", "20% -> 80%", "AC"]),
        patch(
            "sohscope.domain.evidence.extract_with_gemini",
            return_value={
                "evidence_type": "charging_session",
                "kwh_added": 21.5,
                "soc_start": 20,
                "soc_end": 80,
                "charger_type": "AC",
                "odometer_km": None,
                "displayed_range_km": None,
                "soc_pct": None,
                "ambient_temp_c": None,
            },
        ),
    ):
        res = extract_ev_evidence(raw, filename="charge.jpg", content_type="image/jpeg", local_only=False)
        assert res["extraction_method"] == "gemini+rapidocr"
        assert res["energy_measured_at"] == "wall"
        assert res["field_confidence"]["kwh_added"] >= 0.9

    # Local-only mode must not call Gemini and should still parse RapidOCR text
    with (
        patch.dict("os.environ", {"GEMINI_API_KEY": "fake-key"}),
        patch("sohscope.domain.evidence.run_rapidocr_lines", return_value=["21.5 kWh", "20% -> 80%"]),
        patch("sohscope.domain.evidence.extract_with_gemini", side_effect=AssertionError("Must not call Gemini")),
    ):
        res_local = extract_ev_evidence(raw, filename="charge.jpg", content_type="image/jpeg", local_only=True)
        assert res_local["extraction_method"] == "rapidocr_only"
        assert res_local["kwh_added"] == 21.5
        assert res_local["soc_start"] == 20.0
        assert res_local["soc_end"] == 80.0


def test_smooth_charging_uncertainty_and_systematic_floor() -> None:
    ev = get_ev_model("tata_nexon_ev_lr")  # 40.5 kWh
    climate = get_climate("moderate")

    narrow = compute_charging_session_soh(
        ev, kwh_added=4.0, soc_start=40.0, soc_end=50.0, energy_measured_at="wall"
    )
    wide = compute_charging_session_soh(
        ev, kwh_added=24.0, soc_start=20.0, soc_end=80.0, energy_measured_at="wall"
    )
    assert narrow["sigma_pct"] > wide["sigma_pct"]

    # Wall vs battery measurement point shifts usable kWh
    wall_est = compute_charging_session_soh(
        ev, kwh_added=24.0, soc_start=20.0, soc_end=80.0, energy_measured_at="wall"
    )
    batt_est = compute_charging_session_soh(
        ev, kwh_added=24.0, soc_start=20.0, soc_end=80.0, energy_measured_at="battery"
    )
    assert batt_est["usable_kwh"] > wall_est["usable_kwh"]

    # Multiple sessions cannot collapse uncertainty below systematic floor (+/- 2.0% -> half-width >= 3.29%)
    fused = fuse_ml_and_evidence_soh(
        ev=ev,
        climate=climate,
        ml_soh_estimate=88.0,
        ml_soh_lower=80.0,
        ml_soh_upper=96.0,
        evidence_items=[
            {"kwh_added": 24.0, "soc_start": 20.0, "soc_end": 80.0, "energy_measured_at": "charger"},
            {"kwh_added": 23.8, "soc_start": 20.0, "soc_end": 80.0, "energy_measured_at": "charger"},
            {"kwh_added": 24.2, "soc_start": 20.0, "soc_end": 80.0, "energy_measured_at": "charger"},
        ],
    )
    assert fused["evidence_applied"] is True
    assert fused["interval_label"] == "Approximate 90% Interval (Evidence-Merged)"
    assert fused["merged_half_width"] >= 3.29
    assert fused["merged_half_width"] < fused["ml_half_width"]


def test_red_flags_and_verdict_logic() -> None:
    ev = get_ev_model("tata_nexon_ev_lr")
    rf = compute_seller_red_flags(
        ev=ev,
        age_years=3.5,
        claimed_odometer_km=25000.0,
        soh_estimate=86.0,
        seller_asking_price=1_250_000.0,
        fair_resale_value=1_050_000.0,
        evidence_items=[{"odometer_km": 68000.0, "exif_contradiction_reason": "EXIF capture timestamp is older than 90 days."}],
        charging_sessions=[],
        dashboard_proxies=[],
    )
    assert rf["red_flag_score"] >= 53
    codes = {f["code"] for f in rf["flags"]}
    assert "ODOMETER_MISMATCH" in codes
    assert "EXIF_CONTRADICTION" in codes

    verdict = compute_buyer_verdict(
        ev=ev,
        soh_estimate=86.0,
        cliff_crossed=False,
        cliff_month=None,
        fair_resale_value=1_050_000.0,
        seller_asking_price=1_250_000.0,
        red_flag_score=55,
        evidence_applied=True,
    )
    assert verdict["verdict"] == "WALK_AWAY"
    assert verdict["estimated_replacement_cost"] > 0


def test_api_evidence_extract_and_buyer_fusion_endpoint() -> None:
    app = create_app()
    client = TestClient(app)

    raw = _make_test_jpeg()
    with patch("sohscope.domain.evidence.run_rapidocr_lines", return_value=["22.0 kWh", "20% -> 80%", "DC"]):
        ext_res = client.post(
            "/api/v1/evidence/extract",
            files={"file": ("session.jpg", raw, "image/jpeg")},
            data={"local_only": "true"},
        )
    assert ext_res.status_code == 200
    ext_json = ext_res.json()
    assert ext_json["extraction_method"] == "rapidocr_only"
    assert ext_json["kwh_added"] == 22.0

    # Baseline buyer evaluation vs evidence-backed buyer evaluation
    base_payload = {
        "ev_model_id": "tata_nexon_ev_lr",
        "age_years": 3.0,
        "odometer_km": 42000.0,
        "fast_charging_pct": 30.0,
        "city_climate": "moderate",
        "driving_mix": "mixed",
        "seller_asking_price": 1_050_000.0,
    }
    res_base = client.post("/api/v1/evaluate/buyer", json=base_payload)
    assert res_base.status_code == 200
    base_data = res_base.json()
    assert base_data["evidence_fusion"]["evidence_applied"] is False
    assert base_data["buyer_verdict"]["verdict"] in ("BUY", "NEGOTIATE", "WALK_AWAY")

    ev_payload = {
        **base_payload,
        "evidence_items": [
            {
                "evidence_type": "charging_session",
                "kwh_added": 22.0,
                "soc_start": 20.0,
                "soc_end": 80.0,
                "charger_type": "DC",
                "energy_measured_at": "charger",
            }
        ],
    }
    res_ev = client.post("/api/v1/evaluate/buyer", json=ev_payload)
    assert res_ev.status_code == 200
    ev_data = res_ev.json()
    assert ev_data["evidence_fusion"]["evidence_applied"] is True
    assert ev_data["interval_label"] == "Approximate 90% Interval (Evidence-Merged)"
    assert ev_data["interval_width"] <= base_data["interval_width"]
