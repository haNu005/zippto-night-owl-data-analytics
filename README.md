# Zippto Night Owl — Data Audit, Unit Economics & Executive Dashboard

An end-to-end, dual-verified analytics project evaluating **Zippto Night Owl** (00:00–04:00 IST delivery across Bengaluru, Mumbai, Gurugram, and Hyderabad) over **16 weeks** (3 Aug – 22 Nov 2026; post-launch Night Owl: 28 Sep – 22 Nov 2026).

> **Executive Decision:** **DO NOT scale universal free night delivery.** Free delivery lifted night orders per assigned user by **+14.85%** (*p* = `1.66e-10`, 95% bootstrap CI `[+10.02%, +19.82%]`), but produced **no significant conversion gain** (+0.35 pp, *p* = `0.377`), **decayed via a severe novelty effect to −0.03% by Week 16** (Wk 9–12 `+22.37%` → Wk 13–16 `+7.46%`, DiD *p* = `5.43e-9`), and **reduced variable contribution margin by −₹12.48/assigned user (−30.96%, *p* = `5.50e-48`)**. Retain the **₹25 night fee** and consolidate Hyderabad (`−₹52.14/ord`) and Gurugram (`−₹50.65/ord`) night hubs.

> **Privacy & Security Notice:** This repository contains **only aggregate, non-PII analytical outputs** (`outputs/`), code, SQL, charts, and PDF reports. The original raw dataset (`1797833337810-zippto_night_owl_v1.1/`), customer IDs, order IDs, rider IDs, credentials, and environment files are excluded via `.gitignore` and never accessed by the Streamlit dashboard.

---

## Business Problem

Zippto launched overnight dark-store delivery (**Night Owl**, 00:00–04:00 IST) in Week 9 (28 Sep 2026) across 16 night-enabled stores in four Indian metros and simultaneously ran a customer-level A/B experiment waiving the ₹25 night delivery fee (`free_delivery` vs. `control`). Leadership needed audited answers to **12 core business questions**, a reliable view of night vs. day unit economics (including fixed store-night costs), and a clear go/no-go decision on scaling free night delivery.

---

## Dataset Description *(Local Raw Data Excluded From Git)*

The analysis runs on the Zippto Night Owl v1.1 dataset (raw files are gitignored and never uploaded):

| File | Rows | Description |
|---|---:|---|
| `orders.csv` | 340,249 | Raw order transactions over 16 weeks (mixed UTC/IST timestamps, city variants, duplicates, test rows, `-R` negative refund rows) |
| `customers.csv` | 42,000 | Customer dimension table (excluded for privacy) |
| `experiment_assignment.csv` | 42,000 | Randomized A/B group (`free_delivery` 21,098; `control` 20,902), assigned `2026-09-28` |
| `stores.csv` | 28 | Store dimension (16 `night_enabled=True`, 4 per city) |
| `riders.csv` | 240 | Rider dimension (excluded for privacy) |
| `cost_rider_by_hour.csv` | 24 | Hourly rider cost per order (₹58 for 00–03 IST, ₹42 for 04–05 & 22–23, ₹34 for 06–21) |
| `cost_sheet.json` | — | Gross margin `0.22`, packaging `₹7.0/order`, night store fixed cost `₹2,300/store/night` |

---

## Technologies Used

- **Analytics & Data Processing:** Python 3.14, pandas `2.3.3`, NumPy `2.4.3`, SQLite `3.50.4` (window functions, CTEs, recursive calendar spine)
- **Statistical Testing & Forecasting:** Welch's *t*-test (exact regularized incomplete beta), Fieller & Delta ratio CIs, 20,000-rep multinomial bootstrap, chi-square SRM, DiD novelty decay test, additive OLS + day-of-week forecast
- **Dashboard & Visualization:** Streamlit `1.55.0`, Plotly `7.3.0`, Matplotlib `3.11.2`
- **Reporting & QA:** ReportLab `4.x`, pypdf `7.4.2`, Streamlit `AppTest`

---

## Key Verified Metrics (`36 / 36` SQL ↔ Python Reconciliation Checks PASS)

| # | Business Question | Verified Answer |
|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| **Q2** | Net GMV by city since launch (ranked) | Bengaluru **₹32.12M** · Mumbai **₹29.16M** · Gurugram **₹17.02M** · Hyderabad **₹16.82M** (Total **₹95.12M**) |
| **Q3** | Share of orders since launch that are night | **16.8904%** (`29,343 / 173,726`) |
| **Q4** | Average order value (gross GMV) since launch | Night **₹475.08** · Day **₹575.30** |
| **Q5** | On-time % (`delivered ≤ promised`) | Night **80.3122%** (15m SLA) · Day **66.5840%** (10m SLA) |
| **Q6** | Contribution margin per order since launch | Night **−₹21.5218** (`−₹631,513`) · Day **+₹97.1743** (`+₹14.03M`) |
| **Q7** | City with most negative night CM/order | **Hyderabad (`−₹52.1431`)** |
| **Q8** | Night repeat rate (≥2 of ≥1 night buyers) | **85.7159%** (`7,687 / 8,968`) |
| **Q9** | Refund rate (% of gross GMV, linked `-R` ID) | Night **2.7188%** · Day **1.8104%** |
| **Q10** | Duplicate order rows removed (raw) | **3,702** (`3,461` non-test `DELIVERED`, `16` test, `123` `REFUNDED`, `102` `CANCELLED`) |
| **Q11** | Raw rows stamped in UTC | **102,224** (100% `legacy_pos`) |
| **Q12** | Experiment: night orders/assigned user & % lift | `free_delivery` **0.746706** vs. `control` **0.650129** (**+14.8550%** lift; Var CM **−30.96%**) |

---

## Repository Structure

```text
Accio-project/
├── .gitignore                               # Blocks raw datasets, PII CSVs, .env, caches
├── requirements.txt                         # Clean, conflict-free Python dependencies
├── README.md                                # Project documentation & run guide
├── app.py                                   # Interactive 7-page Streamlit + Plotly dashboard
├── FINAL_AUDIT_REPORT.md                    # Complete independent senior audit & verdict
├── sql/
│   └── audit_and_metrics.sql                # SQLite 3.50.4 views & [Q1]–[Q12] queries
├── src/
│   ├── audit_dual_verify.py                 # Dual SQL vs. Python verification & statistical audit
│   ├── build_extra_aggregates_and_forecast.py # Extra non-PII tables + OLS/DOW 4-week forecast
│   ├── build_experiment_extended.py         # Novelty decay, order parity & city-SRM diagnostics
│   ├── generate_charts.py                   # Generates 8 publication-grade PNG charts
│   └── build_pdfs.py                        # Builds 1-page CFO memo PDF & 10-page report PDF
├── outputs/                                 # STRICTLY non-PII aggregate CSV/JSON outputs
│   ├── audit_summary.json
│   ├── data_quality_summary.json
│   ├── experiment_audit_extended.json
│   ├── reconciliation_table.csv             # 36/36 PASS table
│   ├── city_metrics_aggregate.csv
│   ├── daily_metrics_aggregate.csv
│   ├── weekly_metrics_aggregate.csv
│   ├── hourly_metrics_aggregate.csv
│   ├── store_night_aggregate.csv
│   ├── utc_conversion_proof.csv
│   ├── experiment_diagnostics.csv
│   ├── experiment_by_city_aggregate.csv
│   ├── experiment_weekly_aggregate.csv
│   ├── forecast_4w.csv
│   └── forecast_summary.json
├── assets/                                  # Generated 260 DPI analytical charts (PNG)
└── reports/
    ├── cfo_memo.md                          # One-page CFO decision memo (Markdown)
    ├── Zippto_Night_Owl_CFO_Memo.pdf        # One-page CFO decision memo (PDF)
    └── Zippto_Night_Owl_Final_Report.pdf    # Complete 10-page executive report (PDF)
```

*(The raw local dataset directory `1797833337810-zippto_night_owl_v1.1/` is gitignored and never modified.)*

---

## Visual Highlights

All 8 analytical charts below are generated directly from verified, non-PII aggregate files in `outputs/`:

### 1. Timestamp Audit: UTC → IST (+05:30) Alignment Proof
![UTC to IST Timestamp Conversion Proof](assets/fig1_utc_conversion_proof.png)

### 2. 16-Week Clean Delivered Order Volume (Week 9 Night Owl Launch)
![16-Week Clean Delivered Order Volume](assets/fig2_weekly_launch_trend.png)

### 3. Net GMV Ranking & Night Contribution Margin by City (Q2 & Q7)
![City Net GMV and Night CM per Order](assets/fig3_city_net_gmv_and_cm.png)

### 4. Per-Order Contribution Margin Waterfall — Night vs. Day (Q6)
![Night vs Day Unit Economics Waterfall](assets/fig4_unit_economics_waterfall.png)

### 5. Store-Level Night Viability: Actual vs. Break-Even Orders/Night (16 Stores)
![Store Break-Even Analysis](assets/fig5_store_breakeven.png)

### 6. Refund Rate & 6-Hour Lag Trap vs. On-Time Delivery Performance (Q9 & Q5)
![Refund Trap and On-Time Delivery](assets/fig6_refund_trap_and_ontime.png)

### 7. Free-Delivery A/B Experiment: Order Lift vs. Variable CM Destruction (Q12)
![Free-Delivery Experiment Forest Plot](assets/fig7_experiment_forest.png)

### 8. Four-Week Extrapolated Night Orders Forecast (23 Nov – 20 Dec 2026)
![4-Week Extrapolated Night Orders Forecast](assets/fig8_forecast_4w.png)

---

## Methodology & Data Traps Audited

1. **UTC → IST Conversion (`+05:30`):** All `102,224` `legacy_pos` rows end in `Z` (UTC); converting aligns them identically with `app` IST rows (0 orders at `04:00–05:59 IST`).
2. **Semantic Deduplication:** Exact all-column `drop_duplicates()` finds only `1,133` rows, missing `2,569` duplicates caused by city spelling variants and UTC/IST format differences. Deduplicating by `order_id` removes all `3,702` duplicates cleanly (0 canonical differences).
3. **`-R` Refund Key & 6-Hour Lag:** Refund rows append `-R` to `order_id` and are stamped exactly **6.0 hours after** their delivered order. Stripping `-R` links `10,005 / 10,005` refunds (`0` orphans) and avoids a **+36.4% misattribution error** on night refund rate (`3.71%` naive vs. `2.72%` verified).
4. **Store-Night Fixed Cost Spine:** A recursive SQL calendar spine (`16 night-enabled stores × 56 nights = 896 store-nights = ₹2,060,800`) preserves zero-order nights (observed min = 10 orders/night, 0 zero-order nights).
5. **Overdispersion-Adjusted Inference:** Night orders per assigned user exhibit `Var/Mean ≈ 3.3–3.6`, making naive Poisson CIs artificially narrow. We report Welch's *t*-test (exact regularized incomplete beta), Fieller, Delta, and **20,000-rep multinomial bootstrap** 95% CIs, plus SRM (`p = 0.339`), pre-launch A/A (`p = 0.826`), and day-order spillover (`p = 0.275`) checks.
6. **4-Week Forecast (Extrapolation):** Additive OLS linear trend + day-of-week seasonality (`2026-11-23` to `2026-12-20`), validated on a 14-day holdout backtest (`4.61%` night MAPE, `1.53%` day MAPE, `100%` 95% PI coverage).

### Limitations

- **Short post-launch window:** Only 8 weeks (56 days) exist post-launch; seasonal shocks, weather, and competitor promos are not modeled in the 4-week forecast.
- **Flat fixed store cost:** `cost_sheet.json` assumes a uniform ₹2,300/store-night; actual savings from consolidating hubs may differ based on leases, security, and rider retention.
- **No refund reason codes:** SKU-level or complaint-reason data is unavailable to separate spoilage, delays, and missing items behind the 2.72% night refund rate.
- **Illustrative pricing simulator:** Linear interpolation between ₹25 and ₹0 ignores the observed novelty decay; intermediate fees (₹15/₹19) or MOV gates (₹599+) require a live test.

---

## Installation & Execution

### 1. Install dependencies
```powershell
python -m pip install -r requirements.txt
```

### 2. Run the interactive dashboard *(uses pre-verified non-PII outputs—no raw dataset needed)*
```powershell
streamlit run app.py
```

### 3. Re-run the full audit & artifact pipeline *(optional; requires local raw dataset)*
```powershell
python src/audit_dual_verify.py
python src/build_extra_aggregates_and_forecast.py
python src/build_experiment_extended.py
python src/generate_charts.py
python src/build_pdfs.py
```

---

## Dashboard Features (7 Interactive Pages)

1. **Executive Overview:** KPI cards, 16-week launch inflection chart, city Net GMV bar, CFO decision banner, and all 12 Q&A summary table.
2. **City & Store Economics:** Q7 night CM/order ranking, revenue-vs-cost structure breakdown, 16-store break-even scatter map, and zero-order store-night audit.
3. **Night vs. Day & Delivery:** Per-order contribution margin waterfalls, hourly volume & rider cost curve, and UTC→IST alignment proof.
4. **Refunds & Data Quality:** Cleaning funnel (`340,249 → 316,981`), 6-hour refund lag trap comparison, and searchable `36/36` reconciliation table.
5. **A/B Experiment & Simulator:** SRM/A/A badges, multi-method CI forest plot, city lift & weekly trend, and an illustrative interactive fee/store-count **What-If Simulator**.
6. **4-Week Forecast:** Clearly labeled **statistical extrapolation** with city/segment selectors, 80%/95% prediction intervals, backtest metrics, and CSV download.
7. **Ask-Data Chat & Exports:** Clearly labeled **deterministic rule-based assistant** (no external LLM/API key, zero PII) with direct downloads for the 1-page CFO Memo (PDF/MD), 10-page Final Report (PDF), and reconciliation CSV.

---

## GitHub Setup Steps (When Git Is Installed)

`git` is not currently installed on `PATH` in this environment. Before publishing to GitHub:

```powershell
# 1. Install Git for Windows (e.g., winget install --id Git.Git -e)
# 2. Initialize & stage
git init
git add .

# 3. Verify NO raw dataset, CSV with PII, ZIP, or .env is staged!
git status
git diff --cached --name-only

# 4. Commit and push to your remote repository
git commit -m "Add verified Zippto Night Owl audit, dashboard, CFO memo, and PDF report"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```
