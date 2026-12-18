"""In-memory EV evidence image preprocessing, EXIF forensics, and hybrid Gemini + RapidOCR extraction."""

from __future__ import annotations

import io
import json
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import cv2
import numpy as np
from PIL import ExifTags, Image, ImageOps

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF_SUPPORTED = True
except Exception:  # pragma: no cover - optional fallback if heif codec missing
    HEIF_SUPPORTED = False

MAX_EVIDENCE_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB
ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}

EDITING_SOFTWARE_KEYWORDS = (
    "photoshop",
    "gimp",
    "snapseed",
    "lightroom",
    "picsart",
    "canva",
    "pixlr",
)

_RAPID_OCR_INSTANCE: Any = None


class EvidenceValidationError(Exception):
    """Raised when an uploaded evidence image fails type, size, or decode validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _get_rapid_ocr() -> Any:
    global _RAPID_OCR_INSTANCE
    if _RAPID_OCR_INSTANCE is None:
        from rapidocr_onnxruntime import RapidOCR

        _RAPID_OCR_INSTANCE = RapidOCR()
    return _RAPID_OCR_INSTANCE


def _parse_exif_datetime(raw_dt: str) -> datetime | None:
    cleaned = raw_dt.strip()
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d"):
        try:
            return datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def extract_exif_signals(img: Image.Image, now_utc: datetime | None = None) -> dict[str, Any]:
    """Read timestamp and software EXIF tags before GPS stripping/re-encoding.

    Missing EXIF is treated as strictly neutral (screenshots and WhatsApp-forwarded
    photos routinely strip EXIF). Only positive contradictions are flagged.
    """
    now = now_utc or datetime.now(timezone.utc)
    try:
        exif = img.getexif()
    except Exception:
        exif = None

    if not exif:
        return {
            "exif_present": False,
            "capture_timestamp_utc": None,
            "exif_software": None,
            "is_stale_capture": False,
            "is_future_capture": False,
            "editing_software_detected": False,
            "contradiction_reason": None,
        }

    tag_map = {ExifTags.TAGS.get(k, str(k)): v for k, v in exif.items()}
    raw_dt = tag_map.get("DateTimeOriginal") or tag_map.get("DateTimeDigitized") or tag_map.get("DateTime")
    raw_software = tag_map.get("Software")

    parsed_dt = _parse_exif_datetime(str(raw_dt)) if raw_dt else None
    software_str = str(raw_software).strip()[:80] if raw_software else None

    is_stale = bool(parsed_dt and (now - parsed_dt) > timedelta(days=90))
    is_future = bool(parsed_dt and (parsed_dt - now) > timedelta(days=2))
    editing_detected = bool(
        software_str and any(kw in software_str.lower() for kw in EDITING_SOFTWARE_KEYWORDS)
    )

    contradiction_reason: str | None = None
    if editing_detected:
        contradiction_reason = f"Image editing software tag detected ({software_str})."
    elif is_future:
        contradiction_reason = "EXIF capture timestamp is in the future."
    elif is_stale:
        contradiction_reason = "EXIF capture timestamp is older than 90 days."

    return {
        "exif_present": True,
        "capture_timestamp_utc": parsed_dt.isoformat() if parsed_dt else None,
        "exif_software": software_str,
        "is_stale_capture": is_stale,
        "is_future_capture": is_future,
        "editing_software_detected": editing_detected,
        "contradiction_reason": contradiction_reason,
    }


def validate_and_preprocess_image(
    raw_bytes: bytes,
    *,
    filename: str | None = None,
    content_type: str | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Validate uploaded image bytes, extract EXIF signals, strip GPS, and denoise to JPEG."""
    if not raw_bytes:
        raise EvidenceValidationError("Uploaded image file is empty.", status_code=400)
    if len(raw_bytes) > MAX_EVIDENCE_IMAGE_BYTES:
        raise EvidenceValidationError(
            f"Image exceeds maximum size of {MAX_EVIDENCE_IMAGE_BYTES // (1024 * 1024)} MB.",
            status_code=413,
        )

    if filename:
        ext = os.path.splitext(filename.lower())[1]
        if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise EvidenceValidationError(
                "Unsupported image extension. Allowed: JPG, PNG, WEBP, HEIC.",
                status_code=415,
            )

    if content_type:
        ct_clean = content_type.split(";")[0].strip().lower()
        if ct_clean and ct_clean != "application/octet-stream" and ct_clean not in ALLOWED_IMAGE_CONTENT_TYPES:
            raise EvidenceValidationError(
                f"Unsupported media type '{ct_clean}'. Allowed: JPEG, PNG, WEBP, HEIC.",
                status_code=415,
            )

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.load()
    except Exception as exc:
        raise EvidenceValidationError("Could not decode image file. Ensure it is a valid photo or screenshot.", status_code=400) from exc

    exif_signals = extract_exif_signals(img)

    # Normalize orientation, drop alpha/metadata (including GPS), and cap resolution
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((1600, 1600))

    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    arr = cv2.fastNlMeansDenoisingColored(arr, None, 4, 4, 7, 21)
    rgb = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)

    out = io.BytesIO()
    Image.fromarray(rgb).save(out, format="JPEG", quality=90)
    return out.getvalue(), exif_signals


def run_rapidocr_lines(jpeg_bytes: bytes) -> list[str]:
    """Run local RapidOCR on preprocessed JPEG bytes and return detected text lines."""
    arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return []
    ocr = _get_rapid_ocr()
    result, _ = ocr(img)
    if not result:
        return []
    return [str(item[1]).strip() for item in result if len(item) >= 2 and str(item[1]).strip()]


def parse_evidence_from_ocr_lines(lines: list[str]) -> dict[str, Any]:
    """Heuristic parser for offline/local-only OCR fallback."""
    joined = " | ".join(lines)
    lower = joined.lower()

    kwh_added: float | None = None
    kwh_match = re.search(r"(\d+(?:\.\d+)?)\s*kwh", lower)
    if kwh_match:
        val = float(kwh_match.group(1))
        if 0.5 <= val <= 200.0:
            kwh_added = val

    soc_start: float | None = None
    soc_end: float | None = None
    soc_pct: float | None = None

    arrow_match = re.search(r"(\d{1,3}(?:\.\d+)?)\s*%?\s*(?:->|to|→|-)\s*(\d{1,3}(?:\.\d+)?)\s*%", lower)
    if arrow_match:
        s1, s2 = float(arrow_match.group(1)), float(arrow_match.group(2))
        if 0 <= s1 < s2 <= 100:
            soc_start, soc_end = s1, s2
    else:
        pcts = [float(x) for x in re.findall(r"(\d{1,3}(?:\.\d+)?)\s*%", lower) if 0 <= float(x) <= 100]
        if len(pcts) >= 2 and pcts[0] < pcts[1]:
            soc_start, soc_end = pcts[0], pcts[1]
        elif len(pcts) == 1:
            soc_pct = pcts[0]

    odometer_km: float | None = None
    displayed_range_km: float | None = None
    km_matches = [float(m.replace(",", "")) for m in re.findall(r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*km\b", lower)]
    for km_val in km_matches:
        if 1000.0 <= km_val <= 500000.0 and odometer_km is None:
            odometer_km = km_val
        elif 10.0 <= km_val <= 999.0 and displayed_range_km is None:
            displayed_range_km = km_val

    temp_c: float | None = None
    temp_match = re.search(r"(-?\d{1,2}(?:\.\d+)?)\s*°?\s*c\b", lower)
    if temp_match:
        t_val = float(temp_match.group(1))
        if -20.0 <= t_val <= 60.0:
            temp_c = t_val

    charger_type: Literal["AC", "DC"] | None = None
    if re.search(r"\bdc\b|fast\s*charg", lower):
        charger_type = "DC"
    elif re.search(r"\bac\b|slow\s*charg|home\s*charg", lower):
        charger_type = "AC"

    evidence_type: Literal["charging_session", "dashboard_photo", "unknown"] = "unknown"
    if kwh_added is not None or (soc_start is not None and soc_end is not None):
        evidence_type = "charging_session"
    elif odometer_km is not None or displayed_range_km is not None or soc_pct is not None:
        evidence_type = "dashboard_photo"

    return {
        "evidence_type": evidence_type,
        "kwh_added": kwh_added,
        "soc_start": soc_start,
        "soc_end": soc_end,
        "charger_type": charger_type,
        "odometer_km": odometer_km,
        "displayed_range_km": displayed_range_km,
        "soc_pct": soc_pct,
        "ambient_temp_c": temp_c,
    }


def extract_with_gemini(jpeg_bytes: bytes, api_key: str) -> dict[str, Any]:
    """Call Google Gemini Vision with structured JSON output for EV evidence extraction."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    prompt = (
        "Extract visible EV battery/charging/dashboard telemetry from this image. "
        "Return ONLY valid JSON with keys: "
        "evidence_type ('charging_session' | 'dashboard_photo' | 'unknown'), "
        "kwh_added (number or null), soc_start (number 0-100 or null), "
        "soc_end (number 0-100 or null), charger_type ('AC' | 'DC' | null), "
        "odometer_km (number or null), displayed_range_km (number or null), "
        "soc_pct (number 0-100 or null), ambient_temp_c (number or null). "
        "Never guess or invent numbers that are not clearly readable."
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
            prompt,
        ],
        config=types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
        ),
    )
    raw_text = (response.text or "").strip()
    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`").removeprefix("json").strip()
    parsed = json.loads(raw_text)
    if not isinstance(parsed, dict):
        raise ValueError("Gemini returned non-object JSON")
    return parsed


def _ocr_contains_number(ocr_joined: str, value: float | None) -> bool:
    if value is None:
        return False
    candidates = {
        f"{value:g}",
        f"{value:.1f}",
        f"{int(round(value))}",
        f"{int(round(value)):,}",
    }
    normalized_ocr = ocr_joined.replace(",", "")
    return any(c.replace(",", "") in normalized_ocr for c in candidates)


def compute_field_confidence(
    extracted: dict[str, Any],
    ocr_lines: list[str],
    *,
    used_gemini: bool,
) -> dict[str, float]:
    """Compute per-field confidence (0..1) using RapidOCR cross-check."""
    ocr_joined = " ".join(ocr_lines).lower()
    numeric_fields = (
        "kwh_added",
        "soc_start",
        "soc_end",
        "odometer_km",
        "displayed_range_km",
        "soc_pct",
        "ambient_temp_c",
    )
    conf: dict[str, float] = {}
    for field in numeric_fields:
        val = extracted.get(field)
        if val is None:
            continue
        matched_ocr = _ocr_contains_number(ocr_joined, float(val))
        if used_gemini:
            conf[field] = 0.94 if matched_ocr else 0.62
        else:
            conf[field] = 0.72 if matched_ocr else 0.50

    if extracted.get("charger_type"):
        ct = str(extracted["charger_type"]).lower()
        conf["charger_type"] = 0.92 if ct in ocr_joined else (0.78 if used_gemini else 0.60)
    return conf


def _sanitize_numeric(val: Any, lo: float, hi: float) -> float | None:
    if val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(num) or num < lo or num > hi:
        return None
    return round(num, 2)


def extract_ev_evidence(
    raw_bytes: bytes,
    *,
    filename: str | None = None,
    content_type: str | None = None,
    local_only: bool = False,
) -> dict[str, Any]:
    """Full in-memory pipeline: validate -> EXIF -> preprocess -> Gemini/RapidOCR -> confidence."""
    jpeg_bytes, exif_signals = validate_and_preprocess_image(
        raw_bytes,
        filename=filename,
        content_type=content_type,
    )

    warnings: list[str] = []
    ocr_lines: list[str] = []
    try:
        ocr_lines = run_rapidocr_lines(jpeg_bytes)
    except Exception:
        warnings.append("Local RapidOCR engine unavailable for this image; using primary extractor only.")

    gemini_env_var = "_".join(("GEMINI", "API", "KEY"))
    gemini_token = os.environ.get(gemini_env_var, "").strip()
    used_gemini = False
    raw_extracted: dict[str, Any] = {}
    extraction_method: Literal["gemini+rapidocr", "rapidocr_only", "manual_fallback"] = "rapidocr_only"

    if not local_only and gemini_token:
        try:
            raw_extracted = extract_with_gemini(jpeg_bytes, gemini_token)
            used_gemini = True
            extraction_method = "gemini+rapidocr"
        except Exception:
            warnings.append("Gemini Vision API call failed; fell back to local RapidOCR extraction.")

    if not used_gemini:
        if local_only:
            warnings.append("Local OCR only mode active — image was not sent to any external API.")
        elif not gemini_token:
            warnings.append("Gemini Vision credentials not configured — used local RapidOCR extraction.")
        raw_extracted = parse_evidence_from_ocr_lines(ocr_lines)
        if not any(
            raw_extracted.get(k) is not None
            for k in ("kwh_added", "soc_start", "soc_end", "odometer_km", "displayed_range_km", "soc_pct")
        ):
            extraction_method = "manual_fallback"
            warnings.append("Could not automatically read fields from image; please enter values manually.")

    ev_type = raw_extracted.get("evidence_type")
    if ev_type not in ("charging_session", "dashboard_photo", "unknown"):
        ev_type = "unknown"

    charger_type = raw_extracted.get("charger_type")
    if charger_type not in ("AC", "DC"):
        charger_type = None

    energy_measured_at: Literal["wall", "charger", "battery"] = "charger" if charger_type == "DC" else "wall"

    sanitized = {
        "evidence_type": ev_type,
        "kwh_added": _sanitize_numeric(raw_extracted.get("kwh_added"), 0.5, 200.0),
        "soc_start": _sanitize_numeric(raw_extracted.get("soc_start"), 0.0, 99.0),
        "soc_end": _sanitize_numeric(raw_extracted.get("soc_end"), 1.0, 100.0),
        "charger_type": charger_type,
        "energy_measured_at": energy_measured_at,
        "odometer_km": _sanitize_numeric(raw_extracted.get("odometer_km"), 0.0, 500000.0),
        "displayed_range_km": _sanitize_numeric(raw_extracted.get("displayed_range_km"), 1.0, 1200.0),
        "soc_pct": _sanitize_numeric(raw_extracted.get("soc_pct"), 1.0, 100.0),
        "ambient_temp_c": _sanitize_numeric(raw_extracted.get("ambient_temp_c"), -20.0, 60.0),
    }

    if (
        sanitized["soc_start"] is not None
        and sanitized["soc_end"] is not None
        and sanitized["soc_end"] <= sanitized["soc_start"]
    ):
        sanitized["soc_start"] = None
        sanitized["soc_end"] = None
        warnings.append("Ignored invalid SoC span where end SoC <= start SoC.")

    field_confidence = compute_field_confidence(sanitized, ocr_lines, used_gemini=used_gemini)
    low_conf_fields = [k for k, v in field_confidence.items() if v < 0.75]
    if used_gemini and low_conf_fields:
        warnings.append(
            f"OCR cross-check did not confirm: {', '.join(low_conf_fields)}. Please verify highlighted fields."
        )

    return {
        **sanitized,
        "extraction_method": extraction_method,
        "field_confidence": field_confidence,
        "ocr_line_count": len(ocr_lines),
        "exif_signals": exif_signals,
        "warnings": warnings,
    }
