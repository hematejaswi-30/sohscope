"""Independent adversarial security probes and regression tests for SoHScope."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.responses import Response
from starlette.staticfiles import StaticFiles

from sohscope.api.app import app, create_app
from sohscope.api.schemas import BuyerEvaluateRequest, ProFormParams
from sohscope.domain.pro_csv import (
    MAX_PRO_CSV_BYTES,
    MAX_PRO_CSV_COLUMNS,
    MAX_PRO_CSV_ROWS,
    ProCSVValidationError,
    parse_and_validate_pro_csv,
    sanitize_error_token,
)
from sohscope.ml import inference as ml_inference

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
SRC_DIR = PROJECT_ROOT / "src" / "sohscope"


def _make_csv_bytes(
    rows: int = 3,
    extra_cols: list[str] | None = None,
    extra_vals: list[str] | None = None,
) -> bytes:
    headers = [
        "cycle_index",
        "discharge_duration_min",
        "voltage_mean_v",
        "voltage_std_v",
        "temp_mean_c",
        "temp_peak_c",
        "delta_temp_c",
        "voltage_slope",
    ]
    if extra_cols:
        headers.extend(extra_cols)
    lines = [",".join(headers)]
    for i in range(rows):
        row = [str(i + 1), "55.0", "3.71", "0.24", "38.0", "40.0", "2.0", "-0.35"]
        if extra_vals:
            row.extend(extra_vals)
        lines.append(",".join(row))
    return ("\n".join(lines) + "\n").encode("utf-8")


class _BoundedFakeUploadFile:
    """In-memory UploadFile stub tracking max read size without asyncio sockets."""

    def __init__(self, data: bytes, filename: str | None) -> None:
        self._data = data
        self._pos = 0
        self.filename = filename
        self.read_sizes: list[int] = []

    async def read(self, size: int = -1) -> bytes:
        self.read_sizes.append(size)
        if size is None or size < 0:
            chunk = self._data[self._pos :]
            self._pos = len(self._data)
            return chunk
        chunk = self._data[self._pos : self._pos + size]
        self._pos += len(chunk)
        return chunk


def _run_coro_sync(coro: Any) -> Any:
    """Step an async FastAPI handler that only awaits _BoundedFakeUploadFile.read()."""
    try:
        coro.send(None)
    except StopIteration as stop:
        return stop.value
    raise AssertionError("Coroutine unexpectedly yielded pending async work")


def _get_endpoint_fn(path: str):
    for route in app.routes:
        if getattr(route, "path", None) == path:
            return route.endpoint
    raise KeyError(f"Route {path!r} not found")


# ---------------------------------------------------------------------------
# 1. Secrets, Credentials, Configuration & Software-Only Probes
# ---------------------------------------------------------------------------


def test_no_hardcoded_secrets_debug_flags_or_hardware_imports() -> None:
    secret_re = re.compile(
        r"(?:API_KEY|SECRET_KEY|PASSWORD|BEARER\s+|sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,})"
    )
    hw_re = re.compile(r"\b(?:pyserial|serial|obd|python-can|bleak|pyusb)\b")
    exec_re = re.compile(r"\b(?:eval|exec|os\.system|subprocess)\s*\(")

    assert not (PROJECT_ROOT / ".env").exists(), ".env file must not be present in repository root"

    for path in list(SRC_DIR.rglob("*.py")) + [
        FRONTEND_DIR / "index.html",
        FRONTEND_DIR / "app.js",
        FRONTEND_DIR / "styles.css",
        PROJECT_ROOT / "requirements.txt",
        PROJECT_ROOT / "pyproject.toml",
    ]:
        text = path.read_text(encoding="utf-8")
        assert not secret_re.search(text), f"Potential secret pattern found in {path}"
        assert not hw_re.search(text), f"Hardware/OBD dependency found in {path}"
        assert not exec_re.search(text), f"Dynamic code/command execution found in {path}"
        assert "CORSMiddleware" not in text
        assert "0.0.0.0" not in text
        assert "debug=True" not in text
        assert "reload=True" not in text


# ---------------------------------------------------------------------------
# 2. CSV Size, Encoding, Shape, Non-Finite & Malformed Input Probes
# ---------------------------------------------------------------------------


def test_pro_csv_byte_row_and_column_boundaries() -> None:
    # Exact MAX_PRO_CSV_BYTES + 1 rejected
    with pytest.raises(ProCSVValidationError) as exc_over:
        parse_and_validate_pro_csv(b"x" * (MAX_PRO_CSV_BYTES + 1), filename="over.csv")
    assert exc_over.value.status_code == 400

    # Empty & BOM-only rejected
    for empty_bytes in (b"", b"   \r\n  ", "\ufeff   ".encode("utf-8")):
        with pytest.raises(ProCSVValidationError) as exc_empty:
            parse_and_validate_pro_csv(empty_bytes, filename="empty.csv")
        assert exc_empty.value.status_code == 400

    # Non-UTF-8 rejected with 400; NUL bytes in CSV rejected cleanly with 400 or 422 (no unhandled crash)
    for bad_bytes in (b"\xff\xfe\x00\x01", b"\x80\x81\x82"):
        with pytest.raises(ProCSVValidationError) as exc_enc:
            parse_and_validate_pro_csv(bad_bytes, filename="bad.csv")
        assert exc_enc.value.status_code == 400

    with pytest.raises(ProCSVValidationError) as exc_nul:
        parse_and_validate_pro_csv(b"a,b\x00c\n1,2\n", filename="nul.csv")
    assert exc_nul.value.status_code in (400, 422)

    # Field larger than Python csv.field_size_limit (131072) within 2 MB limit -> 400
    huge_field = _make_csv_bytes(rows=3, extra_cols=["notes"], extra_vals=["A" * 140_000])
    assert len(huge_field) < MAX_PRO_CSV_BYTES
    with pytest.raises(ProCSVValidationError) as exc_field:
        parse_and_validate_pro_csv(huge_field, filename="huge_field.csv")
    assert exc_field.value.status_code == 400

    # Exact 32 columns accepted; 33 columns rejected
    cols_24 = [f"opt_{i}" for i in range(MAX_PRO_CSV_COLUMNS - 8)]
    vals_24 = ["1.0"] * len(cols_24)
    csv_32 = _make_csv_bytes(rows=3, extra_cols=cols_24, extra_vals=vals_24)
    assert parse_and_validate_pro_csv(csv_32, filename="cols32.csv").pro_telemetry["row_count"] == 3

    cols_25 = [f"opt_{i}" for i in range(MAX_PRO_CSV_COLUMNS - 7)]
    vals_25 = ["1.0"] * len(cols_25)
    csv_33 = _make_csv_bytes(rows=3, extra_cols=cols_25, extra_vals=vals_25)
    with pytest.raises(ProCSVValidationError) as exc_cols:
        parse_and_validate_pro_csv(csv_33, filename="cols33.csv")
    assert exc_cols.value.status_code == 422

    # Exact 5000 rows accepted; 5001 rows rejected
    csv_5000 = _make_csv_bytes(rows=MAX_PRO_CSV_ROWS)
    assert len(csv_5000) < MAX_PRO_CSV_BYTES
    assert parse_and_validate_pro_csv(csv_5000, filename="rows5000.csv").pro_telemetry["row_count"] == 5000

    csv_5001 = _make_csv_bytes(rows=MAX_PRO_CSV_ROWS + 1)
    with pytest.raises(ProCSVValidationError) as exc_rows:
        parse_and_validate_pro_csv(csv_5001, filename="rows5001.csv")
    assert exc_rows.value.status_code == 422


@pytest.mark.parametrize("bad_num", ["NaN", "nan", "Inf", "-Inf", "Infinity", "-Infinity", "1e309", ""])
def test_pro_csv_rejects_non_finite_and_empty_numeric_cells(bad_num: str) -> None:
    csv_text = (
        "cycle_index,discharge_duration_min,voltage_mean_v,voltage_std_v,"
        "temp_mean_c,temp_peak_c,delta_temp_c,voltage_slope\n"
        "10,55.0,3.72,0.24,38.0,40.0,2.0,-0.35\n"
        f"20,54.5,{bad_num},0.24,38.0,40.0,2.0,-0.36\n"
        "30,54.0,3.70,0.24,38.0,40.0,2.0,-0.37\n"
    ).encode("utf-8")
    with pytest.raises(ProCSVValidationError) as exc_info:
        parse_and_validate_pro_csv(csv_text, filename="nonfinite.csv")
    assert exc_info.value.status_code == 422


def test_pro_csv_formula_injection_and_negative_float_handling() -> None:
    # Valid negative floats in voltage_slope must be accepted
    valid_neg = _make_csv_bytes(rows=3)
    parsed = parse_and_validate_pro_csv(valid_neg, filename="neg_slope.csv")
    assert parsed.feature_row["voltage_slope"] == pytest.approx(-0.35)

    # Formula prefixes in optional/non-numeric columns must be rejected
    for payload in ("=1+1", "+cmd|' /C calc'!A0", "-2+3", "@SUM(1,1)", "\t=1+1", "\r=1+1", "  =HYPERLINK()"):
        csv_bad = _make_csv_bytes(rows=3, extra_cols=["notes"], extra_vals=[payload])
        with pytest.raises(ProCSVValidationError) as exc_info:
            parse_and_validate_pro_csv(csv_bad, filename="formula.csv")
        assert exc_info.value.status_code == 422

    # Formula / HTML injection in required column or duplicate header is sanitized in 4xx message
    token = sanitize_error_token("=CMD|<script>alert(1)</script>\r\n")
    assert not token.startswith("=")
    assert "<script>" not in token
    assert "\r" not in token and "\n" not in token


# ---------------------------------------------------------------------------
# 3. Path Traversal, Pydantic Strict Schemas & App Handler Probes
# ---------------------------------------------------------------------------


def test_path_traversal_defenses_static_and_csv_filename() -> None:
    sf = StaticFiles(directory=str(FRONTEND_DIR))
    for traversal in ("../requirements.txt", "../../src/sohscope/api/app.py", "..\\models\\soh_bundle.joblib"):
        full_path, stat_res = sf.lookup_path(traversal)
        assert full_path == "" and stat_res is None

    # CSV filename with traversal path & .csv extension never touches disk; non-.csv rejected
    parsed = parse_and_validate_pro_csv(_make_csv_bytes(3), filename="../../evil/telemetry.csv")
    assert parsed.pro_telemetry["row_count"] == 3
    with pytest.raises(ProCSVValidationError) as exc_ext:
        parse_and_validate_pro_csv(_make_csv_bytes(3), filename="../../etc/passwd")
    assert exc_ext.value.status_code == 400


def test_pydantic_strict_schemas_forbid_extra_and_non_finite() -> None:
    valid_buyer = {
        "ev_model_id": "mg_zs_ev",
        "age_years": 3.0,
        "odometer_km": 45000.0,
        "fast_charging_pct": 30.0,
        "city_climate": "moderate",
        "driving_mix": "mixed",
    }
    assert BuyerEvaluateRequest(**valid_buyer).ev_model_id == "mg_zs_ev"

    with pytest.raises(ValidationError):
        BuyerEvaluateRequest(**{**valid_buyer, "extra_injected": "bad"})
    with pytest.raises(ValidationError):
        ProFormParams(extra_injected="bad")  # type: ignore[call-arg]

    for non_finite in (math.nan, math.inf, -math.inf):
        with pytest.raises(ValidationError):
            BuyerEvaluateRequest(**{**valid_buyer, "age_years": non_finite})
        with pytest.raises(ValidationError):
            BuyerEvaluateRequest(**{**valid_buyer, "seller_asking_price": non_finite})
        with pytest.raises(ValidationError):
            ProFormParams(fast_charging_pct=non_finite)


def test_evaluate_pro_bounded_upload_read_and_optional_sanitization() -> None:
    evaluate_pro = _get_endpoint_fn("/api/v1/evaluate/pro")

    # Oversized 5 MB upload stops reading at MAX_PRO_CSV_BYTES + 1
    oversized_upload = _BoundedFakeUploadFile(b"A" * (5 * 1024 * 1024), filename="big.csv")
    with pytest.raises(HTTPException) as exc_big:
        _run_coro_sync(
            evaluate_pro(
                file=oversized_upload,
                ev_model_id="mg_zs_ev",
                city_climate="moderate",
                driving_mix="mixed",
                fast_charging_pct="30.0",
                age_years="3.0",
                odometer_km="45000.0",
                seller_asking_price=None,
                simulated_fast_charging_pct=None,
            )
        )
    assert exc_big.value.status_code == 400
    assert oversized_upload.read_sizes == [MAX_PRO_CSV_BYTES + 1]

    # Invalid optional float form field sanitizes echoed XSS/formula token
    valid_upload = _BoundedFakeUploadFile(_make_csv_bytes(3), filename="ok.csv")
    with pytest.raises(HTTPException) as exc_opt:
        _run_coro_sync(
            evaluate_pro(
                file=valid_upload,
                ev_model_id="mg_zs_ev",
                city_climate="moderate",
                driving_mix="mixed",
                fast_charging_pct="30.0",
                age_years="3.0",
                odometer_km="45000.0",
                seller_asking_price="<script>alert(1)</script>",
                simulated_fast_charging_pct=None,
            )
        )
    assert exc_opt.value.status_code == 422
    assert "<script>" not in exc_opt.value.detail


def test_evaluate_pro_sanitizes_required_numeric_form_error_tokens() -> None:
    """Regression probe: required Pro form float errors must sanitize echoed tokens like _parse_optional_float."""
    evaluate_pro = _get_endpoint_fn("/api/v1/evaluate/pro")
    for field_kwargs in (
        {"fast_charging_pct": "<script>alert(1)</script>"},
        {"age_years": "=CMD|'calc'!A0"},
        {"odometer_km": "<img src=x onerror=alert(1)>"},
    ):
        kwargs = {
            "file": _BoundedFakeUploadFile(_make_csv_bytes(3), filename="ok.csv"),
            "ev_model_id": "mg_zs_ev",
            "city_climate": "moderate",
            "driving_mix": "mixed",
            "fast_charging_pct": "30.0",
            "age_years": "3.0",
            "odometer_km": "45000.0",
            "seller_asking_price": None,
            "simulated_fast_charging_pct": None,
            **field_kwargs,
        }
        with pytest.raises(HTTPException) as exc_req:
            _run_coro_sync(evaluate_pro(**kwargs))
        assert exc_req.value.status_code == 422
        assert "<script>" not in exc_req.value.detail
        assert "<img" not in exc_req.value.detail
        assert "=CMD" not in exc_req.value.detail


# ---------------------------------------------------------------------------
# 4. Frontend DOM XSS & Deserialization Safety Probes
# ---------------------------------------------------------------------------


def test_frontend_xss_sinks_and_safe_dom_patterns() -> None:
    app_js = (FRONTEND_DIR / "app.js").read_text(encoding="utf-8")
    index_html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")

    for sink in ("innerHTML", "outerHTML", "document.write", "insertAdjacentHTML", "eval(", "new Function"):
        assert sink not in app_js, f"Unsafe DOM/JS sink {sink!r} found in frontend/app.js"
        assert sink not in index_html, f"Unsafe DOM/JS sink {sink!r} found in frontend/index.html"

    # No inline event handlers or javascript: URLs in HTML
    assert not re.search(r"\bon(?:click|load|error|mouseover|submit|change)\s*=", index_html, re.IGNORECASE)
    assert "javascript:" not in index_html.lower()
    assert "javascript:" not in app_js.lower()


def test_inference_uses_fixed_internal_bundle_path() -> None:
    assert ml_inference.DEFAULT_BUNDLE_PATH == PROJECT_ROOT / "models" / "soh_bundle.joblib"
    app_py = (SRC_DIR / "api" / "app.py").read_text(encoding="utf-8")
    assert "joblib.load" not in app_py
    assert "bundle_path=" not in app_py


def test_security_headers_middleware_sets_hardening_headers() -> None:
    assert len(app.user_middleware) >= 1
    dispatch_fn = app.user_middleware[0].kwargs["dispatch"]

    async def _fake_call_next(_request: Any) -> Response:
        return Response("ok")

    resp = _run_coro_sync(dispatch_fn(None, _fake_call_next))
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "no-referrer"
