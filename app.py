"""
Zippto Night Owl — Executive Analytics Dashboard (Streamlit + Plotly)
====================================================================
Reads EXCLUSIVELY verified, non-PII aggregate CSV/JSON files from outputs/.
Never reads, loads, or exposes raw datasets or customer-level records.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
REP = ROOT / "reports"

# Palette
NAVY = "#0F2744"
BLUE = "#2563EB"
TEAL = "#0D9488"
AMBER = "#D97706"
RED = "#DC2626"
SLATE = "#64748B"
LIGHT = "#E2E8F0"
CITY_COLORS = {
    "Bengaluru": TEAL,
    "Mumbai": BLUE,
    "Gurugram": AMBER,
    "Hyderabad": RED,
}

st.set_page_config(
    page_title="Zippto Night Owl — Executive Audit & Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle executive styling
st.markdown(
    """
    <style>
    .main-header {
        background: linear-gradient(135deg, #0F2744 0%, #1E3A5F 100%);
        color: #FFFFFF;
        padding: 1.15rem 1.5rem;
        border-radius: 12px;
        margin-bottom: 1rem;
    }
    .main-header h1 {
        margin: 0; font-size: 1.55rem; font-weight: 700; color: #FFFFFF;
    }
    .main-header p {
        margin: 0.25rem 0 0 0; font-size: 0.88rem; color: #CBD5E1;
    }
    .decision-banner {
        background: #FEF2F2;
        border-left: 5px solid #DC2626;
        padding: 0.85rem 1.1rem;
        border-radius: 6px;
        margin-bottom: 1rem;
        color: #7F1D1D;
        font-size: 0.92rem;
    }
    .forecast-banner {
        background: #FFFBEB;
        border-left: 5px solid #D97706;
        padding: 0.8rem 1.1rem;
        border-radius: 6px;
        margin-bottom: 0.9rem;
        color: #78350F;
        font-size: 0.89rem;
    }
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 3px solid #0F2744;
        border-radius: 8px;
        padding: 0.75rem 0.95rem;
        box-shadow: 0 1px 2px rgba(15, 39, 68, 0.04);
    }
    .kpi-card-red { border-top-color: #DC2626; }
    .kpi-card-teal { border-top-color: #0D9488; }
    .kpi-card-amber { border-top-color: #D97706; }
    .kpi-label { font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.04em; color: #64748B; font-weight: 600; }
    .kpi-value { font-size: 1.4rem; font-weight: 700; color: #0F2744; margin: 0.15rem 0; }
    .kpi-sub { font-size: 0.76rem; color: #475569; }
    .privacy-pill {
        display: inline-block; background: #ECFDF5; color: #065F46;
        border: 1px solid #A7F3D0; border-radius: 999px;
        padding: 0.18rem 0.6rem; font-size: 0.72rem; font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_data():
    audit = json.loads((OUT / "audit_summary.json").read_text(encoding="utf-8"))
    dq = json.loads((OUT / "data_quality_summary.json").read_text(encoding="utf-8"))
    fc_meta = json.loads((OUT / "forecast_summary.json").read_text(encoding="utf-8"))
    daily = pd.read_csv(OUT / "daily_metrics_aggregate.csv")
    daily["date_ist"] = pd.to_datetime(daily["date_ist"])
    weekly = pd.read_csv(OUT / "weekly_metrics_aggregate.csv")
    hourly = pd.read_csv(OUT / "hourly_metrics_aggregate.csv")
    city_agg = pd.read_csv(OUT / "city_metrics_aggregate.csv")
    stores = pd.read_csv(OUT / "store_night_aggregate.csv")
    rec = pd.read_csv(OUT / "reconciliation_table.csv")
    utc_proof = pd.read_csv(OUT / "utc_conversion_proof.csv")
    exp_diag = pd.read_csv(OUT / "experiment_diagnostics.csv")
    exp_city = pd.read_csv(OUT / "experiment_by_city_aggregate.csv")
    exp_wk = pd.read_csv(OUT / "experiment_weekly_aggregate.csv")
    exp_ext = json.loads((OUT / "experiment_audit_extended.json").read_text(encoding="utf-8")) if (OUT / "experiment_audit_extended.json").exists() else {}
    fc = pd.read_csv(OUT / "forecast_4w.csv")
    fc["date_ist"] = pd.to_datetime(fc["date_ist"])
    return {
        "audit": audit,
        "dq": dq,
        "fc_meta": fc_meta,
        "daily": daily,
        "weekly": weekly,
        "hourly": hourly,
        "city": city_agg,
        "stores": stores,
        "rec": rec,
        "utc_proof": utc_proof,
        "exp_diag": exp_diag,
        "exp_city": exp_city,
        "exp_wk": exp_wk,
        "exp_ext": exp_ext,
        "fc": fc,
    }


def kpi_card(label: str, value: str, sub: str = "", accent: str = ""):
    cls = f"kpi-card {f'kpi-card-{accent}' if accent else ''}"
    st.markdown(
        f'<div class="{cls}"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


def inr_fmt(val: float, decimals: int = 2) -> str:
    sign = "−" if val < 0 else ""
    return f"{sign}₹{abs(val):,.{decimals}f}"


def inr_m(val: float) -> str:
    sign = "−" if val < 0 else ""
    return f"{sign}₹{abs(val)/1e6:.2f}M"


def apply_plotly_theme(fig: go.Figure, height: int = 380) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=40, r=24, t=48, b=36),
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color=NAVY),
        title_font=dict(size=14, color=NAVY),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


def ask_data_answer(query: str, data: dict) -> tuple[str, str]:
    """
    Deterministic, hallucination-free rule-based assistant grounded ONLY in
    verified non-PII aggregate files in outputs/. No external LLM or API key.
    """
    q = query.strip().lower()
    a = data["audit"]
    dq = data["dq"]
    fm = data["fc_meta"]["series"]

    if any(k in q for k in ["duplicate", "q10", "dedup"]):
        return (
            f"We removed **{a['q10_duplicates_removed']['total_raw_duplicate_rows']:,} duplicate rows** "
            f"(340,249 raw → 336,547 unique `order_id`s). Naive exact-all-column deduplication finds only "
            f"**{dq['exact_all_col_duplicates_only']:,}**, missing **{dq['missed_semantic_duplicates']:,}** "
            f"semantic duplicates caused by city spelling variants and UTC/IST format differences. "
            f"Non-test `DELIVERED` duplicates removed: **3,461** (`REFUNDED`: 123; `CANCELLED`: 101).",
            "Source: `outputs/audit_summary.json` (Q10), `outputs/data_quality_summary.json`",
        )
    if any(k in q for k in ["utc", "ist", "timezone", "q11", "timestamp"]):
        return (
            f"**{a['q11_raw_utc_rows']['by_Z']:,} raw rows** (`legacy_pos`) have timestamps stamped in UTC "
            f"(ending in `Z`); `238,025` `app` rows are already in IST. Converting `legacy_pos` by `+05:30` "
            f"aligns both systems with **0 orders in 04:00–05:59 IST**. Without conversion, night orders since launch "
            f"drop from **29,343 (16.89%)** to **23,837 (13.73%)**.",
            "Source: `outputs/audit_summary.json` (Q11), `outputs/utc_conversion_proof.csv`",
        )
    if any(k in q for k in ["refund", "q9", "lag", "-r"]):
        rr = a["q9_refund_rate"]
        tr = a["traps_comparison"]
        return (
            f"Linking `-R` refund rows to original orders via `base_order_id` (10,005/10,005 matched, **0 orphans**) "
            f"yields Night refund rate **{rr['night_refund_rate_pct']:.4f}%** (₹{rr['night_refunded_gmv']:,.2f}) and "
            f"Day **{rr['day_refund_rate_pct']:.4f}%** (₹{rr['day_refunded_gmv']:,.2f}). "
            f"Every refund row is stamped **6.0 hours after** its original order; using the refund timestamp wrongly "
            f"inflates Night to **{tr['naive_refund_ts_night_rate_pct']:.2f}%** (+36.4% error).",
            "Source: `outputs/audit_summary.json` (Q9), `outputs/data_quality_summary.json`",
        )
    if any(k in q for k in ["novelty", "decay", "week 16", "wk 16"]):
        ext = data.get("exp_ext", {})
        if ext:
            nh = ext["novelty_half_split"]
            w9 = ext["weekly_novelty_decay"][0]
            w16 = ext["weekly_novelty_decay"][-1]
            return (
                f"**Strong novelty effect confirmed (`H2 − H1 DiD = {nh['did_h2_minus_h1_ord_per_user']:+.4f} ord/user`, "
                f"`z = {nh['did_z']:.2f}`, `p = {nh['did_p_value']:.2e}`):**\n\n"
                f"- **Week 9 (launch peak):** `+{w9['lift_pct']:.2f}%` lift ({w9['treat_orders_per_user']:.4f} vs {w9['ctrl_orders_per_user']:.4f})\n"
                f"- **First half (Wk 9–12):** `+{nh['first_half_wk9_12_lift_pct']:.2f}%` → **Second half (Wk 13–16):** `+{nh['second_half_wk13_16_lift_pct']:.2f}%`\n"
                f"- **Week 16 (final week):** **`{w16['lift_pct']:+.2f}%`** ({w16['treat_orders_per_user']:.4f} vs {w16['ctrl_orders_per_user']:.4f}) — lift completely vanished.",
                "Source: `outputs/experiment_audit_extended.json`",
            )
    if any(k in q for k in ["experiment", "free delivery", "lift", "q12", "p-value", "pvalue", "ci", "confidence", "should we", "recommend", "decision"]):
        p = a["q12_experiment"]["primary_orders_per_assigned_user"]
        conv = a["q12_experiment"]["conversion_1plus_night"]
        vcm = a["q12_experiment"]["variable_cm_per_assigned_user"]
        srm = a["q12_experiment"]["srm"]
        return (
            f"**Decision: DO NOT scale universal free delivery.**\n\n"
            f"- **Night orders/assigned user:** `free_delivery` **{p['mean_treat']:.6f}** (15,754 / 21,098) vs. "
            f"`control` **{p['mean_ctrl']:.6f}** (13,589 / 20,902) → **+{p['lift_pct']:.2f}% lift** "
            f"(Welch `t = {p['t_stat']:.2f}`, `p = {p['p_value_welch']:.2e}`, 95% bootstrap CI "
            f"`[+{p['lift_ci95_bootstrap'][0]:.2f}%, +{p['lift_ci95_bootstrap'][1]:.2f}%]`).\n"
            f"- **SRM check:** `χ² = {srm['chi2']:.3f}`, `p = {srm['p_value']:.4f}` (PASS).\n"
            f"- **Why reject:** Conversion (≥1 order) did **not** move significantly (+{conv['diff_pp']:.2f} pp, `p = {conv['p_value']:.3f}`), "
            f"while **variable CM per assigned user fell −₹12.48 (−30.96%, `p = {vcm['p_value_welch']:.2e}`)** "
            f"(₹27.82 vs ₹40.30/user).",
            "Source: `outputs/audit_summary.json` (Q12), `outputs/experiment_diagnostics.csv`",
        )
    if any(k in q for k in ["forecast", "next 4", "predict", "projection", "28"]):
        fn = fm["ALL_night"]
        fd = fm["ALL_day"]
        return (
            f"**[STATISTICAL FORECAST — Extrapolation, 23 Nov – 20 Dec 2026]**\n\n"
            f"- **Night (4 weeks):** **{fn['forecast_28d_orders']:,.0f} orders**, "
            f"Net GMV **₹{fn['forecast_28d_net_gmv']/1e6:.2f}M**, "
            f"CM **{inr_fmt(fn['forecast_28d_cm_inr'])}** ({inr_fmt(fn['forecast_28d_cm_per_order'])}/order). "
            f"14-day backtest MAPE = **{fn['mape_pct']:.2f}%**.\n"
            f"- **Day (4 weeks):** **{fd['forecast_28d_orders']:,.0f} orders**, "
            f"Net GMV **₹{fd['forecast_28d_net_gmv']/1e6:.2f}M**, "
            f"CM **₹{fd['forecast_28d_cm_inr']:,.2f}** (MAPE = **{fd['mape_pct']:.2f}%**).",
            "Source: `outputs/forecast_4w.csv`, `outputs/forecast_summary.json`",
        )
    if any(k in q for k in ["worst city", "most negative", "q7", "hyderabad", "gurugram", "mumbai", "bengaluru"]):
        rows = sorted(a["q7_city_night_cm"], key=lambda r: r["cm_per_night_order"])
        lines = [f"{i+1}. **{r['city']}**: {inr_fmt(r['cm_per_night_order'])}/order (total {inr_fmt(r['total_night_cm'], 0)}, {r['night_orders']:,} orders)" for i, r in enumerate(rows)]
        return (
            f"**Hyderabad** has the most negative contribution margin per night order (**−₹52.14**). Full ranking:\n\n"
            + "\n".join(lines),
            "Source: `outputs/audit_summary.json` (Q7), `outputs/city_metrics_aggregate.csv`",
        )
    if any(k in q for k in ["contribution margin", "cm", "margin", "profit", "unit econ", "q6", "store cost"]):
        q6 = a["q6_cm_per_order"]
        return (
            f"- **Night CM/order:** **{inr_fmt(q6['night_cm_per_order'])}** (total {inr_fmt(q6['night_total_cm'])}, "
            f"includes full ₹{q6['night_store_cost']:,.0f} across **896 store-nights**, 0 zero-order nights).\n"
            f"- **Day CM/order:** **{inr_fmt(q6['day_cm_per_order'])}** (total ₹{q6['day_total_cm']:,.2f}).\n"
            f"- **Refund-margin-adjusted sensitivity:** Night **−₹24.36**, Day **+₹94.88**; "
            f"100% refund-deducted: Night **−₹34.44**, Day **+₹86.76**.",
            "Source: `outputs/audit_summary.json` (Q6)",
        )
    if any(k in q for k in ["on-time", "ontime", "sla", "delivery", "q5"]):
        ot = a["q5_ontime"]
        return (
            f"Using `delivered_minutes <= promised_minutes`:\n"
            f"- **Night (15-min SLA):** **{ot['night_lte_pct']:.4f}%** (`23,566 / 29,343`). Strict `<`: {ot['night_lt_pct']:.4f}%.\n"
            f"- **Day (10-min SLA):** **{ot['day_lte_pct']:.4f}%** (`96,136 / 144,383`). Strict `<`: {ot['day_lt_pct']:.4f}%.",
            "Source: `outputs/audit_summary.json` (Q5)",
        )
    if any(k in q for k in ["repeat", "q8", "retention"]):
        r = a["q8_night_repeat_rate"]
        return (
            f"**Night repeat rate (Q8):** **{r['repeat_rate_pct']:.4f}%** "
            f"(`{r['customers_2plus']:,} / {r['customers_1plus']:,}` customers with ≥1 night order placed ≥2 since launch).",
            "Source: `outputs/audit_summary.json` (Q8)",
        )
    if any(k in q for k in ["aov", "q4", "basket"]):
        av = a["q4_aov"]
        return (
            f"**Average Order Value (gross GMV, Q4):** Night **₹{av['night_gross_gmv']:,.2f}**, Day **₹{av['day_gross_gmv']:,.2f}** "
            f"(net-of-refund AOV: Night ₹{av['night_net_gmv']:,.2f}, Day ₹{av['day_net_gmv']:,.2f}).",
            "Source: `outputs/audit_summary.json` (Q4)",
        )
    if any(k in q for k in ["net gmv", "gmv", "rank", "q2", "city"]):
        lines = [f"{r['rank']}. **{r['city_norm']}**: ₹{r['net_gmv']:,.2f} ({r['delivered_orders']:,} orders)" for r in a["q2_net_gmv_by_city"]]
        tot = sum(r["net_gmv"] for r in a["q2_net_gmv_by_city"])
        return (
            f"**Net GMV by city since launch (Q2, total ₹{tot:,.2f}):**\n\n" + "\n".join(lines),
            "Source: `outputs/audit_summary.json` (Q2)",
        )
    if any(k in q for k in ["share", "q3"]):
        q3 = a["q3_night_share"]
        return (
            f"**Night share of orders since launch (Q3):** **{q3['night_share_pct']:.4f}%** "
            f"(`{q3['night_orders']:,} / {q3['total_orders']:,}`).",
            "Source: `outputs/audit_summary.json` (Q3)",
        )
    if any(k in q for k in ["clean", "q1", "total delivered", "how many delivered"]):
        return (
            f"**Clean delivered orders (all 16 weeks, Q1):** **{a['q1_delivered_clean_16w']:,}** "
            f"(post-launch 8 weeks: **173,726**).",
            "Source: `outputs/audit_summary.json` (Q1), `outputs/reconciliation_table.csv`",
        )
    if any(k in q for k in ["reconcil", "verify", "audit", "sql", "check", "pass"]):
        return (
            f"**Dual-method verification:** **{a['reconciliation_passed']}/{a['reconciliation_total']} PASS, "
            f"{a['reconciliation_mismatches']} MISMATCH** between SQLite 3.50.4 SQL (`sql/audit_and_metrics.sql`) "
            f"and independent Python/pandas/NumPy (`src/audit_dual_verify.py`).",
            "Source: `outputs/reconciliation_table.csv`",
        )
    if any(k in q for k in ["store", "breakeven", "break-even"]):
        st_df = data["stores"]
        below = st_df[st_df["orders_per_night"] < st_df["breakeven_orders_per_night"]]
        return (
            f"**{len(below)} of 16 night-enabled stores** are operating **below break-even orders/night**. "
            f"Bengaluru stores average `44.1–46.2` orders/night (just below break-even `~45.9–46.3`), "
            f"Mumbai `38.7–41.3`, while Hyderabad (`22.1–23.2`) and Gurugram (`22.7–23.9`) need roughly **~1.9–2.0× more volume** "
            f"or higher unit contribution to cover the ₹2,300/store-night fixed cost.",
            "Source: `outputs/store_night_aggregate.csv`",
        )
    return (
        "I am a deterministic, aggregate-only analytical assistant (no external LLM/API). Try asking about:\n"
        "- *Which city has the worst night margin?*\n"
        "- *What were the free-delivery experiment results and p-value?*\n"
        "- *How many duplicates and UTC rows were fixed?*\n"
        "- *Explain the 6-hour refund lag trap.*\n"
        "- *What is the 4-week forecast?*\n"
        "- *How many stores are below break-even?*",
        "Grounded strictly in `outputs/` verified aggregate files (zero customer-level data).",
    )


def main():
    data = load_data()
    audit = data["audit"]
    dq = data["dq"]
    daily = data["daily"]
    weekly = data["weekly"]
    hourly = data["hourly"]
    stores = data["stores"]
    rec = data["rec"]

    # Sidebar controls
    with st.sidebar:
        st.markdown("### 🦉 Zippto Night Owl")
        st.markdown('<span class="privacy-pill">✓ Aggregate-Only · Zero PII</span>', unsafe_allow_html=True)
        st.caption(f"Audit: **{audit['reconciliation_passed']}/{audit['reconciliation_total']} SQL↔Python PASS**")
        st.divider()

        page = st.radio(
            "Navigation",
            [
                "Executive Overview",
                "City & Store Economics",
                "Night vs. Day & Delivery",
                "Refunds & Data Quality",
                "A/B Experiment & Simulator",
                "4-Week Forecast",
                "Ask-Data Chat & Exports",
            ],
        )
        st.divider()
        st.markdown("#### Interactive Filters *(Since Launch)*")
        all_cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
        sel_cities = st.multiselect("Cities", all_cities, default=all_cities)
        if not sel_cities:
            sel_cities = all_cities
        seg_choice = st.selectbox("Segment", ["All", "Night (00–04 IST)", "Day (04–24 IST)"])
        min_d = daily["date_ist"].min().date()
        max_d = daily["date_ist"].max().date()
        date_range = st.date_input("Date Range (IST)", value=(min_d, max_d), min_value=min_d, max_value=max_d)
        if isinstance(date_range, tuple) and len(date_range) == 2:
            d_start, d_end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
        else:
            d_start, d_end = pd.Timestamp(min_d), pd.Timestamp(max_d)

        cm_basis = st.selectbox(
            "CM Refund Basis",
            ["Cost Sheet Exact", "Margin-Adjusted Refunds (22%)", "Full Refund Deducted (100%)"],
            help="cost_sheet.json defines Net Revenue = 22% × (GMV − discount) + delivery fee.",
        )
        st.divider()
        st.caption("Period: 28 Sep – 22 Nov 2026 (56 nights, post-launch)\nFull history: 3 Aug – 22 Nov 2026 (16 wks)")

    # Filter daily dataframe dynamically
    df_f = daily[(daily["city_norm"].isin(sel_cities)) & (daily["date_ist"] >= d_start) & (daily["date_ist"] <= d_end)].copy()
    if seg_choice.startswith("Night"):
        df_f = df_f[df_f["is_night"]]
    elif seg_choice.startswith("Day"):
        df_f = df_f[~df_f["is_night"]]

    n_days_sel = max(1, (d_end - d_start).days + 1)
    # Fixed store cost applies to night-enabled stores (4 per city) ONLY when Night is included
    include_night = not seg_choice.startswith("Day")
    df_f["store_cost"] = np.where(df_f["is_night"], 4 * 2300.0, 0.0) if include_night else 0.0
    if cm_basis == "Cost Sheet Exact":
        df_f["cm_inr"] = df_f["net_revenue"] - df_f["rider_cost"] - df_f["packaging_cost"] - df_f["store_cost"]
    elif cm_basis.startswith("Margin-Adjusted"):
        df_f["cm_inr"] = df_f["net_revenue"] - 0.22 * df_f["refunded_gmv"] - df_f["rider_cost"] - df_f["packaging_cost"] - df_f["store_cost"]
    else:
        df_f["cm_inr"] = df_f["net_revenue"] - df_f["refunded_gmv"] - df_f["rider_cost"] - df_f["packaging_cost"] - df_f["store_cost"]

    # Header
    st.markdown(
        '<div class="main-header">'
        '<h1>Zippto Night Owl — Executive Analytics & Verified Audit Dashboard</h1>'
        '<p>16-week audited dataset (316,981 clean delivered orders) · Post-launch Night Owl: 28 Sep – 22 Nov 2026 · 36/36 SQL↔Python checks PASS</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    # Compute filtered summary KPIs
    tot_orders = int(df_f["orders"].sum())
    tot_gross_gmv = float(df_f["gross_gmv"].sum())
    tot_ref_gmv = float(df_f["refunded_gmv"].sum())
    tot_net_gmv = float(df_f["net_gmv"].sum())
    tot_cm = float(df_f["cm_inr"].sum())
    tot_ot = int(df_f["on_time_orders"].sum())
    night_orders_f = int(df_f.loc[df_f["is_night"], "orders"].sum())
    cm_per_order = tot_cm / tot_orders if tot_orders else 0.0
    ot_pct = tot_ot / tot_orders * 100.0 if tot_orders else 0.0
    ref_pct = tot_ref_gmv / tot_gross_gmv * 100.0 if tot_gross_gmv else 0.0
    night_share_f = night_orders_f / tot_orders * 100.0 if tot_orders else 0.0

    # =========================================================================
    # PAGE 1: EXECUTIVE OVERVIEW
    # =========================================================================
    if page == "Executive Overview":
        st.markdown(
            '<div class="decision-banner">'
            '<strong>CFO Decision — Free-Delivery Experiment (Q12): DO NOT SCALE UNIVERSAL FREE DELIVERY.</strong> '
            'Although free delivery lifted night orders/assigned user by <strong>+14.85%</strong> (p = 1.66e-10, 95% bootstrap CI [+10.02%, +19.82%]), '
            'new-user conversion was flat (+0.35 pp, p = 0.377) and <strong>variable CM/assigned user collapsed −₹12.48 (−30.96%, p = 5.50e-48)</strong>. '
            'Keep the ₹25 night fee and prioritize store rationalization in Hyderabad (−₹52.14/order) and Gurugram (−₹50.65/order).'
            '</div>',
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            kpi_card("Filtered Net GMV", inr_m(tot_net_gmv), f"Gross ₹{tot_gross_gmv/1e6:.2f}M · Refunds ₹{tot_ref_gmv/1e6:.2f}M")
        with c2:
            kpi_card("Delivered Orders", f"{tot_orders:,}", f"Night share: {night_share_f:.2f}% · {n_days_sel} days selected")
        with c3:
            kpi_card("Contribution Margin / Order", inr_fmt(cm_per_order), f"Total: {inr_fmt(tot_cm, 0)} ({cm_basis})", "red" if cm_per_order < 0 else "teal")
        with c4:
            kpi_card("On-Time Rate (≤ Promised)", f"{ot_pct:.2f}%", f"Refund rate: {ref_pct:.2f}% of gross GMV", "teal" if ot_pct >= 75 else "amber")

        st.write("")
        c5, c6, c7, c8 = st.columns(4)
        with c5:
            kpi_card("16-Week Clean Orders (Q1)", f"{audit['q1_delivered_clean_16w']:,}", "3,702 dup rows removed · 917 test rows dropped")
        with c6:
            kpi_card("Night Repeat Rate (Q8)", f"{audit['q8_night_repeat_rate']['repeat_rate_pct']:.2f}%", "7,687 / 8,968 night buyers placed ≥2 orders", "teal")
        with c7:
            kpi_card("Night AOV vs Day AOV (Q4)", "₹475 vs ₹575", "Night basket 17.4% smaller than Day", "amber")
        with c8:
            p12 = audit["q12_experiment"]["primary_orders_per_assigned_user"]
            kpi_card("Experiment Order Lift (Q12)", f"+{p12['lift_pct']:.2f}%", "0.747 vs 0.650 orders/user · CM −30.96%", "red")

        st.write("")
        colL, colR = st.columns([1.35, 1])
        with colL:
            wk_f = weekly[weekly["city_norm"].isin(sel_cities)].groupby(["week_num", "is_night"], as_index=False)["orders"].sum()
            wk_f["Segment"] = np.where(wk_f["is_night"], "Night (Night Owl)", "Day")
            fig_wk = px.bar(
                wk_f, x="week_num", y="orders", color="Segment", barmode="stack",
                color_discrete_map={"Day": NAVY, "Night (Night Owl)": AMBER},
                title="16-Week Delivered Orders (Night Owl Launch in Week 9)",
                labels={"week_num": "Operating Week (Wk 1 = 3 Aug 2026)", "orders": "Delivered Orders"},
            )
            fig_wk.add_vline(x=8.5, line_dash="dash", line_color=RED, annotation_text="Launch (28 Sep)")
            st.plotly_chart(apply_plotly_theme(fig_wk, 360), width="stretch")

        with colR:
            city_f = df_f.groupby("city_norm", as_index=False).agg(net_gmv=("net_gmv", "sum"), orders=("orders", "sum"), cm=("cm_inr", "sum"))
            city_f["cm_per_order"] = city_f["cm"] / city_f["orders"]
            city_f = city_f.sort_values("net_gmv", ascending=True)
            fig_city = px.bar(
                city_f, y="city_norm", x="net_gmv", orientation="h", color="city_norm",
                color_discrete_map=CITY_COLORS,
                text=city_f["net_gmv"].apply(lambda v: f"₹{v/1e6:.2f}M"),
                title="Filtered Net GMV by City",
                labels={"city_norm": "", "net_gmv": "Net GMV (₹)"},
            )
            fig_city.update_layout(showlegend=False)
            fig_city.update_traces(textposition="outside")
            fig_city.update_xaxes(range=[0, city_f["net_gmv"].max() * 1.24])
            st.plotly_chart(apply_plotly_theme(fig_city, 360), width="stretch")

        st.markdown("#### Verified 12 Business Questions — Quick Reference")
        q_table = pd.DataFrame([
            ("Q1", "Delivered orders (all 16 weeks, cleaned)", f"{audit['q1_delivered_clean_16w']:,}"),
            ("Q2", "Net GMV by city since launch (ranked)", "Bengaluru ₹32.12M > Mumbai ₹29.16M > Gurugram ₹17.02M > Hyderabad ₹16.82M"),
            ("Q3", "Night share of orders since launch", f"{audit['q3_night_share']['night_share_pct']:.4f}% (29,343 / 173,726)"),
            ("Q4", "Average Order Value (gross GMV)", f"Night ₹{audit['q4_aov']['night_gross_gmv']:.2f} · Day ₹{audit['q4_aov']['day_gross_gmv']:.2f}"),
            ("Q5", "On-time % (delivered ≤ promised)", f"Night {audit['q5_ontime']['night_lte_pct']:.2f}% (15m SLA) · Day {audit['q5_ontime']['day_lte_pct']:.2f}% (10m SLA)"),
            ("Q6", "Contribution Margin / order (cost_sheet.json)", f"Night {inr_fmt(audit['q6_cm_per_order']['night_cm_per_order'])} · Day {inr_fmt(audit['q6_cm_per_order']['day_cm_per_order'])}"),
            ("Q7", "City with most negative night CM/order", "Hyderabad (−₹52.14/order)"),
            ("Q8", "Night repeat rate (≥2 of ≥1 night buyers)", f"{audit['q8_night_repeat_rate']['repeat_rate_pct']:.2f}% (7,687 / 8,968)"),
            ("Q9", "Refund rate (% of gross GMV, linked -R)", f"Night {audit['q9_refund_rate']['night_refund_rate_pct']:.4f}% · Day {audit['q9_refund_rate']['day_refund_rate_pct']:.4f}%"),
            ("Q10", "Duplicate order rows removed (raw)", f"{audit['q10_duplicates_removed']['total_raw_duplicate_rows']:,} (3,461 non-test DELIVERED)"),
            ("Q11", "Raw rows stamped in UTC", f"{audit['q11_raw_utc_rows']['by_Z']:,} (100% legacy_pos)"),
            ("Q12", "Free-delivery vs control night orders/user", "0.7467 vs 0.6501 (+14.85% lift, p=1.66e-10; Var CM −30.96%)"),
        ], columns=["Q#", "Metric", "Verified Answer (36/36 SQL↔Python PASS)"])
        st.dataframe(q_table, width="stretch", hide_index=True)

    # =========================================================================
    # PAGE 2: CITY & STORE ECONOMICS
    # =========================================================================
    elif page == "City & Store Economics":
        st.subheader("City Ranking & Store-Level Night Break-Even Analysis")
        st.caption("Uses the full verified **56-night audited baseline** (28 Sep – 22 Nov 2026) filtered by **Cities**; Date Range / Segment / CM Refund Basis apply dynamically on Executive Overview.")
        q7 = data["city"].copy()
        q7_f = q7[q7["city"].isin(sel_cities)].copy()
        col1, col2 = st.columns(2)
        with col1:
            fig_cm = px.bar(
                q7_f.sort_values("cm_per_night_order"),
                x="cm_per_night_order", y="city", orientation="h",
                color="city", color_discrete_map=CITY_COLORS,
                text=q7_f.sort_values("cm_per_night_order")["cm_per_night_order"].apply(lambda v: inr_fmt(v)),
                title="Q7: Verified Night CM / Order by City (Fixed Cost Included)",
                labels={"cm_per_night_order": "CM per Night Order (₹)", "city": ""},
            )
            fig_cm.add_vline(x=0, line_color=NAVY)
            fig_cm.update_traces(textposition="outside")
            fig_cm.update_xaxes(range=[-65, 10])
            fig_cm.update_layout(showlegend=False)
            st.plotly_chart(apply_plotly_theme(fig_cm, 350), width="stretch")

        with col2:
            # Grouped comparison: Net Revenue vs Variable Cost vs Store Cost per Night Order
            comp = q7_f.copy()
            comp["net_rev_po"] = comp["net_revenue"] / comp["night_orders"]
            comp["var_cost_po"] = (comp["rider_cost"] + comp["packaging_cost"]) / comp["night_orders"]
            comp["fixed_cost_po"] = comp["city_store_cost"] / comp["night_orders"]
            fig_st = go.Figure()
            fig_st.add_bar(name="Net Revenue / order", x=comp["city"], y=comp["net_rev_po"], marker_color=TEAL)
            fig_st.add_bar(name="Rider + Packaging / order", x=comp["city"], y=comp["var_cost_po"], marker_color=AMBER)
            fig_st.add_bar(name="Fixed Store Cost / order", x=comp["city"], y=comp["fixed_cost_po"], marker_color=RED)
            fig_st.update_layout(barmode="group", title="Per-Order Night Revenue vs. Cost Structure by City", yaxis_title="₹ per Night Order")
            st.plotly_chart(apply_plotly_theme(fig_st, 350), width="stretch")

        # Store scatter & breakeven
        st_f = stores[stores["city"].isin(sel_cities)].copy()
        st_f["gap_to_be"] = st_f["orders_per_night"] - st_f["breakeven_orders_per_night"]
        st.markdown("#### All 16 Night-Enabled Stores: Orders/Night vs. Break-Even")
        fig_sc = px.scatter(
            st_f, x="orders_per_night", y="cm_per_order_inr", color="city", size="night_orders",
            hover_data={"store_id": True, "breakeven_orders_per_night": ":.1f", "gap_to_be": ":+.1f", "on_time_pct": ":.1f"},
            text="store_id", color_discrete_map=CITY_COLORS,
            title="Store Viability Map (Bubble Size = Total Night Orders, 56 Nights)",
            labels={"orders_per_night": "Actual Orders / Store-Night", "cm_per_order_inr": "CM per Night Order (₹)"},
        )
        fig_sc.add_hline(y=0, line_dash="dash", line_color=NAVY, annotation_text="Break-even (₹0 CM/order)")
        fig_sc.update_traces(textposition="top center", textfont_size=10)
        st.plotly_chart(apply_plotly_theme(fig_sc, 420), width="stretch")

        st.info(
            "**Zero-Order Store-Night Audit:** Full recursive calendar spine = **16 night-enabled stores × 56 nights = 896 store-nights** "
            "(₹2,060,800 total fixed cost). Observed minimum orders on any store-night = **10**, so **0 zero-order nights** occurred—yet "
            "the SQL spine explicitly preserves zero-order cost allocation for future months."
        )
        disp_st = st_f[["store_id", "city", "night_orders", "store_nights_total", "zero_order_nights", "orders_per_night", "breakeven_orders_per_night", "cm_per_order_inr", "total_cm_inr", "on_time_pct"]].sort_values("cm_per_order_inr")
        st.dataframe(
            disp_st.style.format({
                "orders_per_night": "{:.1f}",
                "breakeven_orders_per_night": "{:.1f}",
                "cm_per_order_inr": "₹{:+.2f}",
                "total_cm_inr": "₹{:,.0f}",
                "on_time_pct": "{:.1f}%",
            }),
            width="stretch", hide_index=True,
        )

    # =========================================================================
    # PAGE 3: NIGHT VS. DAY & DELIVERY
    # =========================================================================
    elif page == "Night vs. Day & Delivery":
        st.subheader("Night vs. Day Unit Economics Waterfall & Delivery SLA")
        st.caption("Waterfalls & UTC proof show the full verified baseline (28 Sep – 22 Nov 2026 / 16 wks). Hourly curve respects the **Cities** filter.")
        q6 = audit["q6_cm_per_order"]
        n_ord, d_ord = q6["night_orders"], q6["day_orders"]

        col1, col2 = st.columns(2)
        with col1:
            fig_wf_n = go.Figure(go.Waterfall(
                orientation="v",
                measure=["absolute", "relative", "relative", "relative", "total"],
                x=["Net Revenue", "Rider Cost", "Packaging", "Store Fixed", "CM / Order"],
                y=[q6["night_net_revenue"]/n_ord, -q6["night_rider_cost"]/n_ord, -q6["night_packaging_cost"]/n_ord, -q6["night_store_cost"]/n_ord, 0],
                text=[f"₹{q6['night_net_revenue']/n_ord:.2f}", f"−₹{q6['night_rider_cost']/n_ord:.2f}", f"−₹{q6['night_packaging_cost']/n_ord:.2f}", f"−₹{q6['night_store_cost']/n_ord:.2f}", inr_fmt(q6["night_cm_per_order"])],
                textposition="outside",
                increasing={"marker": {"color": TEAL}},
                decreasing={"marker": {"color": RED}},
                totals={"marker": {"color": "#991B1B"}},
            ))
            fig_wf_n.update_layout(title="Night Order Waterfall (n = 29,343)", yaxis_title="₹ / Order", yaxis_range=[-45, 165])
            st.plotly_chart(apply_plotly_theme(fig_wf_n, 380), width="stretch")

        with col2:
            fig_wf_d = go.Figure(go.Waterfall(
                orientation="v",
                measure=["absolute", "relative", "relative", "relative", "total"],
                x=["Net Revenue", "Rider Cost", "Packaging", "Store Fixed", "CM / Order"],
                y=[q6["day_net_revenue"]/d_ord, -q6["day_rider_cost"]/d_ord, -q6["day_packaging_cost"]/d_ord, 0, 0],
                text=[f"₹{q6['day_net_revenue']/d_ord:.2f}", f"−₹{q6['day_rider_cost']/d_ord:.2f}", f"−₹{q6['day_packaging_cost']/d_ord:.2f}", "₹0.00", inr_fmt(q6["day_cm_per_order"])],
                textposition="outside",
                increasing={"marker": {"color": TEAL}},
                decreasing={"marker": {"color": AMBER}},
                totals={"marker": {"color": NAVY}},
            ))
            fig_wf_d.update_layout(title="Day Order Waterfall (n = 144,383)", yaxis_title="₹ / Order", yaxis_range=[-45, 165])
            st.plotly_chart(apply_plotly_theme(fig_wf_d, 380), width="stretch")

        # Hourly demand & rider cost
        hr_f = hourly[hourly["city_norm"].isin(sel_cities)].groupby("hour_ist", as_index=False).agg(
            orders=("orders", "sum"), on_time=("on_time_orders", "sum"), rider_cost=("rider_cost", "sum")
        )
        hr_f["on_time_pct"] = hr_f["on_time"] / hr_f["orders"] * 100.0
        hr_f["rider_po"] = hr_f["rider_cost"] / hr_f["orders"]

        fig_hr = make_subplots(specs=[[{"secondary_y": True}]])
        fig_hr.add_bar(x=hr_f["hour_ist"], y=hr_f["orders"], name="Orders", marker_color=[AMBER if h < 4 else NAVY for h in hr_f["hour_ist"]])
        fig_hr.add_scatter(x=hr_f["hour_ist"], y=hr_f["rider_po"], name="Rider Cost / Order (₹)", mode="lines+markers", line=dict(color=RED, width=2.5), secondary_y=True)
        fig_hr.update_layout(title="Hourly Order Volume & Rider Cost per Order (IST, Since Launch)", xaxis=dict(dtick=1, title="Hour of Day (IST)"))
        fig_hr.update_yaxes(title_text="Orders", secondary_y=False)
        fig_hr.update_yaxes(title_text="Rider Cost (₹/order)", secondary_y=True, range=[0, 70])
        st.plotly_chart(apply_plotly_theme(fig_hr, 360), width="stretch")

        # UTC -> IST proof
        up = data["utc_proof"]
        fig_utc = go.Figure()
        fig_utc.add_scatter(x=up["hour"], y=up["app_ist_orders"], name="app (native IST)", line=dict(color=NAVY, width=2.5), mode="lines+markers")
        fig_utc.add_scatter(x=up["hour"], y=up["legacy_pos_converted_ist"], name="legacy_pos (converted +05:30 IST)", line=dict(color=TEAL, width=2.5), mode="lines+markers")
        fig_utc.add_scatter(x=up["hour"], y=up["legacy_pos_unconverted_utc"], name="legacy_pos (raw UTC — WRONG)", line=dict(color=RED, width=2, dash="dash"))
        fig_utc.add_vrect(x0=-0.2, x1=3.5, fillcolor="#FEF3C7", opacity=0.4, line_width=0, annotation_text="Night IST")
        fig_utc.update_layout(title="UTC → IST Timestamp Alignment Proof (16 Weeks, Clean Delivered)", xaxis=dict(dtick=1, title="Hour of Day"), yaxis_title="Orders")
        st.plotly_chart(apply_plotly_theme(fig_utc, 350), width="stretch")

    # =========================================================================
    # PAGE 4: REFUNDS & DATA QUALITY
    # =========================================================================
    elif page == "Refunds & Data Quality":
        st.subheader("Refund Audit, Data Cleaning Funnel & 36/36 Reconciliation")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            kpi_card("Raw Order Rows", f"{dq['raw_rows']:,}", "102,224 UTC · 238,025 IST")
        with c2:
            kpi_card("Duplicates Removed (Q10)", f"{dq['semantic_duplicates_removed']:,}", f"Exact-only missed {dq['missed_semantic_duplicates']:,}", "amber")
        with c3:
            kpi_card("Refunds Linked (-R)", "10,005 / 10,005", "0 orphans · exact 6.0h lag", "teal")
        with c4:
            kpi_card("SQL ↔ Python Checks", f"{audit['reconciliation_passed']} / {audit['reconciliation_total']}", "0 mismatches across all 12 Qs", "teal")

        col1, col2 = st.columns(2)
        with col1:
            # Funnel
            stages = ["Raw CSV rows", "After order_id dedup", "Non-test rows", "Clean DELIVERED (16w)", "Since launch (Wk 9–16)"]
            vals = [dq["raw_rows"], dq["after_order_id_dedup"], dq["after_order_id_dedup"] - dq["test_rows_after_dedup"], dq["delivered_clean_16w"], audit["q3_night_share"]["total_orders"]]
            fig_fun = go.Figure(go.Funnel(y=stages, x=vals, textinfo="value+percent initial", marker=dict(color=[NAVY, BLUE, TEAL, "#0F766E", AMBER])))
            fig_fun.update_layout(title="Data Cleaning Pipeline Funnel")
            st.plotly_chart(apply_plotly_theme(fig_fun, 360), width="stretch")

        with col2:
            rr = audit["q9_refund_rate"]
            tr = audit["traps_comparison"]
            fig_ref = go.Figure()
            fig_ref.add_bar(name="Verified (linked via -R to original order)", x=["Night", "Day"], y=[rr["night_refund_rate_pct"], rr["day_refund_rate_pct"]], marker_color=TEAL, text=[f"{rr['night_refund_rate_pct']:.2f}%", f"{rr['day_refund_rate_pct']:.2f}%"], textposition="outside")
            fig_ref.add_bar(name="Naive (refund row timestamp — WRONG)", x=["Night", "Day"], y=[tr["naive_refund_ts_night_rate_pct"], tr["naive_refund_ts_day_rate_pct"]], marker_color=RED, text=[f"{tr['naive_refund_ts_night_rate_pct']:.2f}%", f"{tr['naive_refund_ts_day_rate_pct']:.2f}%"], textposition="outside")
            fig_ref.update_layout(barmode="group", title="Q9: Refund Rate & 6-Hour Lag Misattribution Trap", yaxis_title="Refunded GMV (%)", yaxis_range=[0, 4.5])
            st.plotly_chart(apply_plotly_theme(fig_ref, 360), width="stretch")

        st.warning(
            "**6-Hour Refund Lag Discovery:** 100% of refund rows are stamped exactly **6.0 hours after** their original delivered order. "
            "All **1,357** night-order refunds appear in 06:00–09:59 IST (day), while **1,459** day-order refunds appear in 00:00–03:59 IST (night), "
            "and **33** pre-launch orders (`2026-09-27`) leak into post-launch if filtered by refund timestamp (+₹13,216.16 error)."
        )

        st.markdown("#### Dual-Method Verification Table (SQLite SQL vs. Independent Python/pandas)")
        st.dataframe(rec, width="stretch", hide_index=True)

    # =========================================================================
    # PAGE 5: A/B EXPERIMENT & PRICING SIMULATOR
    # =========================================================================
    elif page == "A/B Experiment & Simulator":
        st.subheader("Night Free-Delivery Experiment (n = 42,000 Assigned Users)")
        exp = audit["q12_experiment"]
        p = exp["primary_orders_per_assigned_user"]
        conv = exp["conversion_1plus_night"]
        cond = exp["conditional_orders_per_ordering_user"]
        vcm = exp["variable_cm_per_assigned_user"]
        pois = exp["poisson_rate_ratio"]
        srm = exp["srm"]
        aa = exp["pre_launch_aa_day_orders"]
        sp = exp["day_orders_since_launch_spillover"]

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            kpi_card("Primary Lift (Q12)", f"+{p['lift_pct']:.2f}%", f"0.7467 vs 0.6501 · p = {p['p_value_welch']:.2e}", "teal")
        with c2:
            kpi_card("Variable CM / Assigned User", inr_fmt(vcm["abs_diff"]), f"{vcm['lift_pct']:.2f}% · ₹27.82 vs ₹40.30 (p = {vcm['p_value_welch']:.2e})", "red")
        with c3:
            kpi_card("SRM Balance Check", f"p = {srm['p_value']:.4f}", f"21,098 vs 20,902 (χ²={srm['chi2']:.3f}) · PASS", "teal")
        with c4:
            kpi_card("Pre-Launch A/A Check", f"p = {aa['p_value_welch']:.4f}", f"3.408 vs 3.414 day ord/user · PASS", "teal")

        col1, col2 = st.columns([1.25, 1])
        with col1:
            labels = [
                "Night ord/user — Bootstrap 95% CI",
                "Night ord/user — Fieller 95% CI",
                "Night ord/user — Delta 95% CI",
                "Night ord/user — Naive Poisson (WRONG)",
                "Conversion (≥1 order, p=0.377)",
                "Frequency (orders | ≥1 order)",
                "Variable CM / assigned user",
            ][::-1]
            ests = [p["lift_pct"], p["lift_pct"], p["lift_pct"], pois["lift_pct"], conv["rel_lift_pct"], cond["lift_pct"], vcm["lift_pct"]][::-1]
            los = [p["lift_ci95_bootstrap"][0], p["lift_ci95_fieller"][0], p["lift_ci95_delta"][0], pois["ci95_lift_pct"][0], (conv["ci95_pp"][0]/100.0/conv["p_ctrl"])*100, cond["lift_ci95_bootstrap"][0], vcm["lift_ci95_bootstrap"][0]][::-1]
            his = [p["lift_ci95_bootstrap"][1], p["lift_ci95_fieller"][1], p["lift_ci95_delta"][1], pois["ci95_lift_pct"][1], (conv["ci95_pp"][1]/100.0/conv["p_ctrl"])*100, cond["lift_ci95_bootstrap"][1], vcm["lift_ci95_bootstrap"][1]][::-1]
            cols = [TEAL, TEAL, BLUE, AMBER, SLATE, BLUE, RED][::-1]

            fig_f = go.Figure()
            for lbl, e, lo, hi, col in zip(labels, ests, los, his, cols):
                fig_f.add_scatter(
                    x=[e], y=[lbl], mode="markers",
                    error_x=dict(type="data", symmetric=False, array=[hi - e], arrayminus=[e - lo], color=col, thickness=2.5),
                    marker=dict(color=col, size=10),
                    showlegend=False,
                    hovertemplate=f"<b>{lbl}</b><br>Estimate: {e:+.2f}%<br>95% CI: [{lo:+.2f}%, {hi:+.2f}%]<extra></extra>",
                )
            fig_f.add_vline(x=0, line_dash="dash", line_color=NAVY)
            fig_f.update_layout(title="Effect Size & 95% CI Comparison (Overdispersion-Adjusted vs. Naive Poisson)", xaxis_title="Relative Lift vs. Control (%)")
            st.plotly_chart(apply_plotly_theme(fig_f, 380), width="stretch")

        with col2:
            ec = pd.DataFrame(exp["by_city"])
            fig_ec = px.bar(
                ec, x="city", y="lift_pct", color="city", color_discrete_map=CITY_COLORS,
                text=ec.apply(lambda r: f"+{r['lift_pct']:.1f}%\n(p={r['p_value_welch']:.3g})", axis=1),
                title="Order Lift by City (Welch Test)",
                labels={"lift_pct": "Lift (%)", "city": ""},
            )
            fig_ec.update_traces(textposition="outside")
            fig_ec.update_yaxes(range=[0, 29])
            fig_ec.update_layout(showlegend=False)
            st.plotly_chart(apply_plotly_theme(fig_ec, 380), width="stretch")

        st.markdown("#### Weekly Experiment Stability (Night Orders / Assigned User)")
        ew = data["exp_wk"].copy()
        fig_ew = px.line(
            ew, x="week_num", y="orders_per_assigned_user", color="experiment_group", markers=True,
            color_discrete_map={"free_delivery": AMBER, "control": NAVY},
            title="Weekly Night Orders per Assigned User (Weeks 9–16)",
            labels={"week_num": "Week Number", "orders_per_assigned_user": "Orders / Assigned User", "experiment_group": "Group"},
        )
        st.plotly_chart(apply_plotly_theme(fig_ew, 320), width="stretch")
        st.caption(
            f"**Spillover / Cannibalization Check (Day orders since launch):** `free_delivery` {sp['mean_treat']:.4f} vs `control` {sp['mean_ctrl']:.4f} "
            f"({sp['lift_pct']:+.2f}%, p = {sp['p_value_welch']:.4f}) — no statistically significant cannibalization of day orders."
        )

        # Novelty decay & order-level parity diagnostics
        ext = data.get("exp_ext", {})
        if ext:
            nh = ext["novelty_half_split"]
            wp = ext["welch_order_tests"]
            st.error(
                f"**⚠ Strong Novelty Effect Detected (`H2 − H1 DiD = {nh['did_h2_minus_h1_ord_per_user']:+.4f} ord/user`, "
                f"`z = {nh['did_z']:.2f}`, `p = {nh['did_p_value']:.2e}`):** "
                f"Lift decayed from **+{nh['first_half_wk9_12_lift_pct']:.2f}%** (Weeks 9–12; Wk 9 peak **+{ext['weekly_novelty_decay'][0]['lift_pct']:.2f}%**) "
                f"down to **+{nh['second_half_wk13_16_lift_pct']:.2f}%** (Weeks 13–16; **Wk 16 = {ext['weekly_novelty_decay'][-1]['lift_pct']:+.2f}%**). "
                f"Order-level **AOV** was unchanged (`₹{wp['gmv']['treat_mean']:.2f}` vs `₹{wp['gmv']['ctrl_mean']:.2f}`, `p = {wp['gmv']['p_value']:.3f}`), "
                f"meaning the **−₹24.73/order variable CM drop** (`₹{wp['var_cm']['treat_mean']:.2f}` vs `₹{wp['var_cm']['ctrl_mean']:.2f}`) "
                f"is essentially 100% the waived ₹25 delivery fee!"
            )
            w_df = pd.DataFrame(ext["weekly_novelty_decay"])
            fig_nov = px.bar(
                w_df, x="week_num", y="lift_pct",
                text=w_df["lift_pct"].apply(lambda v: f"{v:+.1f}%"),
                color=w_df["lift_pct"].apply(lambda v: "Positive" if v > 0 else "Zero/Neg"),
                color_discrete_map={"Positive": AMBER, "Zero/Neg": RED},
                title="Novelty Decay: Weekly Free-Delivery Lift (%) — Week 9 to Week 16",
                labels={"week_num": "Operating Week", "lift_pct": "Order Lift vs. Control (%)"},
            )
            fig_nov.add_hline(y=0, line_color=NAVY)
            fig_nov.update_traces(textposition="outside")
            fig_nov.update_yaxes(range=[-6, 44])
            fig_nov.update_layout(showlegend=False)
            st.plotly_chart(apply_plotly_theme(fig_nov, 300), width="stretch")

        # Interactive What-If Pricing & Footprint Simulator
        st.divider()
        st.markdown("#### Interactive What-If Simulator — Night Fee & Store Footprint *(Illustrative Model)*")
        st.caption(
            "Anchored to exact observed 8-week order totals across 42,000 users: ₹25 (control) = 27,305 orders; ₹0 (free delivery) = 31,362 orders "
            "(linear interpolation; ignores novelty decay—actual steady-state elasticity at ₹0 may be ~0%). Illustrative planning tool only."
        )
        sc1, sc2, sc3 = st.columns(3)
        with sc1:
            sim_fee = st.slider("Proposed Night Delivery Fee (₹)", min_value=0, max_value=45, value=25, step=5)
        with sc2:
            sim_stores = st.slider("Active Night-Enabled Stores (of 16)", min_value=4, max_value=16, value=16, step=2)
        with sc3:
            sim_gm_uplift = st.slider("Assumed AOV Uplift via MOV Gate (%)", min_value=0, max_value=30, value=0, step=5)

        # Anchor directly at observed 42k-user extrapolated rates (₹25 -> 27,305 orders, ₹0 -> 31,362 orders)
        ctrl_tot_16 = 42000 * 0.6501291742416994
        treat_tot_16 = 42000 * 0.74670584889563
        sim_tot_16 = ctrl_tot_16 + (treat_tot_16 - ctrl_tot_16) * ((25.0 - sim_fee) / 25.0)
        sim_tot_16 = max(ctrl_tot_16 * 0.4, sim_tot_16)
        avg_obs_fee = (13589 * 25.0) / 29343.0
        top_stores = stores.sort_values("night_orders", ascending=False).head(sim_stores)
        store_share = float(top_stores["night_orders"].sum()) / 29343.0
        sim_orders = sim_tot_16 * store_share
        goods_rev_per_order = (float(top_stores["net_revenue"].sum()) - float(top_stores["night_orders"].sum()) * avg_obs_fee) / float(top_stores["night_orders"].sum())
        sim_net_rev = sim_orders * (goods_rev_per_order * (1.0 + sim_gm_uplift / 100.0) + sim_fee)
        sim_var_cost = sim_orders * (58.0 + 7.0)
        sim_fixed_cost = sim_stores * 56 * 2300.0
        sim_cm = sim_net_rev - sim_var_cost - sim_fixed_cost
        sim_cm_po = sim_cm / sim_orders if sim_orders else 0.0

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            kpi_card("Simulated 8-Wk Orders", f"{sim_orders:,.0f}", f"{sim_orders/(sim_stores*56):.1f} / store-night")
        with m2:
            kpi_card("Simulated Fixed Cost", inr_m(sim_fixed_cost), f"{sim_stores} stores × 56 nights")
        with m3:
            kpi_card("Simulated 8-Wk CM", inr_fmt(sim_cm, 0), "vs. −₹631,513 actual", "teal" if sim_cm >= 0 else "red")
        with m4:
            kpi_card("Simulated CM / Order", inr_fmt(sim_cm_po), "vs. −₹21.52 actual", "teal" if sim_cm_po >= 0 else "red")

    # =========================================================================
    # PAGE 6: 4-WEEK FORECAST
    # =========================================================================
    elif page == "4-Week Forecast":
        st.markdown(
            '<div class="forecast-banner">'
            '<strong>⚠ STATISTICAL FORECAST (EXTRAPOLATION — NOT ACTUALS):</strong> '
            '4-week projection (<strong>23 Nov – 20 Dec 2026</strong>) using an additive OLS linear trend + day-of-week seasonality model '
            'trained on 56 post-launch days. Assumes no changes in pricing, promotions, or active store count.'
            '</div>',
            unsafe_allow_html=True,
        )
        fc_col1, fc_col2 = st.columns(2)
        with fc_col1:
            fc_city = st.selectbox("Forecast Scope", ["ALL", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])
        with fc_col2:
            fc_seg = st.selectbox("Forecast Segment", ["night", "day"], format_func=lambda x: "Night (00–04 IST)" if x == "night" else "Day (04–24 IST)")

        meta_key = f"{fc_city}_{fc_seg}"
        fm = data["fc_meta"]["series"][meta_key]
        fc_sub = data["fc"][(data["fc"]["city_norm"] == fc_city) & (data["fc"]["segment"] == fc_seg)].copy()

        hist = daily[daily["is_night"] == (fc_seg == "night")]
        if fc_city != "ALL":
            hist = hist[hist["city_norm"] == fc_city]
        hist_agg = hist.groupby("date_ist", as_index=False)["orders"].sum().sort_values("date_ist")

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            kpi_card("14-Day Backtest MAPE", f"{fm['mape_pct']:.2f}%", f"MAE {fm['mae_orders']:.1f} · 95% PI cov {fm['pi95_coverage_pct']:.0f}%", "teal")
        with c2:
            kpi_card("Projected 28d Orders", f"{fm['forecast_28d_orders']:,.0f}", f"Trend slope: {fm['daily_trend_slope_orders']:+.2f}/day")
        with c3:
            kpi_card("Projected 28d Net GMV", inr_m(fm["forecast_28d_net_gmv"]), "Extrapolated constant mix")
        with c4:
            kpi_card("Projected 28d CM", inr_fmt(fm["forecast_28d_cm_inr"], 0), f"{inr_fmt(fm['forecast_28d_cm_per_order'])}/order", "red" if fm["forecast_28d_cm_inr"] < 0 else "teal")

        fig_fc = go.Figure()
        fig_fc.add_scatter(x=hist_agg["date_ist"], y=hist_agg["orders"], name="Actual Orders (Verified)", line=dict(color=NAVY, width=2.2), mode="lines+markers")
        fig_fc.add_scatter(x=fc_sub["date_ist"], y=fc_sub["orders_hi95"], mode="lines", line=dict(width=0), showlegend=False)
        fig_fc.add_scatter(x=fc_sub["date_ist"], y=fc_sub["orders_lo95"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(217, 119, 6, 0.16)", name="95% Prediction Interval")
        fig_fc.add_scatter(x=fc_sub["date_ist"], y=fc_sub["orders_hi80"], mode="lines", line=dict(width=0), showlegend=False)
        fig_fc.add_scatter(x=fc_sub["date_ist"], y=fc_sub["orders_lo80"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(217, 119, 6, 0.28)", name="80% Prediction Interval")
        fig_fc.add_scatter(x=fc_sub["date_ist"], y=fc_sub["forecast_orders"], name="Forecast Mean", line=dict(color=AMBER, width=2.4, dash="dash"))
        fig_fc.add_vline(x=hist_agg["date_ist"].max(), line_dash="dot", line_color=RED)
        fig_fc.update_layout(title=f"56-Day Actuals + 28-Day Forecast — {fc_city} ({fc_seg.title()})", yaxis_title="Orders / Day")
        st.plotly_chart(apply_plotly_theme(fig_fc, 410), width="stretch")

        st.download_button(
            "Download 4-Week Forecast CSV",
            data=fc_sub.to_csv(index=False).encode("utf-8"),
            file_name=f"zippto_forecast_4w_{fc_city}_{fc_seg}.csv",
            mime="text/csv",
        )

    # =========================================================================
    # PAGE 7: ASK-DATA CHAT & EXPORTS
    # =========================================================================
    elif page == "Ask-Data Chat & Exports":
        st.subheader("Ask-Data Assistant & Report Downloads")
        st.info(
            "**Transparency Notice:** This assistant uses deterministic, rule-based lookup over verified non-PII aggregate files "
            "in `outputs/`. It does **not** call an external LLM, uses **zero API keys**, and never accesses customer-level rows."
        )

        # Quick suggestion buttons
        suggestions = [
            "What were the free-delivery experiment results and p-value?",
            "Which city has the worst night margin?",
            "Explain the 6-hour refund lag trap.",
            "How many duplicates and UTC rows were fixed?",
            "What is the 4-week forecast?",
            "How many stores are below break-even?",
        ]
        st.markdown("**Quick questions:**")
        s_cols = st.columns(3)
        clicked_q = None
        for idx, sq in enumerate(suggestions):
            if s_cols[idx % 3].button(sq, key=f"sq_{idx}", width="stretch"):
                clicked_q = sq

        if "chat_history" not in st.session_state:
            st.session_state.chat_history = []

        user_q = st.chat_input("Ask a question about the 12 verified metrics, audit, experiment, or forecast...")
        active_q = clicked_q or user_q
        if active_q:
            ans, src = ask_data_answer(active_q, data)
            st.session_state.chat_history.append((active_q, ans, src))

        for uq, ans, src in reversed(st.session_state.chat_history):
            with st.chat_message("user"):
                st.write(uq)
            with st.chat_message("assistant"):
                st.markdown(ans)
                st.caption(f"*{src} · Deterministic rule-based response (verified aggregate data)*")

        st.divider()
        st.markdown("#### Download Verified Deliverables")
        d1, d2, d3, d4 = st.columns(4)
        pdf_report = REP / "Zippto_Night_Owl_Final_Report.pdf"
        pdf_memo = REP / "Zippto_Night_Owl_CFO_Memo.pdf"
        md_memo = REP / "cfo_memo.md"
        with d1:
            if pdf_report.exists():
                st.download_button("📄 Final PDF Report", pdf_report.read_bytes(), file_name=pdf_report.name, mime="application/pdf", width="stretch")
            else:
                st.caption("PDF report not yet generated.")
        with d2:
            if pdf_memo.exists():
                st.download_button("📝 1-Page CFO Memo (PDF)", pdf_memo.read_bytes(), file_name=pdf_memo.name, mime="application/pdf", width="stretch")
            else:
                st.caption("CFO memo PDF not yet generated.")
        with d3:
            if md_memo.exists():
                st.download_button("📋 CFO Memo (Markdown)", md_memo.read_bytes(), file_name="cfo_memo.md", mime="text/markdown", width="stretch")
        with d4:
            st.download_button("✅ Reconciliation CSV", rec.to_csv(index=False).encode("utf-8"), file_name="reconciliation_table.csv", mime="text/csv", width="stretch")


if __name__ == "__main__":
    main()
