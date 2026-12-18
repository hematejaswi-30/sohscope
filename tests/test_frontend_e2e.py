"""E2E tests for SoHScope React + Vite Frontend & FastAPI application."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from sohscope.api.app import app  # noqa: E402

FRONTEND_DIR = PROJECT_ROOT / "frontend"
FRONTEND_DIST_DIR = FRONTEND_DIR / "dist"
SAMPLE_CSV_PATH = PROJECT_ROOT / "data" / "samples" / "sample_pro_telemetry.csv"


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def test_frontend_dist_routes_and_assets(client: TestClient) -> None:
    assert (FRONTEND_DIST_DIR / "index.html").is_file(), "Missing built frontend/dist/index.html"

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["ok"] is True
    assert r_health.json()["model_loaded"] is True

    r_index = client.get("/")
    assert r_index.status_code == 200
    html = r_index.text
    assert '<div id="root"></div>' in html

    js_matches = re.findall(r'src="(/assets/[^"]+\.js)"', html)
    css_matches = re.findall(r'href="(/assets/[^"]+\.css)"', html)
    assert js_matches, "Expected Vite JS bundle in dist/index.html"
    assert css_matches, "Expected Vite CSS bundle in dist/index.html"

    r_js = client.get(js_matches[0])
    assert r_js.status_code == 200
    assert "SoHScope" in r_js.text

    r_css = client.get(css_matches[0])
    assert r_css.status_code == 200
    assert "tabular-nums" in r_css.text
    assert "@media print" in r_css.text

    r_cat = client.get("/api/v1/catalog")
    assert r_cat.status_code == 200
    cat = r_cat.json()
    assert len(cat["presets"]) >= 3

    r_sample = client.get("/api/v1/pro/sample-csv")
    assert r_sample.status_code == 200
    assert "cycle_index,discharge_duration_min" in r_sample.text


def test_frontend_typescript_typecheck() -> None:
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    res = subprocess.run(
        [npm_cmd, "exec", "tsc", "--", "--noEmit"],
        cwd=str(FRONTEND_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"TypeScript check failed:\n{res.stdout}\n{res.stderr}"


def test_live_api_end_to_end(client: TestClient) -> None:
    # 1. Buyer evaluation with evidence & habit simulation
    r_buyer = client.post(
        "/api/v1/evaluate/buyer",
        json={
            "ev_model_id": "tata_nexon_ev_lr",
            "age_years": 3.0,
            "odometer_km": 58000,
            "fast_charging_pct": 65,
            "city_climate": "hot_humid",
            "driving_mix": "highway_heavy",
            "seller_asking_price": 1228000,
            "simulated_fast_charging_pct": 20,
            "evidence_items": [
                {
                    "evidence_type": "charging_session",
                    "kwh_added": 22.0,
                    "soc_start": 20,
                    "soc_end": 80,
                    "charger_type": "DC",
                    "energy_measured_at": "charger",
                }
            ],
        },
    )
    assert r_buyer.status_code == 200
    buyer_data = r_buyer.json()
    assert buyer_data["mode"] == "buyer"
    assert buyer_data["evidence_fusion"]["evidence_applied"] is True
    assert buyer_data["simulated_forecast"] is not None
    assert buyer_data["valuation"]["currency"] == "INR"
    assert buyer_data["passport"]["assessment_id"].startswith("SOHSCOPE-")

    # 2. Pro Mode CSV evaluation
    csv_bytes = SAMPLE_CSV_PATH.read_bytes()
    r_pro = client.post(
        "/api/v1/evaluate/pro",
        files={"file": ("sample_pro_telemetry.csv", csv_bytes, "text/csv")},
        data={
            "ev_model_id": "mg_zs_ev",
            "city_climate": "moderate",
            "driving_mix": "mixed",
            "age_years": "3.0",
            "odometer_km": "45000",
            "fast_charging_pct": "30",
        },
    )
    assert r_pro.status_code == 200
    pro_data = r_pro.json()
    assert pro_data["mode"] == "pro"
    assert pro_data["pro_telemetry"]["row_count"] >= 3
