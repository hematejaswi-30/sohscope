"""FastAPI application for SoHScope (Buyer Mode, Pro Mode CSV Lab, Catalog, and Static UI)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from sohscope.api.schemas import (
    BuyerEvaluateRequest,
    CatalogResponse,
    EvaluateResponse,
    EvidenceExtractResponse,
    HealthResponse,
    ProFormParams,
)
from sohscope.domain.catalog import (
    CLIMATES_LIST,
    DEMO_PRESETS,
    DRIVING_MIXES_LIST,
    EV_MODELS_LIST,
    PRO_CSV_SCHEMA,
    get_climate,
    get_driving_mix,
    get_ev_model,
)
from sohscope.domain.evidence import (
    MAX_EVIDENCE_IMAGE_BYTES,
    EvidenceValidationError,
    extract_ev_evidence,
)
from sohscope.domain.mapper import compute_proxy_margin_pct, map_buyer_to_features
from sohscope.domain.physics import compute_range_analysis, compute_warranty_forecast
from sohscope.domain.pro_csv import (
    MAX_PRO_CSV_BYTES,
    ProCSVValidationError,
    parse_and_validate_pro_csv,
    sanitize_error_token,
)
from sohscope.domain.trust import (
    compute_buyer_verdict,
    compute_seller_red_flags,
    fuse_ml_and_evidence_soh,
)
from sohscope.domain.valuation import compute_battery_passport, compute_valuation
from sohscope.ml import inference as ml_inference

APP_VERSION = "1.0.0"
PROJECT_ROOT = Path(__file__).resolve().parents[3]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
SAMPLE_CSV_PATH = PROJECT_ROOT / "data" / "samples" / "sample_pro_telemetry.csv"


def _ensure_model_loaded(app_instance: FastAPI) -> bool:
    """Load ML bundle once via lifespan or lazy fallback."""
    if getattr(app_instance.state, "model_loaded", False) and ml_inference.is_bundle_loaded():
        return True
    try:
        ml_inference.ensure_bundle_loaded()
        app_instance.state.model_loaded = True
        return True
    except FileNotFoundError:
        app_instance.state.model_loaded = False
        return False


def _parse_optional_float(raw: str | None) -> float | None:
    if raw is None:
        return None
    stripped = raw.strip()
    if stripped == "":
        return None
    try:
        return float(stripped)
    except ValueError as exc:
        safe_token = "[redacted formula token]" if stripped.startswith(("=", "+", "-", "@")) else sanitize_error_token(raw)
        raise ValueError(f"Expected numeric value, got '{safe_token}'.") from exc


def _parse_required_float(raw: str, field_name: str) -> float:
    stripped = raw.strip()
    try:
        return float(stripped)
    except ValueError as exc:
        safe_token = "[redacted formula token]" if stripped.startswith(("=", "+", "-", "@")) else sanitize_error_token(raw)
        raise ValueError(
            f"Expected numeric value for '{sanitize_error_token(field_name)}', got '{safe_token}'."
        ) from exc


def _build_evaluation_response(
    *,
    mode: str,
    ev_model_id: str,
    age_years: float,
    odometer_km: float,
    fast_charging_pct: float,
    city_climate: str,
    driving_mix: str,
    seller_asking_price: float | None,
    simulated_fast_charging_pct: float | None,
    feature_row: dict[str, float],
    proxy_margin_pct: float,
    pro_telemetry: dict[str, Any] | None = None,
    telemetry_digest: str | None = None,
    evidence_items: list[dict[str, Any]] | None = None,
) -> EvaluateResponse:
    ev = get_ev_model(ev_model_id)
    climate = get_climate(city_climate)
    driving = get_driving_mix(driving_mix)

    try:
        prediction = ml_inference.predict_soh(
            feature_row=feature_row,
            mode=mode,  # type: ignore[arg-type]
            proxy_margin_pct=proxy_margin_pct,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="ML model bundle is not available on disk. Run 'python -m sohscope.ml.train' first.",
        ) from exc

    fused = fuse_ml_and_evidence_soh(
        ev=ev,
        climate=climate,
        ml_soh_estimate=float(prediction["soh_estimate"]),
        ml_soh_lower=float(prediction["soh_lower"]),
        ml_soh_upper=float(prediction["soh_upper"]),
        evidence_items=evidence_items,
    )

    soh_estimate = float(fused["soh_estimate"])
    soh_lower = float(fused["soh_lower"])
    soh_upper = float(fused["soh_upper"])
    interval_width = float(fused["interval_width"])

    if fused["evidence_applied"]:
        posture: str = "Low" if interval_width <= 7.5 else ("Moderate" if interval_width <= 12.5 else "High")
    else:
        posture = prediction["uncertainty_posture"]

    now_utc = datetime.now(timezone.utc)
    range_analysis = compute_range_analysis(ev=ev, soh_estimate=soh_estimate, climate=climate)
    forecast = compute_warranty_forecast(
        ev=ev,
        soh_estimate=soh_estimate,
        soh_lower=soh_lower,
        soh_upper=soh_upper,
        fast_charging_pct=fast_charging_pct,
        climate=climate,
        driving=driving,
        start_dt_utc=now_utc,
    )

    simulated_forecast = None
    if simulated_fast_charging_pct is not None:
        simulated_forecast = compute_warranty_forecast(
            ev=ev,
            soh_estimate=soh_estimate,
            soh_lower=soh_lower,
            soh_upper=soh_upper,
            fast_charging_pct=simulated_fast_charging_pct,
            climate=climate,
            driving=driving,
            start_dt_utc=now_utc,
        )

    valuation = compute_valuation(
        ev=ev,
        age_years=age_years,
        odometer_km=odometer_km,
        soh_estimate=soh_estimate,
        soh_lower=soh_lower,
        soh_upper=soh_upper,
        cliff_crossed=forecast["cliff_crossed"],
        cliff_month=forecast["cliff_month"],
        seller_asking_price=seller_asking_price,
    )

    red_flags = compute_seller_red_flags(
        ev=ev,
        age_years=age_years,
        claimed_odometer_km=odometer_km,
        soh_estimate=soh_estimate,
        seller_asking_price=seller_asking_price,
        fair_resale_value=float(valuation["fair_resale_value"]),
        evidence_items=evidence_items,
        charging_sessions=fused["charging_sessions"],
        dashboard_proxies=fused["dashboard_proxies"],
    )

    buyer_verdict = compute_buyer_verdict(
        ev=ev,
        soh_estimate=soh_estimate,
        cliff_crossed=forecast["cliff_crossed"],
        cliff_month=forecast["cliff_month"],
        fair_resale_value=float(valuation["fair_resale_value"]),
        seller_asking_price=seller_asking_price,
        red_flag_score=int(red_flags["red_flag_score"]),
        evidence_applied=bool(fused["evidence_applied"]),
    )

    passport = compute_battery_passport(
        mode=mode,  # type: ignore[arg-type]
        ev=ev,
        age_years=age_years,
        odometer_km=odometer_km,
        fast_charging_pct=fast_charging_pct,
        city_climate=city_climate,
        driving_mix=driving_mix,
        soh_estimate=soh_estimate,
        cliff_crossed=forecast["cliff_crossed"],
        cliff_month=forecast["cliff_month"],
        seller_asking_price=seller_asking_price,
        telemetry_digest=telemetry_digest,
        generated_at=now_utc,
    )

    return EvaluateResponse(
        mode=mode,  # type: ignore[arg-type]
        soh_estimate=soh_estimate,
        soh_lower=soh_lower,
        soh_upper=soh_upper,
        interval_width=interval_width,
        interval_label=fused["interval_label"],
        confidence_level=float(prediction["confidence_level"]),
        uncertainty_posture=posture,  # type: ignore[arg-type]
        shap_attributions=prediction["shap_attributions"],
        range_analysis=range_analysis,
        forecast=forecast,
        simulated_forecast=simulated_forecast,
        valuation=valuation,
        passport=passport,
        pro_telemetry=pro_telemetry,
        evidence_fusion={
            "evidence_applied": fused["evidence_applied"],
            "evidence_soh_estimate": fused["evidence_soh_estimate"],
            "ml_half_width": fused["ml_half_width"],
            "merged_half_width": fused["merged_half_width"],
            "charging_sessions": fused["charging_sessions"],
            "dashboard_proxies": fused["dashboard_proxies"],
        },
        red_flags=red_flags,
        buyer_verdict=buyer_verdict,
    )


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        app_instance.state.model_loaded = False
        _ensure_model_loaded(app_instance)
        yield

    fastapi_app = FastAPI(
        title="SoHScope API",
        description="100% Software-Only Used EV Battery Health (SoH) & Real-World Range Estimator",
        version=APP_VERSION,
        lifespan=lifespan,
    )
    fastapi_app.state.model_loaded = False

    @fastapi_app.middleware("http")
    async def add_security_headers(request: Request, call_next: Any) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    dist_dir = FRONTEND_DIR / "dist"
    dist_assets_dir = dist_dir / "assets"
    if dist_assets_dir.is_dir():
        fastapi_app.mount("/assets", StaticFiles(directory=str(dist_assets_dir)), name="assets")
    if FRONTEND_DIR.is_dir():
        fastapi_app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @fastapi_app.get("/", include_in_schema=False)
    def serve_index() -> Any:
        dist_index = dist_dir / "index.html"
        if dist_index.is_file():
            return FileResponse(dist_index)
        index_path = FRONTEND_DIR / "index.html"
        if index_path.is_file():
            return FileResponse(index_path)
        return HTMLResponse(
            "<!doctype html><html><head><title>SoHScope</title></head>"
            "<body><h1>SoHScope API</h1><p>Frontend assets not mounted.</p></body></html>",
            status_code=200,
        )

    @fastapi_app.get("/health", response_model=HealthResponse)
    def health_check() -> HealthResponse:
        loaded = _ensure_model_loaded(fastapi_app)
        return HealthResponse(ok=True, model_loaded=loaded, version=APP_VERSION)

    @fastapi_app.get("/api/v1/catalog", response_model=CatalogResponse)
    def get_catalog() -> CatalogResponse:
        return CatalogResponse(
            models=[ev.to_dict() for ev in EV_MODELS_LIST],
            climates=[c.to_dict() for c in CLIMATES_LIST],
            driving_mixes=[d.to_dict() for d in DRIVING_MIXES_LIST],
            presets=[p.to_dict() for p in DEMO_PRESETS],
            pro_csv_schema=PRO_CSV_SCHEMA,
        )

    @fastapi_app.get("/api/v1/pro/sample-csv")
    def download_sample_pro_csv() -> FileResponse:
        if not SAMPLE_CSV_PATH.is_file():
            raise HTTPException(status_code=404, detail="Sample Pro Mode CSV not found.")
        return FileResponse(
            path=SAMPLE_CSV_PATH,
            media_type="text/csv; charset=utf-8",
            filename="sample_pro_telemetry.csv",
            headers={"Content-Disposition": 'attachment; filename="sample_pro_telemetry.csv"'},
        )

    @fastapi_app.post("/api/v1/evaluate/buyer", response_model=EvaluateResponse)
    def evaluate_buyer(payload: BuyerEvaluateRequest) -> EvaluateResponse:
        _ensure_model_loaded(fastapi_app)
        ev = get_ev_model(payload.ev_model_id)
        climate = get_climate(payload.city_climate)
        driving = get_driving_mix(payload.driving_mix)

        features = map_buyer_to_features(
            ev=ev,
            age_years=payload.age_years,
            odometer_km=payload.odometer_km,
            fast_charging_pct=payload.fast_charging_pct,
            climate=climate,
            driving=driving,
        )
        proxy_margin = compute_proxy_margin_pct(
            ev=ev,
            age_years=payload.age_years,
            odometer_km=payload.odometer_km,
        )

        return _build_evaluation_response(
            mode="buyer",
            ev_model_id=payload.ev_model_id,
            age_years=payload.age_years,
            odometer_km=payload.odometer_km,
            fast_charging_pct=payload.fast_charging_pct,
            city_climate=payload.city_climate,
            driving_mix=payload.driving_mix,
            seller_asking_price=payload.seller_asking_price,
            simulated_fast_charging_pct=payload.simulated_fast_charging_pct,
            feature_row=features,
            proxy_margin_pct=proxy_margin,
            evidence_items=[item.model_dump() for item in payload.evidence_items],
        )

    @fastapi_app.post("/api/v1/evidence/extract", response_model=EvidenceExtractResponse)
    async def extract_evidence(
        file: UploadFile = File(...),
        local_only: bool = Form(default=False),
    ) -> EvidenceExtractResponse:
        raw_bytes = await file.read(MAX_EVIDENCE_IMAGE_BYTES + 1)
        try:
            result = extract_ev_evidence(
                raw_bytes,
                filename=file.filename,
                content_type=file.content_type,
                local_only=local_only,
            )
        except EvidenceValidationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
        return EvidenceExtractResponse(**result)

    @fastapi_app.post("/api/v1/evaluate/pro", response_model=EvaluateResponse)
    async def evaluate_pro(
        file: UploadFile = File(...),
        ev_model_id: str = Form(default="mg_zs_ev"),
        city_climate: str = Form(default="moderate"),
        driving_mix: str = Form(default="mixed"),
        fast_charging_pct: str = Form(default="30.0"),
        age_years: str = Form(default="3.0"),
        odometer_km: str = Form(default="45000.0"),
        seller_asking_price: str | None = Form(default=None),
        simulated_fast_charging_pct: str | None = Form(default=None),
    ) -> EvaluateResponse:
        _ensure_model_loaded(fastapi_app)

        try:
            parsed_asking = _parse_optional_float(seller_asking_price)
            parsed_sim_fc = _parse_optional_float(simulated_fast_charging_pct)
            fc_val = _parse_required_float(fast_charging_pct, "fast_charging_pct")
            age_val = _parse_required_float(age_years, "age_years")
            odo_val = _parse_required_float(odometer_km, "odometer_km")
            params = ProFormParams(
                ev_model_id=ev_model_id,
                city_climate=city_climate,  # type: ignore[arg-type]
                driving_mix=driving_mix,  # type: ignore[arg-type]
                fast_charging_pct=fc_val,
                age_years=age_val,
                odometer_km=odo_val,
                seller_asking_price=parsed_asking,
                simulated_fast_charging_pct=parsed_sim_fc,
            )
        except ValidationError as exc:
            first_err = exc.errors()[0]
            loc = ".".join(str(x) for x in first_err.get("loc", []))
            msg = first_err.get("msg", "Invalid form parameter")
            raise HTTPException(
                status_code=422,
                detail=f"Invalid Pro Mode form field '{sanitize_error_token(loc)}': {sanitize_error_token(msg, 120)}",
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid numeric form parameter: {sanitize_error_token(str(exc), 120)}",
            ) from exc

        # Read bounded bytes (+1 byte to reject oversized files without loading arbitrary memory)
        raw_bytes = await file.read(MAX_PRO_CSV_BYTES + 1)
        try:
            parsed_csv = parse_and_validate_pro_csv(raw_bytes, filename=file.filename)
        except ProCSVValidationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

        return _build_evaluation_response(
            mode="pro",
            ev_model_id=params.ev_model_id,
            age_years=params.age_years,
            odometer_km=params.odometer_km,
            fast_charging_pct=params.fast_charging_pct,
            city_climate=params.city_climate,
            driving_mix=params.driving_mix,
            seller_asking_price=params.seller_asking_price,
            simulated_fast_charging_pct=params.simulated_fast_charging_pct,
            feature_row=parsed_csv.feature_row,
            proxy_margin_pct=0.0,
            pro_telemetry=parsed_csv.pro_telemetry,
            telemetry_digest=parsed_csv.telemetry_digest,
        )

    return fastapi_app


app = create_app()
