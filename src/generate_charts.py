"""
Generates publication-grade matplotlib PNG charts (300 DPI) strictly from
verified NON-PII aggregate files in outputs/.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs"
ASSET_DIR = ROOT / "assets"
ASSET_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "#0F2744"
BLUE = "#2563EB"
TEAL = "#0D9488"
AMBER = "#D97706"
RED = "#DC2626"
GRAY = "#64748B"
LIGHT = "#E2E8F0"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.titlecolor": NAVY,
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#E2E8F0",
    "grid.linestyle": "-",
    "grid.linewidth": 0.6,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def fig1_utc_proof():
    df = pd.read_csv(OUT_DIR / "utc_conversion_proof.csv")
    fig, ax = plt.subplots(figsize=(8.6, 4.0))
    ax.plot(df["hour"], df["app_ist_orders"] / 1000, marker="o", ms=3.5, lw=2.2, color=NAVY, label="app (native IST)")
    ax.plot(df["hour"], df["legacy_pos_converted_ist"] / 1000, marker="s", ms=3.5, lw=2.0, color=TEAL, label="legacy_pos (converted +05:30 IST)")
    ax.plot(df["hour"], df["legacy_pos_unconverted_utc"] / 1000, ls="--", lw=1.8, color=RED, alpha=0.85, label="legacy_pos (unconverted raw UTC — WRONG)")
    ax.axvspan(0, 3.5, color="#FEF3C7", alpha=0.55, label="Night window (00:00–03:59 IST)")
    ax.set_title("Timestamp Audit: UTC → IST (+05:30) Alignment Proof (16 Weeks, Clean Delivered)")
    ax.set_xlabel("Hour of Day (0–23)")
    ax.set_ylabel("Orders (thousands)")
    ax.set_xticks(range(0, 24, 2))
    ax.legend(frameon=True, facecolor="white", edgecolor=LIGHT, fontsize=8.2, loc="upper left")
    fig.tight_layout()
    fig.savefig(ASSET_DIR / "fig1_utc_conversion_proof.png", dpi=260)
    plt.close(fig)


def fig2_weekly_launch():
    wk = pd.read_csv(OUT_DIR / "weekly_metrics_aggregate.csv")
    agg = wk.groupby(["week_num", "is_night"], as_index=False)["orders"].sum()
    day = agg[~agg["is_night"]].sort_values("week_num")
    night = agg[agg["is_night"]].sort_values("week_num")

    fig, ax = plt.subplots(figsize=(8.6, 3.9))
    ax.bar(day["week_num"], day["orders"] / 1000, width=0.68, color=NAVY, alpha=0.9, label="Day Orders (04:00–23:59 IST)")
    ax.bar(night["week_num"], night["orders"] / 1000, bottom=np.array([0]*8 + (day["orders"].iloc[8:].to_numpy()/1000).tolist()) if False else None,
           width=0.68, color=AMBER, label="Night Orders (00:00–03:59 IST)")
    # Actually stack cleanly using full 1..16 index
    ax.clear()
    weeks = np.arange(1, 17)
    d_vals = day.set_index("week_num")["orders"].reindex(weeks, fill_value=0).to_numpy() / 1000
    n_vals = night.set_index("week_num")["orders"].reindex(weeks, fill_value=0).to_numpy() / 1000
    ax.bar(weeks, d_vals, width=0.72, color=NAVY, alpha=0.92, label="Day Orders")
    ax.bar(weeks, n_vals, bottom=d_vals, width=0.72, color=AMBER, label="Night Orders (Night Owl)")
    ax.set_ylim(0, 26.8)
    ax.axvline(8.5, color=RED, ls="--", lw=1.6)
    ax.text(8.62, 25.8, "Night Owl Launch (28 Sep 2026, Wk 9)", color=RED, fontsize=8.3, fontweight="bold", va="top")
    for w, dv, nv in zip(weeks, d_vals, n_vals):
        if nv > 0:
            ax.text(w, dv + nv / 2, f"{nv:.1f}k", ha="center", va="center", color="white", fontsize=6.6, fontweight="bold")
    ax.set_title("16-Week Clean Delivered Order Volume (Day vs. Night Owl)")
    ax.set_xlabel("Operating Week (Wk 1 = 3 Aug 2026, Wk 16 ends 22 Nov 2026)")
    ax.set_ylabel("Delivered Orders (thousands)")
    ax.set_xticks(weeks)
    ax.legend(frameon=True, facecolor="white", edgecolor=LIGHT, loc="upper left", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(ASSET_DIR / "fig2_weekly_launch_trend.png", dpi=260)
    plt.close(fig)


def fig3_city_net_gmv_and_cm():
    audit = json.loads((OUT_DIR / "audit_summary.json").read_text(encoding="utf-8"))
    q2 = pd.DataFrame(audit["q2_net_gmv_by_city"]).sort_values("net_gmv", ascending=True)
    q7 = pd.read_csv(OUT_DIR / "city_metrics_aggregate.csv").sort_values("cm_per_night_order", ascending=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.8))
    bars1 = ax1.barh(q2["city_norm"], q2["net_gmv"] / 1e6, color=BLUE, height=0.58)
    ax1.set_title("Q2: Net GMV by City (Since Launch)")
    ax1.set_xlabel("Net GMV (₹ Millions)")
    ax1.set_xlim(0, 39)
    for b, v in zip(bars1, q2["net_gmv"]):
        ax1.text(b.get_width() + 0.5, b.get_y() + b.get_height() / 2, f"₹{v/1e6:.2f}M", va="center", fontsize=8.3, fontweight="bold", color=NAVY)

    colors2 = [RED if v < -20 else AMBER for v in q7["cm_per_night_order"]]
    bars2 = ax2.barh(q7["city"], q7["cm_per_night_order"], color=colors2, height=0.58)
    ax2.axvline(0, color=NAVY, lw=1.0)
    ax2.set_title("Q7: Contribution Margin / Night Order")
    ax2.set_xlabel("CM per Night Order (₹)")
    ax2.set_xlim(-68, 8)
    for b, v in zip(bars2, q7["cm_per_night_order"]):
        ax2.text(v - 1.2, b.get_y() + b.get_height() / 2, f"−₹{abs(v):.2f}", va="center", ha="right", fontsize=8.3, fontweight="bold", color=NAVY)

    fig.tight_layout()
    fig.savefig(ASSET_DIR / "fig3_city_net_gmv_and_cm.png", dpi=260)
    plt.close(fig)


def fig4_unit_econ_waterfall():
    audit = json.loads((OUT_DIR / "audit_summary.json").read_text(encoding="utf-8"))
    q6 = audit["q6_cm_per_order"]
    n = q6["night_orders"]
    d = q6["day_orders"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 4.1), sharey=True)

    def draw_wf(ax, title, steps):
        labels = [s[0] for s in steps]
        bottoms, heights, colors = [], [], []
        running = 0.0
        for lbl, val, kind in steps:
            if kind == "start":
                bottoms.append(0.0)
                heights.append(val)
                colors.append(TEAL)
                running = val
            elif kind == "delta":
                bottoms.append(running + val if val < 0 else running)
                heights.append(abs(val))
                colors.append(RED if val < 0 else TEAL)
                running += val
            else:
                bottoms.append(min(0.0, running))
                heights.append(abs(running))
                colors.append(NAVY if running >= 0 else "#991B1B")
        x = np.arange(len(labels))
        bars = ax.bar(x, heights, bottom=bottoms, color=colors, width=0.58, edgecolor="white", linewidth=0.8)
        ax.axhline(0, color=NAVY, lw=0.9)
        for i, (lbl, val, kind) in enumerate(steps):
            y_pos = bottoms[i] + heights[i] + 3 if (val >= 0 or kind == "start") else bottoms[i] - 4
            if kind == "total":
                txt = (f"+₹{val:.2f}" if val > 0 else f"−₹{abs(val):.2f}") if val != 0 else "₹0.00"
                y_pos = (val + 4) if val >= 0 else (val - 5)
                va = "bottom" if val >= 0 else "top"
            elif kind == "delta":
                txt = (f"+₹{val:.2f}" if val > 0 else f"−₹{abs(val):.2f}") if val != 0 else "₹0.00"
                va = "bottom" if val >= 0 else "top"
            else:
                txt = f"₹{val:.2f}"
                va = "bottom"
            ax.text(i, y_pos, txt, ha="center", va=va, fontsize=7.8, fontweight="bold", color=NAVY)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=7.8)
        ax.set_title(title)

    n_nr = q6["night_net_revenue"] / n
    n_rc = -q6["night_rider_cost"] / n
    n_pc = -q6["night_packaging_cost"] / n
    n_sc = -q6["night_store_cost"] / n
    n_cm = q6["night_cm_per_order"]

    d_nr = q6["day_net_revenue"] / d
    d_rc = -q6["day_rider_cost"] / d
    d_pc = -q6["day_packaging_cost"] / d
    d_cm = q6["day_cm_per_order"]

    draw_wf(ax1, "Night Order Economics (n = 29,343)", [
        ("Net\nRevenue", n_nr, "start"),
        ("Rider\nCost", n_rc, "delta"),
        ("Packaging", n_pc, "delta"),
        ("Night Store\nFixed", n_sc, "delta"),
        ("CM / Order", n_cm, "total"),
    ])
    draw_wf(ax2, "Day Order Economics (n = 144,383)", [
        ("Net\nRevenue", d_nr, "start"),
        ("Rider\nCost", d_rc, "delta"),
        ("Packaging", d_pc, "delta"),
        ("Night Store\nFixed", 0.0, "delta"),
        ("CM / Order", d_cm, "total"),
    ])
    ax1.set_ylabel("₹ per Delivered Order")
    ax1.set_ylim(-50, 165)
    fig.suptitle("Q6: Per-Order Contribution Margin Waterfall (cost_sheet.json Exact Formula)", fontsize=12, fontweight="bold", color=NAVY, y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(ASSET_DIR / "fig4_unit_economics_waterfall.png", dpi=260)
    plt.close(fig)


def fig5_store_breakeven():
    st = pd.read_csv(OUT_DIR / "store_night_aggregate.csv").sort_values("orders_per_night", ascending=True)
    city_colors = {"Bengaluru": TEAL, "Mumbai": BLUE, "Gurugram": AMBER, "Hyderabad": RED}
    colors = [city_colors[c] for c in st["city"]]

    fig, ax = plt.subplots(figsize=(8.8, 4.6))
    y = np.arange(len(st))
    ax.barh(y, st["orders_per_night"], color=colors, height=0.66, alpha=0.92, label="Actual orders/store-night")
    ax.scatter(st["breakeven_orders_per_night"], y, color=NAVY, zorder=5, s=42, marker="D", label="Break-even orders/store-night")
    for i, row in enumerate(st.itertuples()):
        gap = row.orders_per_night - row.breakeven_orders_per_night
        ax.text(max(row.orders_per_night, row.breakeven_orders_per_night) + 0.9, i,
                f"{row.orders_per_night:.1f} vs BE {row.breakeven_orders_per_night:.1f} ({gap:+.1f})",
                va="center", fontsize=7.0, color=NAVY)
    ax.set_yticks(y)
    ax.set_yticklabels(st["store_id"], fontsize=8.0)
    ax.set_xlabel("Orders per Store-Night (56 Nights, 28 Sep – 22 Nov 2026)")
    ax.set_title("Store-Level Night Viability: Actual vs. Break-Even Orders/Night (16 Stores)")
    ax.set_xlim(0, 72)
    # Custom legend above plot so zero text overlap!
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    handles = [Patch(color=v, label=k) for k, v in city_colors.items()] + [
        Line2D([0], [0], marker="D", color="w", markerfacecolor=NAVY, markersize=6.5, label="Break-even orders/night")
    ]
    ax.legend(handles=handles, frameon=True, facecolor="white", edgecolor=LIGHT, loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=5, fontsize=7.6)
    fig.tight_layout(rect=[0, 0.05, 1, 1])
    fig.savefig(ASSET_DIR / "fig5_store_breakeven.png", dpi=260)
    plt.close(fig)


def fig6_refund_and_ontime():
    audit = json.loads((OUT_DIR / "audit_summary.json").read_text(encoding="utf-8"))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.8))

    cats = ["Night", "Day"]
    x = np.arange(2)
    w = 0.34
    corr_ref = [audit["q9_refund_rate"]["night_refund_rate_pct"], audit["q9_refund_rate"]["day_refund_rate_pct"]]
    naive_ref = [audit["traps_comparison"]["naive_refund_ts_night_rate_pct"], audit["traps_comparison"]["naive_refund_ts_day_rate_pct"]]
    b1 = ax1.bar(x - w/2, corr_ref, w, color=TEAL, label="Verified (linked via -R to original order)")
    b2 = ax1.bar(x + w/2, naive_ref, w, color=RED, alpha=0.82, label="Naive (refund row timestamp — WRONG)")
    for bars in (b1, b2):
        for b in bars:
            ax1.text(b.get_x() + b.get_width()/2, b.get_height() + 0.08, f"{b.get_height():.2f}%", ha="center", fontsize=7.9, fontweight="bold", color=NAVY)
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats)
    ax1.set_ylabel("Refunded GMV (% of Gross GMV)")
    ax1.set_ylim(0, 4.6)
    ax1.set_title("Q9: Refund Rate & 6-Hour Lag Trap")
    ax1.legend(fontsize=7.3, frameon=True, facecolor="white", edgecolor=LIGHT)

    ot_lte = [audit["q5_ontime"]["night_lte_pct"], audit["q5_ontime"]["day_lte_pct"]]
    ot_lt = [audit["q5_ontime"]["night_lt_pct"], audit["q5_ontime"]["day_lt_pct"]]
    b3 = ax2.bar(x - w/2, ot_lte, w, color=NAVY, label="On-time: delivered ≤ promised")
    b4 = ax2.bar(x + w/2, ot_lt, w, color=BLUE, alpha=0.72, label="Strict: delivered < promised")
    for bars in (b3, b4):
        for b in bars:
            ax2.text(b.get_x() + b.get_width()/2, b.get_height() + 1.2, f"{b.get_height():.1f}%", ha="center", fontsize=7.9, fontweight="bold", color=NAVY)
    ax2.set_xticks(x)
    ax2.set_xticklabels(["Night\n(15 min SLA)", "Day\n(10 min SLA)"])
    ax2.set_ylabel("On-Time Delivery Rate (%)")
    ax2.set_ylim(0, 96)
    ax2.set_title("Q5: On-Time Delivery Performance")
    ax2.legend(fontsize=7.5, frameon=True, facecolor="white", edgecolor=LIGHT)

    fig.tight_layout()
    fig.savefig(ASSET_DIR / "fig6_refund_trap_and_ontime.png", dpi=260)
    plt.close(fig)


def fig7_experiment_forest():
    audit = json.loads((OUT_DIR / "audit_summary.json").read_text(encoding="utf-8"))
    exp = audit["q12_experiment"]
    p = exp["primary_orders_per_assigned_user"]
    pois = exp["poisson_rate_ratio"]
    conv = exp["conversion_1plus_night"]
    cond = exp["conditional_orders_per_ordering_user"]
    vcm = exp["variable_cm_per_assigned_user"]

    items = [
        ("Night orders/user — Bootstrap CI\n(Overdispersion-robust, 20k reps)", p["lift_pct"], p["lift_ci95_bootstrap"][0], p["lift_ci95_bootstrap"][1], TEAL),
        ("Night orders/user — Fieller CI\n(Exact ratio asymptotic)", p["lift_pct"], p["lift_ci95_fieller"][0], p["lift_ci95_fieller"][1], TEAL),
        ("Night orders/user — Delta CI\n(Linearized ratio)", p["lift_pct"], p["lift_ci95_delta"][0], p["lift_ci95_delta"][1], BLUE),
        ("Night orders/user — Naive Poisson\n(Too narrow! Ignores Var/Mean ≈ 3.4)", pois["lift_pct"], pois["ci95_lift_pct"][0], pois["ci95_lift_pct"][1], AMBER),
        ("Conversion (≥1 night order)\n(n.s., p = 0.377)", conv["rel_lift_pct"], (conv["ci95_pp"][0]/100.0/conv["p_ctrl"])*100, (conv["ci95_pp"][1]/100.0/conv["p_ctrl"])*100, GRAY),
        ("Frequency (orders | ≥1 order)\n(Intensive margin, p = 2.2e-29)", cond["lift_pct"], cond["lift_ci95_bootstrap"][0], cond["lift_ci95_bootstrap"][1], BLUE),
        ("Variable CM / assigned user\n(−₹12.48/user, p = 5.5e-48)", vcm["lift_pct"], vcm["lift_ci95_bootstrap"][0], vcm["lift_ci95_bootstrap"][1], RED),
    ]
    items = items[::-1]
    fig, ax = plt.subplots(figsize=(9.2, 4.7))
    y = np.arange(len(items))
    for i, (lbl, est, lo, hi, col) in enumerate(items):
        ax.errorbar(est, i, xerr=[[est - lo], [hi - est]], fmt="o", color=col, ecolor=col, elinewidth=2.6, capsize=4.5, markersize=6.8)
        ax.text(hi + 1.1, i, f"{est:+.2f}% [{lo:+.1f}%, {hi:+.1f}%]", va="center", fontsize=7.6, color=NAVY, fontweight="bold")
    ax.axvline(0, color=NAVY, ls="--", lw=1.1)
    ax.set_yticks(y)
    ax.set_yticklabels([x[0] for x in items], fontsize=7.9)
    ax.set_xlabel("Relative Lift: Free Delivery vs. Control (%) with 95% CI")
    ax.set_title("Q12: Free-Delivery A/B Experiment — Lift vs. Value Destruction (n = 42,000)")
    ax.set_xlim(-40, 39)
    fig.tight_layout()
    fig.savefig(ASSET_DIR / "fig7_experiment_forest.png", dpi=260)
    plt.close(fig)


def fig8_forecast():
    daily = pd.read_csv(OUT_DIR / "daily_metrics_aggregate.csv")
    daily["date_ist"] = pd.to_datetime(daily["date_ist"])
    hist = daily[daily["is_night"]].groupby("date_ist", as_index=False)["orders"].sum().sort_values("date_ist")

    fc = pd.read_csv(OUT_DIR / "forecast_4w.csv")
    fc_n = fc[(fc["city_norm"] == "ALL") & (fc["segment"] == "night")].copy()
    fc_n["date_ist"] = pd.to_datetime(fc_n["date_ist"])
    fmeta = json.loads((OUT_DIR / "forecast_summary.json").read_text(encoding="utf-8"))["series"]["ALL_night"]

    fig, ax = plt.subplots(figsize=(9.0, 4.0))
    ax.plot(hist["date_ist"], hist["orders"], color=NAVY, lw=2.0, marker="o", ms=3, label="Actual Night Orders (Verified)")
    ax.plot(fc_n["date_ist"], fc_n["forecast_orders"], color=AMBER, lw=2.2, ls="--", label="4-Week Forecast (OLS Trend + DOW)")
    ax.fill_between(fc_n["date_ist"], fc_n["orders_lo95"], fc_n["orders_hi95"], color=AMBER, alpha=0.16, label="95% Prediction Interval")
    ax.fill_between(fc_n["date_ist"], fc_n["orders_lo80"], fc_n["orders_hi80"], color=AMBER, alpha=0.28, label="80% Prediction Interval")
    ax.axvline(hist["date_ist"].max(), color=RED, ls=":", lw=1.4)
    ax.text(0.015, 0.05,
            f"14-day Holdout Backtest: MAPE = {fmeta['mape_pct']:.2f}% | MAE = {fmeta['mae_orders']:.1f} orders | 95% PI cov = {fmeta['pi95_coverage_pct']:.0f}%\n"
            f"28d Projection: {fmeta['forecast_28d_orders']:,.0f} orders | ₹{fmeta['forecast_28d_net_gmv']/1e6:.2f}M Net GMV | CM = ₹{fmeta['forecast_28d_cm_inr']:,.0f} (₹{fmeta['forecast_28d_cm_per_order']:.2f}/order)",
            transform=ax.transAxes, fontsize=7.6, color=NAVY,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#F8FAFC", edgecolor=LIGHT))
    ax.set_title("Night Orders: 56-Day Actuals & Extrapolated 4-Week Forecast (23 Nov – 20 Dec 2026)")
    ax.set_ylabel("Night Orders / Day")
    ax.set_ylim(340, 660)
    ax.legend(frameon=True, facecolor="white", edgecolor=LIGHT, loc="upper right", fontsize=8.0)
    fig.autofmt_xdate(rotation=20)
    fig.tight_layout()
    fig.savefig(ASSET_DIR / "fig8_forecast_4w.png", dpi=260)
    plt.close(fig)


def main():
    fig1_utc_proof()
    fig2_weekly_launch()
    fig3_city_net_gmv_and_cm()
    fig4_unit_econ_waterfall()
    fig5_store_breakeven()
    fig6_refund_and_ontime()
    fig7_experiment_forest()
    fig8_forecast()
    print("Generated 8 PNG charts in", ASSET_DIR)


if __name__ == "__main__":
    main()
