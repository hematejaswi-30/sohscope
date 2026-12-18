"""Genuine local dataset ingestion for NASA PCoE and Oxford Battery Degradation datasets."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import scipy.io

from sohscope.ml.features import FEATURE_COLUMNS

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"

CANONICAL_COLUMNS: list[str] = ["cell_id", "dataset_source", *FEATURE_COLUMNS, "soh_pct"]

NASA_CELL_IDS: tuple[str, ...] = ("B0005", "B0006", "B0018")
NASA_NOMINAL_CYCLE_SPAN: float = 168.0
NASA_RATED_CAPACITY_AH: float = 2.0
OXFORD_NOMINAL_CYCLE_SPAN: float = 8000.0
OXFORD_RATED_CAPACITY_MAH: float = 740.0


def load_nasa_pcoe(nasa_dir: Path | str | None = None) -> pd.DataFrame:
    """Ingest NASA PCoE discharge cycles from B0005, B0006, and B0018 .mat files."""
    base_dir = Path(nasa_dir) if nasa_dir is not None else DEFAULT_DATA_RAW_DIR / "nasa_pcoe"
    rows: list[dict[str, float | str]] = []

    for mat_cell_id in NASA_CELL_IDS:
        mat_path = base_dir / f"{mat_cell_id}.mat"
        if not mat_path.exists():
            raise FileNotFoundError(f"NASA PCoE file not found: {mat_path}")

        mat = scipy.io.loadmat(mat_path)
        cycles = mat[mat_cell_id][0, 0]["cycle"][0]
        discharge_cycles = [c for c in cycles if str(c["type"][0]) == "discharge"]

        for i, cycle in enumerate(discharge_cycles):
            data = cycle["data"][0, 0]
            v = np.asarray(data["Voltage_measured"][0], dtype=float)
            t = np.asarray(data["Temperature_measured"][0], dtype=float)
            tm = np.asarray(data["Time"][0], dtype=float)
            cap = float(np.asarray(data["Capacity"], dtype=float)[0, 0])

            mask = tm <= 120.0
            if int(np.sum(mask)) >= 2 and np.ptp(tm[mask]) > 0.0:
                voltage_slope = float(np.polyfit(tm[mask] / 60.0, v[mask], 1)[0])
            else:
                voltage_slope = -0.15

            rows.append(
                {
                    "cell_id": f"NASA_{mat_cell_id}",
                    "dataset_source": "nasa_pcoe",
                    "cycle_progress": float((i + 1) / NASA_NOMINAL_CYCLE_SPAN),
                    "discharge_duration_min": float(tm[-1] / 60.0),
                    "voltage_mean_v": float(np.mean(v)),
                    "voltage_std_v": float(np.std(v)),
                    "temp_mean_c": float(np.mean(t)),
                    "temp_peak_c": float(np.max(t)),
                    "delta_temp_c": float(np.max(t) - np.min(t)),
                    "voltage_slope": voltage_slope,
                    "soh_pct": float(np.clip(cap / NASA_RATED_CAPACITY_AH * 100.0, 0.0, 100.0)),
                }
            )

    return pd.DataFrame(rows, columns=CANONICAL_COLUMNS)


def load_oxford(oxford_csv_path: Path | str | None = None) -> pd.DataFrame:
    """Ingest Oxford Battery Degradation Dataset 1 C1dc summary features with thermal hygiene filter."""
    csv_path = (
        Path(oxford_csv_path)
        if oxford_csv_path is not None
        else DEFAULT_DATA_RAW_DIR / "oxford" / "Oxford_Battery_Summary_Features_Test=C1dc.csv"
    )
    if not csv_path.exists():
        raise FileNotFoundError(f"Oxford dataset CSV not found: {csv_path}")

    raw_df = pd.read_csv(csv_path)
    # Verified data hygiene filter: drop thermocouple dropout rows (e.g. Cell 1 Cycle 1600 T_mean=0.52 °C).
    clean_df = raw_df.loc[raw_df["T_mean"] >= 10.0].copy()

    out = pd.DataFrame(
        {
            "cell_id": "OX_" + clean_df["Cell"].astype(int).astype(str),
            "dataset_source": "oxford",
            "cycle_progress": clean_df["Cycle"].astype(float) / OXFORD_NOMINAL_CYCLE_SPAN,
            "discharge_duration_min": clean_df["t_cyc"].astype(float),
            "voltage_mean_v": clean_df["V_mean"].astype(float),
            "voltage_std_v": clean_df["V_std"].astype(float),
            "temp_mean_c": clean_df["T_mean"].astype(float),
            "temp_peak_c": clean_df["T_peak"].astype(float),
            "delta_temp_c": clean_df["dT"].astype(float),
            "voltage_slope": clean_df["Initial_V_slope"].astype(float),
            "soh_pct": np.clip(
                clean_df["q_final"].astype(float).abs() / OXFORD_RATED_CAPACITY_MAH * 100.0,
                0.0,
                100.0,
            ),
        },
        columns=CANONICAL_COLUMNS,
    )
    return out.reset_index(drop=True)


def load_unified_dataset(data_raw_dir: Path | str | None = None) -> pd.DataFrame:
    """Load and combine NASA PCoE and Oxford datasets into canonical 986-row DataFrame."""
    base_dir = Path(data_raw_dir) if data_raw_dir is not None else DEFAULT_DATA_RAW_DIR
    nasa_df = load_nasa_pcoe(base_dir / "nasa_pcoe")
    oxford_df = load_oxford(base_dir / "oxford" / "Oxford_Battery_Summary_Features_Test=C1dc.csv")
    combined = pd.concat([nasa_df, oxford_df], ignore_index=True)
    return combined.loc[:, CANONICAL_COLUMNS].reset_index(drop=True)
