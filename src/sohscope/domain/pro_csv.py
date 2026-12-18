"""Strict UTF-8 Pro Mode CSV validator, security sanitizer, and ML feature extractor."""

from __future__ import annotations

import csv
import hashlib
import html
import io
import math
from dataclasses import dataclass
from typing import Any, Final

import pandas as pd

from sohscope.ml.features import FEATURE_COLUMNS

MAX_PRO_CSV_BYTES: Final[int] = 2_097_152  # 2 MB
MIN_PRO_CSV_ROWS: Final[int] = 3
MAX_PRO_CSV_ROWS: Final[int] = 5000
MAX_PRO_CSV_COLUMNS: Final[int] = 32

REQUIRED_PRO_COLUMNS: Final[list[str]] = [
    "cycle_index",
    "discharge_duration_min",
    "voltage_mean_v",
    "voltage_std_v",
    "temp_mean_c",
    "temp_peak_c",
    "delta_temp_c",
    "voltage_slope",
]

COLUMN_BOUNDS: Final[dict[str, tuple[float, float]]] = {
    "cycle_index": (1.0, 10000.0),
    "discharge_duration_min": (15.0, 90.0),
    "voltage_mean_v": (2.80, 4.25),
    "voltage_std_v": (0.02, 0.60),
    "temp_mean_c": (5.0, 65.0),
    "temp_peak_c": (5.0, 75.0),
    "delta_temp_c": (0.0, 35.0),
    "voltage_slope": (-2.50, 0.05),
}

FORMULA_PREFIXES: Final[tuple[str, ...]] = ("=", "+", "-", "@", "\t", "\r")


class ProCSVValidationError(ValueError):
    """Raised when uploaded Pro Mode telemetry CSV violates schema or security constraints."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class ParsedProCSV:
    feature_row: dict[str, float]
    pro_telemetry: dict[str, Any]
    telemetry_digest: str
    cycle_scale: float


def sanitize_error_token(value: str, max_len: int = 48) -> str:
    """Escape and strip formula-injection prefixes and control characters before echoing in 4xx errors."""
    cleaned = "".join(ch if ch.isprintable() and ch not in ("\r", "\n", "\t") else " " for ch in str(value))
    cleaned = cleaned.strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len] + "..."
    if cleaned.startswith(FORMULA_PREFIXES):
        cleaned = "'" + cleaned
    return html.escape(cleaned, quote=True)


def _is_finite_float_str(text: str) -> tuple[bool, float]:
    stripped = text.strip()
    if not stripped:
        return False, 0.0
    try:
        val = float(stripped)
    except ValueError:
        return False, 0.0
    if not math.isfinite(val):
        return False, 0.0
    return True, val


def _check_optional_cell_safe(raw_cell: str, row_num: int, col_name: str) -> None:
    """Reject formula-injection payloads in non-numeric/optional CSV cells."""
    if raw_cell == "":
        return
    stripped = raw_cell.strip()
    if stripped == "":
        return
    is_num, _ = _is_finite_float_str(stripped)
    if is_num:
        # Reject leading '+' on numeric strings only if malformed; valid negative floats are fine.
        return
    if raw_cell.startswith(FORMULA_PREFIXES) or stripped.startswith(FORMULA_PREFIXES):
        safe_col = sanitize_error_token(col_name)
        raise ProCSVValidationError(
            f"Row {row_num}, column '{safe_col}': disallowed formula-like text prefix.",
            status_code=422,
        )


def parse_and_validate_pro_csv(
    raw_bytes: bytes,
    filename: str | None = None,
) -> ParsedProCSV:
    """Validate uploaded CSV bytes strictly and extract ML features + telemetry series."""
    if filename is not None and filename.strip() != "":
        if not filename.strip().lower().endswith(".csv"):
            raise ProCSVValidationError(
                "Invalid file extension: uploaded telemetry file must end with '.csv'.",
                status_code=400,
            )

    if len(raw_bytes) == 0:
        raise ProCSVValidationError("Uploaded CSV file is empty (0 bytes).", status_code=400)

    if len(raw_bytes) > MAX_PRO_CSV_BYTES:
        raise ProCSVValidationError(
            f"Uploaded CSV exceeds maximum allowed size of {MAX_PRO_CSV_BYTES} bytes (2 MB).",
            status_code=400,
        )

    try:
        decoded_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ProCSVValidationError(
            f"Uploaded file is not valid UTF-8 text (byte offset {exc.start}).",
            status_code=400,
        ) from exc

    if not decoded_text.strip():
        raise ProCSVValidationError("Uploaded CSV contains no header or data rows.", status_code=400)

    try:
        reader = csv.reader(io.StringIO(decoded_text, newline=""))
        all_rows = list(reader)
    except csv.Error as exc:
        raise ProCSVValidationError(f"Malformed CSV syntax: {sanitize_error_token(str(exc))}", status_code=400) from exc

    if not all_rows:
        raise ProCSVValidationError("Uploaded CSV contains no header row.", status_code=400)

    header = all_rows[0]
    if len(header) == 0:
        raise ProCSVValidationError("CSV header row is empty.", status_code=400)

    if len(header) > MAX_PRO_CSV_COLUMNS:
        raise ProCSVValidationError(
            f"CSV header has {len(header)} columns, exceeding the maximum limit of {MAX_PRO_CSV_COLUMNS}.",
            status_code=422,
        )

    seen_headers: set[str] = set()
    duplicates: list[str] = []
    for col in header:
        if col in seen_headers and col not in duplicates:
            duplicates.append(col)
        seen_headers.add(col)
    if duplicates:
        dup_str = ", ".join(f"'{sanitize_error_token(d)}'" for d in duplicates)
        raise ProCSVValidationError(
            f"Duplicate column names are not allowed in CSV header: {dup_str}.",
            status_code=422,
        )

    missing_cols = [col for col in REQUIRED_PRO_COLUMNS if col not in header]
    if missing_cols:
        missing_str = ", ".join(f"'{col}'" for col in missing_cols)
        raise ProCSVValidationError(
            f"Missing required CSV columns: {missing_str}.",
            status_code=422,
        )

    data_rows = all_rows[1:]
    # Strip trailing completely blank line(s) only if someone saved with extra empty newline?
    # csv.reader yields [] for blank lines inside/at end; reject blank intermediate rows cleanly below
    while data_rows and len(data_rows[-1]) == 0:
        data_rows.pop()

    if len(data_rows) < MIN_PRO_CSV_ROWS:
        raise ProCSVValidationError(
            f"CSV must contain at least {MIN_PRO_CSV_ROWS} data rows (found {len(data_rows)}).",
            status_code=422,
        )
    if len(data_rows) > MAX_PRO_CSV_ROWS:
        raise ProCSVValidationError(
            f"CSV contains {len(data_rows)} rows, exceeding maximum limit of {MAX_PRO_CSV_ROWS} rows.",
            status_code=422,
        )

    expected_width = len(header)
    col_index = {name: idx for idx, name in enumerate(header)}
    optional_indices = [
        (idx, name) for idx, name in enumerate(header) if name not in COLUMN_BOUNDS
    ]

    parsed_records: list[dict[str, float]] = []
    prev_cycle: int | None = None

    for row_idx, row in enumerate(data_rows, start=1):
        if len(row) != expected_width:
            raise ProCSVValidationError(
                f"Row {row_idx}: expected {expected_width} columns matching header, found {len(row)}.",
                status_code=422,
            )

        for opt_idx, opt_name in optional_indices:
            _check_optional_cell_safe(row[opt_idx], row_idx, opt_name)

        record: dict[str, float] = {}
        for col in REQUIRED_PRO_COLUMNS:
            raw_val = row[col_index[col]]
            ok, num_val = _is_finite_float_str(raw_val)
            if not ok:
                safe_val = sanitize_error_token(raw_val)
                raise ProCSVValidationError(
                    f"Row {row_idx}, column '{col}': expected finite numeric value, got '{safe_val}'.",
                    status_code=422,
                )

            low, high = COLUMN_BOUNDS[col]
            if col == "cycle_index":
                if not num_val.is_integer():
                    raise ProCSVValidationError(
                        f"Row {row_idx}, column 'cycle_index': must be an integer (got {num_val}).",
                        status_code=422,
                    )
                cyc_int = int(num_val)
                if cyc_int < int(low) or cyc_int > int(high):
                    raise ProCSVValidationError(
                        f"Row {row_idx}, column 'cycle_index': value {cyc_int} is outside allowed bounds [{int(low)}, {int(high)}].",
                        status_code=422,
                    )
                if prev_cycle is not None and cyc_int < prev_cycle:
                    raise ProCSVValidationError(
                        f"Row {row_idx}, column 'cycle_index': value {cyc_int} must be monotonically non-decreasing (previous was {prev_cycle}).",
                        status_code=422,
                    )
                prev_cycle = cyc_int
                record[col] = float(cyc_int)
            else:
                if num_val < low or num_val > high:
                    raise ProCSVValidationError(
                        f"Row {row_idx}, column '{col}': value {num_val} is outside physical bounds [{low}, {high}].",
                        status_code=422,
                    )
                record[col] = float(num_val)

        if record["temp_peak_c"] < record["temp_mean_c"]:
            raise ProCSVValidationError(
                f"Row {row_idx}: 'temp_peak_c' ({record['temp_peak_c']}) must be >= 'temp_mean_c' ({record['temp_mean_c']}).",
                status_code=422,
            )

        parsed_records.append(record)

    # Load validated records through pandas DataFrame for clean series/smoothing operations
    df = pd.DataFrame(parsed_records, columns=REQUIRED_PRO_COLUMNS)

    last_cycle = int(df["cycle_index"].iloc[-1])
    max_cycle = int(df["cycle_index"].max())
    cycle_scale = 8000.0 if max_cycle > 300 else 168.0
    cycle_progress = round(min(1.5, max(0.01, last_cycle / cycle_scale)), 4)

    tail = df.tail(min(3, len(df)))
    feature_row = {
        "cycle_progress": float(cycle_progress),
        "discharge_duration_min": round(float(df["discharge_duration_min"].iloc[-1]), 4),
        "voltage_mean_v": round(float(tail["voltage_mean_v"].mean()), 4),
        "voltage_std_v": round(float(tail["voltage_std_v"].mean()), 4),
        "temp_mean_c": round(float(tail["temp_mean_c"].mean()), 3),
        "temp_peak_c": round(float(tail["temp_peak_c"].mean()), 3),
        "delta_temp_c": round(float(tail["delta_temp_c"].mean()), 3),
        "voltage_slope": round(float(tail["voltage_slope"].mean()), 4),
    }
    ordered_features = {col: feature_row[col] for col in FEATURE_COLUMNS}

    pro_telemetry = {
        "row_count": int(len(df)),
        "cycle_indices": [int(v) for v in df["cycle_index"].tolist()],
        "discharge_duration_min": [round(float(v), 3) for v in df["discharge_duration_min"].tolist()],
        "voltage_mean_v": [round(float(v), 4) for v in df["voltage_mean_v"].tolist()],
        "temp_peak_c": [round(float(v), 2) for v in df["temp_peak_c"].tolist()],
        "voltage_slope": [round(float(v), 4) for v in df["voltage_slope"].tolist()],
    }

    canonical_csv = df.to_csv(index=False, float_format="%.6g")
    telemetry_digest = hashlib.sha256(canonical_csv.encode("utf-8")).hexdigest()

    return ParsedProCSV(
        feature_row=ordered_features,
        pro_telemetry=pro_telemetry,
        telemetry_digest=telemetry_digest,
        cycle_scale=cycle_scale,
    )
