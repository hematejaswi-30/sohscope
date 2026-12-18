# SoHScope — 100% Software-Only Used EV Battery Health (SoH) & Real-World Range Estimator

**SoHScope** is a **100% software-only** EV battery diagnostics, real-world range forensics, and dual-market resale valuation platform built for **Doomsnight 2026** (GDG On Campus NSEC, Tier 2 Track 04).

It requires **zero external hardware** (no OBD-II dongles, CAN bus adapters, or physical sensors). All diagnostics run locally using Python, scikit-learn / XGBoost / MAPIE conformal prediction, TreeSHAP explainability, electrochemistry-grounded range physics, and a FastAPI + static HTML5/CSS3/Vanilla JS showcase interface.

---

## Key Capabilities

- **Dual-Persona Diagnostic Modes**
  - **Buyer Mode:** Guided 6-field vehicle intake (EV model, age, odometer, DC fast-charging %, climate, driving mix) + optional seller asking price, mapped via a deterministic **Vehicle-to-Cell Mapper** into the canonical 8 cell-telemetry features with an explicit epistemic proxy margin.
  - **Pro Mode Telemetry Lab:** Strict UTF-8 CSV ingestion for cycle-level discharge telemetry, computing conformal bounds directly from measured cycler behavior without proxy inflation.
- **90% Conformal Uncertainty & Plain-English SHAP Forensics:** Uses `mapie.regression.CrossConformalRegressor` (`GroupKFold` grouped by physical cell ID, zero within-cell cycle leakage) alongside `shap.TreeExplainer` translated into mode-appropriate plain-English explanations.
- **Dashboard Lie Detector:** Compares optimistic OEM/dashboard claimed range (`ARAI`, `MIDC`, `WLTP`, `EPA`) against physics-adjusted Summer, Winter, City, and Highway real-world ranges with explicit `% Overstatement` callouts.
- **36-Month 70% Warranty Cliff & What-If Habit Simulator:** Projects 0–36 month degradation trajectories with expanding conformal intervals, flags exact 70% warranty cliff crossing months, and overlays live backend-computed What-If charging habit trajectories anchored at `m=0`.
- **Dual-Market Fair Resale Valuation & EU-Style Battery Passport:** Outputs market-calibrated fair resale values in **INR (`₹ Lakhs`)** for 8 Indian EVs and **USD (`$`)** for 7 Global EVs, a copyable Buyer Negotiation Brief, and a 1-page `@media print` Battery Passport certificate with deterministic `SOHSCOPE-YYYYMMDD-XXXXXX` Assessment IDs.

---

## Dataset Citations & Licenses

SoHScope is grounded in verified public battery degradation datasets:

1. **NASA PCoE Li-Ion Battery Aging Dataset (`data/raw/nasa_pcoe/` — `B0005.mat`, `B0006.mat`, `B0018.mat`)**
   - **Citation:** B. Saha and K. Goebel (2007). *"Battery Data Set"*, NASA Ames Prognostics Data Repository, NASA Ames Research Center, Moffett Field, CA.
   - **Source / Terms:** Public research/educational dataset from NASA Ames Prognostics Data Repository (`468` discharge cycles across 3 commercial 2.0 Ah 18650 cells tested at 24 °C with 70% EOL criterion at 1.4 Ah).
2. **Oxford Battery Degradation Dataset 1 (`data/raw/oxford/` — `Oxford_Battery_Summary_Features_Test=C1dc.csv`, `ExampleDC_C1.mat`)**
   - **Citation:** David Howey & Christoph R. Birkl (2017). *"Oxford Battery Degradation Dataset 1"*, University of Oxford Research Archive (ORA). DOI: [`10.5287/bodleian:KO2kdmYGg`](https://doi.org/10.5287/bodleian:KO2kdmYGg). Thesis: Christoph R. Birkl, *"Diagnosis and Prognosis of Degradation in Lithium-Ion Batteries"*, University of Oxford, 2017.
   - **License:** Raw Oxford dataset is licensed under the **Open Database License (ODC-ODbL 1.0)** and **Database Contents License (DbCL 1.0)**; pre-extracted 8-cell `C1dc` summary features CSV (`steviecurran/battery-prognostics-ml`) is licensed under the **MIT License** (`518` clean rows across 8 Kokam 740 mAh pouch cells after filtering a thermocouple dropout artifact at `T_mean < 10 °C`).
3. **Stanford–MIT–TRI Fast-Charging LFP Reference (Domain Mapper Reference)**
   - **Citation:** K. A. Severson, P. M. Attia, et al. (2019). *"Data-driven prediction of battery cycle life before capacity degradation"*, *Nature Energy* 4, 383–391. DOI: [`10.1038/s41560-019-0356-8`](https://doi.org/10.1038/s41560-019-0356-8).
   - **License:** **CC BY 4.0** (`data.matr.io`). Referenced for LFP cycle-life durability and fast-charge resilience multipliers in the Vehicle-to-Cell mapper (omitted from `data/raw/` due to multi-GB raw `.mat` archive size).

---

## Pro Mode CSV Schema & Validation Limits

Pro Mode (`POST /api/v1/evaluate/pro`) accepts a `.csv` file matching the **8 required case-sensitive columns** below. A ready-to-upload 12-row template is included at `data/samples/sample_pro_telemetry.csv` and downloadable via `GET /api/v1/pro/sample-csv`.

| Column | Type | Unit | Physical Bounds | Description |
|---|---|---|---:|---|
| `cycle_index` | `int` | cycles | `1 .. 10000` | Strictly positive, monotonically non-decreasing discharge cycle index |
| `discharge_duration_min` | `float` | min | `15.0 .. 90.0` | 1C-equivalent discharge duration |
| `voltage_mean_v` | `float` | V | `2.80 .. 4.25` | Mean cell discharge voltage |
| `voltage_std_v` | `float` | V | `0.02 .. 0.60` | Discharge voltage standard deviation |
| `temp_mean_c` | `float` | °C | `5.0 .. 65.0` | Mean cell temperature during discharge |
| `temp_peak_c` | `float` | °C | `5.0 .. 75.0` | Peak cell temperature (`>= temp_mean_c`) |
| `delta_temp_c` | `float` | °C | `0.0 .. 35.0` | Temperature rise during discharge |
| `voltage_slope` | `float` | V/min | `-2.50 .. 0.05` | Initial discharge voltage sag slope |

*(Optional columns such as `measured_capacity_pct` or `internal_resistance_mohm` are permitted up to the 32-column ceiling and checked for safe formatting.)*

### Security & Input Limits
- **Extension & Size:** `.csv` extension (when filename is provided), strictly non-empty (`> 0` bytes) and **`<= 2,097,152` bytes (2 MB)**.
- **Encoding:** Strict **UTF-8** (`utf-8-sig` BOM allowed).
- **Shape:** Minimum **3** data rows, maximum **5,000** data rows, maximum **32** columns, and **no duplicate header names**.
- **Integrity & Physical Bounds:** Rejects `NaN`, `Inf`, `-Inf`, non-numeric values in required columns, jagged rows, `temp_peak_c < temp_mean_c`, and decreasing `cycle_index`.
- **CSV Formula Injection Protection:** Valid negative floats (such as `voltage_slope = -0.42`) are parsed numerically, while non-numeric/optional cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r` are rejected and echoed error tokens are sanitized/escaped.

---

## Setup, Training & Run Commands

All commands run from the repository root using the preconfigured `.venv` (`Python 3.14.3`):

### 1. Train & Benchmark ML Core (`models/soh_bundle.joblib`, `models/metrics.json`)
```powershell
$env:PYTHONPATH = "src"; .\.venv\Scripts\python.exe -m sohscope.ml.train
```

### 2. Start the FastAPI Backend & Showcase UI
```powershell
.\.venv\Scripts\python.exe -m uvicorn --app-dir src sohscope.api.app:app --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000/`** in your browser.

### 3. Run the Test Suite
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
