# FINAL PROJECT AUDIT REPORT — ZIPPTO NIGHT OWL DATA ANALYTICS

**Audit Date:** 25 December 2026  
**Auditor Role:** Independent Senior Data Analyst, Python/SQL Reviewer, QA Engineer & Evaluator  
**Project Root:** `Accio-project/`  
**Overall Verdict:** **`READY AFTER SPECIFIC FIXES`** *(all calculations, code, PDFs, privacy checks, and dashboard pages PASS; 3 minor pre-submission/pre-publication checks require user-side verification outside this sandbox — see Section 10 & Final Verdict)*

---

## 1. Requirement-Wise Verification Table

> **Traceability Note:** No standalone AccioJob brief PDF defining numbered IDs `M1–M7` exists in the local workspace—only `1797833337810-zippto_night_owl_v1.1/README.md` and `questions.md`. All deliverables explicitly named in the user prompt and dataset brief are audited below.

| Requirement | Mandatory / Bonus | Implementation File(s) | Verification Method | Actual Test Result | Status |
|---|---|---|---|---|---|
| Local `M1–M7` verbatim rubric ID cross-check | Mandatory (brief) | Not in workspace | Folder scan of `Accio-project/` | Only `questions.md` & dataset `README.md` found locally | **PARTIAL** *(confirm IDs against your AccioJob PDF)* |
| Clean data pipeline (UTC→IST, dedup, test, city) | Mandatory | `sql/audit_and_metrics.sql`, `src/audit_dual_verify.py` | Independent 3rd-pass raw script + SQL | 340,249 → 316,981 clean delivered; 0 unmapped cities; 0 test leakage | **PASS** |
| All 12 business questions + SQL queries | Mandatory | `sql/audit_and_metrics.sql`, `outputs/audit_summary.json` | 3-way match (SQLite, Python, 3rd-pass audit) | 36/36 reconciliation checks PASS, 0 mismatches | **PASS** |
| Unit economics & 0-order store-night spine | Mandatory | `sql/audit_and_metrics.sql` (`v_store_night_spine`), `outputs/store_night_aggregate.csv` | Recursive SQL spine + pandas cross-check | 896 store-nights (16×56), 0 zero-order nights, ₹2,060,800 fixed cost | **PASS** |
| A/B experiment audit (assigned-user denom., CIs, novelty) | Mandatory | `src/audit_dual_verify.py`, `src/build_experiment_extended.py`, `outputs/experiment_audit_extended.json` | Welch *t*, Fieller, Delta, 20k Bootstrap, SRM, A/A, Novelty DiD | Lift +14.85% (*p*=1.66e-10), Var CM −30.96%, **Novelty DiD *p*=5.43e-9** (fixed in audit!) | **PASS** |
| Interactive Streamlit + Plotly dashboard | Mandatory | `app.py` | `streamlit.testing.v1.AppTest` across all 7 pages & filters | All 7 pages, filters, sliders, forecast selectors, chat & 4 downloads PASS (0 warnings) | **PASS** |
| One-page CFO decision memo (MD + PDF) | Mandatory | `reports/cfo_memo.md`, `reports/Zippto_Night_Owl_CFO_Memo.pdf` | `pypdf` page count + visual page inspection | Exactly **1 page**, readable, includes novelty & AOV parity findings | **PASS** |
| Complete final executive PDF report | Mandatory | `reports/Zippto_Night_Owl_Final_Report.pdf` | `pypdf` page count + visual inspection (all 10 pages) | **10 pages**, cover + all 12 answers + charts + limitations + appendix | **PASS** |
| 4-week forecast (clearly labeled) | Bonus | `src/build_extra_aggregates_and_forecast.py`, `outputs/forecast_4w.csv`, `app.py` | 14-day holdout backtest + UI banner check | Night MAPE 4.61%, Day MAPE 1.53%, 100% 95% PI coverage; labeled extrapolation | **PASS** |
| Ask-Data chat feature (clearly labeled) | Bonus | `app.py` (`ask_data_answer()`) | Click all 6 prompt buttons + free-text query test | Deterministic rule-based lookup verified (no LLM/API key); cites source files | **PASS** |
| Reproducibility (`requirements.txt`, `README.md`) | Mandatory | `requirements.txt`, `README.md` | `python -m pip check` + file audit | `No broken requirements found.`; zero hardcoded local paths in code | **PASS** |
| Live browser screenshot / HTTP smoke check | Mandatory (QA) | `app.py` | Headless HTTP probe on `127.0.0.1:8519` | Sandbox blocks writes to `~/.streamlit/credentials.toml` (first-run prompt) | **PARTIAL** *(run locally once in browser)* |
| Git staging & GitHub push verification | Mandatory (pre-push) | `.gitignore` | Regex PII/secret scan + `git` availability check | `git` not installed on PATH; 0 PII/secret hits across 26 text files | **PARTIAL** *(install Git & run `git diff --cached`)* |

---

## 2. All 12 Business Questions — Independent 3-Way Verification

Every figure was reproduced independently via (1) **SQLite 3.50.4 SQL**, (2) **Python/pandas dual pipeline**, and (3) **a fresh 3rd-pass raw-to-clean audit script**:

| Q# | Metric | Verified Value | Audit Notes / Edge Cases Verified | Status |
|---|---|---|---|---|
| **Q1** | Delivered orders (all 16 weeks, cleaned) | **316,981** | Excludes 3,702 dup rows, 870 unique test delivered, 8,661 cancelled | **PASS** |
| **Q2** | Net GMV by city since launch (ranked) | 1. Bengaluru **₹32,123,771.74**<br>2. Mumbai **₹29,164,027.49**<br>3. Gurugram **₹17,017,372.66**<br>4. Hyderabad **₹16,815,852.52** | Total gross ₹97,003,805.44 − refunds ₹1,882,781.03 = **₹95,121,024.41** | **PASS** |
| **Q3** | Night share of orders since launch (%) | **16.8904%** | `29,343 / 173,726` (Night = 00:00:00–03:59:59 IST) | **PASS** |
| **Q4** | Average order value (gross GMV) | Night **₹475.08** (`475.0760`)<br>Day **₹575.30** (`575.3008`) | Net-of-refund AOV: Night ₹462.16, Day ₹564.89 | **PASS** |
| **Q5** | On-time % (`delivered ≤ promised`) | Night **80.3122%** (`23,566 / 29,343`)<br>Day **66.5840%** (`96,136 / 144,383`) | Night SLA = 15m, Day SLA = 10m; strict `<`: Night 71.66%, Day 55.63% | **PASS** |
| **Q6** | Contribution margin / order since launch | Night **−₹21.5218** (`−₹631,513.43`)<br>Day **+₹97.1743** (`+₹14,030,313.76`) | Includes full ₹2,060,800 store cost (896 nights, 0 zero-order); ref-margin-adj: Night −₹24.36 | **PASS** |
| **Q7** | Most negative city (night CM/order) | **Hyderabad (−₹52.1431)** | Then Gurugram (−₹50.6547), Mumbai (−₹9.4084), Bengaluru (−₹1.7692) | **PASS** |
| **Q8** | Night repeat rate (≥2 of ≥1 night buyers) | **85.7159%** | `7,687 / 8,968` customers | **PASS** |
| **Q9** | Refund rate (% of gross GMV) | Night **2.7188%** (₹378,998.28)<br>Day **1.8104%** (₹1,503,782.75) | Stripped `-R` suffix links 10,005/10,005 (0 orphans); corrects 6.0h lag | **PASS** |
| **Q10** | Duplicate order rows removed | **3,702** (all raw rows) | `1,133` exact-only + `2,569` semantic (city/UTC format diffs); 3,461 non-test DELIVERED | **PASS** |
| **Q11** | Raw rows stamped in UTC | **102,224** | 100% match between `created_at LIKE '%Z'` and `source_system='legacy_pos'` | **PASS** |
| **Q12** | Night orders/assigned user & % lift | Free delivery: **0.746706** (`15,754 / 21,098`)<br>Control: **0.650129** (`13,589 / 20,902`)<br>Lift: **+14.8550%** | Assigned-user denominator = all **42,000** users (incl. 33,032 zero-order users) | **PASS** |

---

## 3. Data Quality, Missing/Invalid Values & SQL/Python Reconciliation

- **Reconciliation table (`outputs/reconciliation_table.csv`):** **36 / 36 PASS, 0 MISMATCH** (exact `0` on counts/ranks/totals; max float diff `4.76e-5` solely from SQL `ROUND(..., 4)`).
- **Missing & invalid values audit (raw `orders.csv`, 340,249 rows):**
  - Nulls: `promo_code` (`280,899`, expected when no promo applied), `delivered_minutes` (`18,921` = `8,793 CANCELLED + 10,128 REFUNDED`).
  - Zero `delivered_minutes <= 0`, zero `promised_minutes <= 0`, zero `delivery_fee < 0`, zero `discount < 0`, zero `gmv == 0`.
  - Zero `DELIVERED` rows missing `delivered_minutes`; zero `CANCELLED`/`REFUNDED` rows with `delivered_minutes`.
  - Zero `discount > 0` with null `promo_code`; zero `discount == 0` with non-null `promo_code`.
  - Zero nulls and zero duplicate primary keys across `customers.csv`, `experiment_assignment.csv`, `stores.csv`, and `riders.csv`.
  - `NIGHT15` applies **exclusively to night orders** (5,317 orders, avg discount ₹59.82, var CM ₹37.41 vs. ₹51.21 non-promo); `SAVE15` applies **exclusively to day orders** (51,673 clean delivered orders across 16 weeks).
- **Store-night break-even:** **15 of 16** night-enabled stores are below break-even; only **`SBEN01` (Bengaluru)** is marginally profitable (`46.21` vs. BE `45.99`, **+₹0.25/order**).

---

## 4. Experiment Audit (Including New Novelty Effect Finding)

- **Randomization & Balance:**
  - Global SRM: `21,098` vs. `20,902` (`χ² = 0.915`, **`p = 0.3389`**) — PASS.
  - City-level SRM: Bengaluru `p = 0.2566`, Gurugram `p = 0.4264`, Hyderabad `p = 0.9631`, Mumbai `p = 0.2368` — all PASS.
  - Pre-launch A/A (day orders, Weeks 1–8): `3.4076` vs. `3.4141` (`p = 0.8257`) — PASS.
  - Treatment compliance: **100%** (control ₹25.00 fee; free delivery ₹0.00 fee; day ₹15.00 both).
  - Day-order spillover (since launch): `+0.95%` (`p = 0.2752`) — no cannibalization.
- **Overdispersion-Adjusted Inference (`Var/Mean ≈ 3.27–3.58`):**
  - Primary lift (`+14.85%`, `+0.0966` ord/user): Welch **`p = 1.66e-10`**, 95% CI **`[+10.02%, +19.82%]`** (20k bootstrap), `[+10.09%, +19.83%]` (Fieller), `[+9.99%, +19.72%]` (Delta). *(Naive Poisson `[+12.25%, +17.52%]` is too narrow.)*
- **Order-Level Parity & Channel Decomposition:**
  - Conversion (≥1 night order): `21.53%` vs. `21.18%` (`+0.35 pp`, `p = 0.3773`, **n.s.**).
  - Frequency (`orders | ≥1 order`): `3.4685` vs. `3.0703` (`+12.97%`, `p = 2.17e-29`).
  - AOV: `₹475.54` vs. `₹474.54` (`+₹0.99`, `p = 0.7072`, **n.s.**).
  - Avg discount: `₹10.73` vs. `₹10.97` (`−₹0.25`, `p = 0.3778`, **n.s.**).
  - Refund rate: `2.70%` vs. `2.73%`; On-time SLA: `80.36%` vs. `80.26%`.
  - Variable CM/order: `₹37.26` vs. `₹61.99` (**`−₹24.73/order`**, `z = −42.67`, `p < 1e-300`).
  - Variable CM/assigned user: `₹27.82` vs. `₹40.30` (**`−₹12.48/user, −30.96%`**, Welch `p = 5.50e-48`).
- **CRITICAL NEW FINDING — Novelty Effect Decay (`H2 − H1 DiD = −0.0477 ord/user, z = −5.833, p = 5.43e-9`):**
  - Week 9: **`+36.57%`** · Week 10: **`+27.19%`** · Week 11: `+12.05%` · Week 12: `+14.42%` · Week 13: `+10.19%` · Week 14: `+12.51%` · Week 15: `+7.47%` · **Week 16: `−0.03%`** (`0.0842` vs `0.0843`).
  - First half (Wk 9–12): **`+22.37%`** → Second half (Wk 13–16): **`+7.46%`**.
- **Business Recommendation Alignment:** **Strongly aligned.** Retaining the ₹25 fee (and piloting ₹599+ MOV free delivery in Bengaluru/Mumbai while consolidating Hyderabad/Gurugram hubs) is supported by flat conversion, flat AOV, collapsing novelty lift, and severe variable CM erosion.

---

## 5. Dashboard Audit Results

- Executed `streamlit.testing.v1.AppTest` across **all 7 pages** (`Executive Overview`, `City & Store Economics`, `Night vs. Day & Delivery`, `Refunds & Data Quality`, `A/B Experiment & Simulator`, `4-Week Forecast`, `Ask-Data Chat & Exports`).
- **Results:** **0 exceptions, 0 deprecation warnings**, all interactive filters (`Cities`, `Segment`, `CM Refund Basis`), simulator sliders, forecast selectors, 6 quick-prompt buttons, Ask-Data free-text query (`2.7188%` verified), and **4 download buttons** verified working.
- **Privacy:** `app.py` contains **0 references** to `1797833337810-zippto_night_owl_v1.1`, `orders.csv`, or `customers.csv`.
- **Sandbox Limitation:** Live HTTP probing (`streamlit run app.py` on `127.0.0.1:8519`) was blocked by read-only `C:\Users\dhara\.streamlit\credentials.toml` inside the sandbox triggering Streamlit's first-run prompt. Run once locally in your terminal to confirm live rendering in browser.

---

## 6. PDF Report Inspection Results

- **`reports/Zippto_Night_Owl_CFO_Memo.pdf`:** Verified **1 page** (`pypdf`), visually inspected—crisp typography, Unicode symbols (`₹`, `−`, `↔`, `→`), readable waterfall & forest charts, now includes **Week 9→16 novelty decay** and **AOV parity**.
- **`reports/Zippto_Night_Owl_Final_Report.pdf`:** Verified **10 pages** (`pypdf`), visually inspected—clean cover page, zero overlapping chart labels (fixed `fig2` & `fig5` during audit), complete 12-question table, 36/36 reconciliation summary, refund lag trap, novelty decay & city SRM, forecast disclaimer, limitations, recommendations, and privacy appendix.

---

## 7. Code Quality & Reproducibility Results

- **`requirements.txt` & `pip check`:** `No broken requirements found.` (pinned `reportlab>=4.2,<5` and `pillow>=11,<13`).
- **Relative paths:** **0 hardcoded local machine paths** in any `.py`, `.sql`, or `.json` file (`README.md` mentions only the relative folder name `Accio-project/`).
- **Imports & dead code:** Audited all 5 `.py` files via AST; removed unused imports (`HRFlowable`, `TA_JUSTIFY`, `TA_LEFT`, `getSampleStyleSheet` in `src/build_pdfs.py`; `mticker` in `src/generate_charts.py`) and removed 2 dead variables in the `app.py` simulator.
- **Duplicate/stray files:** Clean structure; zero temp files, zero caches committed, zero Jupyter notebooks with outputs.
- **Note on `src/build_pdfs.py`:** Contains the string `1797833337810-zippto_night_owl_v1.1/` solely inside appendix prose (does not read the directory).

---

## 8. GitHub Security & Privacy Audit

- **`.gitignore`:** Correctly excludes `1797833337810-zippto_night_owl_v1.1/`, `data/`, `raw/`, `*.zip`, raw `*.csv`/`*.xlsx`/`*.parquet`/`*.db`/`*.sqlite`, `.env*`, credentials, `__pycache__/`, `.venv/`, editor/OS files, and allowlists only verified non-PII aggregate CSVs in `outputs/`.
- **Automated Regex Scan (26 text files outside raw dataset):** **`0` hits** for `customer_id` (`C######`), `order_id` (`O#######`), `rider_id` (`RBEN/RMUM/GUR/HYD###`), API keys, passwords, bearer tokens, `ghp_*`, or `sk-*` (fixed regex false positive on `Ask-Data` during audit).
- **Note:** `git` is not installed on `PATH`, so `git status` / `git diff --cached` could **not** be run here. **Nothing was pushed.**

---

## 9. Errors Found & Fixed During This Final Audit

1. **Missing Novelty Decay & Experiment Parity Analysis (High Impact):** Computed Week 9→16 lift decay (`+36.57% → −0.03%`, DiD `p = 5.43e-9`), city-level SRM, and order-level AOV/discount/refund/SLA parity in new script `src/build_experiment_extended.py` → `outputs/experiment_audit_extended.json`. Integrated into `app.py` (Page 5 + Ask-Data chat), `reports/cfo_memo.md`, `Zippto_Night_Owl_CFO_Memo.pdf`, and `Zippto_Night_Owl_Final_Report.pdf`.
2. **Simulator Elasticity Anchor & Dead Code (`app.py`):** Removed 2 unused variables (`ctrl_orders_56d_per_store`, `base_orders_per_store_56d`) and anchored the linear fee curve directly to observed 8-week totals (`₹25 → 27,305 orders`, `₹0 → 31,362 orders`) with an explicit novelty-decay caveat.
3. **Dashboard Filter-Scope Clarity (`app.py`):** Added inline captions on Pages 2 & 3 clarifying that the audited 56-night waterfalls, Q7 chart, and UTC proof are unaffected by Date Range filters.
4. **Unused Imports (`src/build_pdfs.py`, `src/generate_charts.py`):** Removed 5 unused imports for clean maintainability.
5. **Visual PDF Fixes (prior QA + final rebuild):** Fixed squished side-by-side images and `P&L` XML escaping in the 1-page CFO memo, fixed overlapping labels in `fig2` and `fig5`, and fixed cover title leading.
6. **Secret-Scan False Positive:** Tightened regex so `Ask-Data` does not falsely trigger `sk-*`.

*(No verified calculation in `outputs/audit_summary.json` or `outputs/reconciliation_table.csv` had any error and none were modified.)*

---

## 10. Remaining Limitations & Exact Commands

### Limitations
- No standalone `M1–M7` rubric PDF exists in the local workspace for verbatim ID check.
- `git` is unavailable on `PATH`, so actual staged-file inspection (`git diff --cached`) must be run after installing Git.
- Live browser screenshot/HTTP check requires running `streamlit run app.py` outside this sandbox (read-only `~/.streamlit/credentials.toml`).
- Post-launch history is only 8 weeks (56 days); SKU/reason codes for refunds and actual store shutdown fixed-cost savings are not present in the dataset.

### Exact Commands to Run & Verify Locally
```powershell
# Install dependencies (conflict-free)
python -m pip install -r requirements.txt
python -m pip check

# Launch the interactive dashboard in your browser
streamlit run app.py

# Optional: reproduce full audit, extended experiment stats, forecasts, charts & PDFs
python src/audit_dual_verify.py
python src/build_extra_aggregates_and_forecast.py
python src/build_experiment_extended.py
python src/generate_charts.py
python src/build_pdfs.py

# Pre-publication Git steps (after installing Git for Windows)
git init
git add .
git status
git diff --cached --name-only   # Verify ZERO raw/PII/.env files before committing!
```

---

## Final Verdict

### **`READY AFTER SPECIFIC FIXES`**

All analytical calculations (`36/36 PASS`), extended experiment diagnostics (including the newly uncovered Week 9→16 novelty decay), code hygiene, PDFs (1-page CFO memo + 10-page report), `AppTest` verification (all 7 pages, 0 warnings), and automated PII/secret scans (`0 hits`) **PASS**. Before publishing/submitting, complete these **3 brief user-side actions**:

1. Cross-check your external AccioJob `M1–M7` brief PDF against Section 1 (no `M1–M7` brief file exists locally in the workspace).
2. Run `streamlit run app.py` once in your local terminal to visually confirm live browser rendering (and optionally add live dashboard screenshots to `README.md`).
3. Install Git for Windows, run `git status` and `git diff --cached --name-only` to confirm no raw/PII/`.env` files are staged, and push only after your explicit review.
