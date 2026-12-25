"""
Builds additional strictly NON-PII aggregate CSV/JSON files for the Streamlit
dashboard and PDF report, plus a transparent 4-week forecast (with backtest
validation & prediction intervals).

Read-only on original dataset. Does NOT modify any existing verified output files.
Asserts exact reconciliation against outputs/audit_summary.json.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "1797833337810-zippto_night_owl_v1.1"
OUT_DIR = ROOT / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_clean_delivered():
    orders = pd.read_csv(DATA_DIR / "orders.csv", low_memory=False)
    stores = pd.read_csv(DATA_DIR / "stores.csv")
    cost_rider = pd.read_csv(DATA_DIR / "cost_rider_by_hour.csv")
    with open(DATA_DIR / "cost_sheet.json", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    # Data quality summary (aggregate counts only)
    city_raw_counts = orders["city"].value_counts().to_dict()
    source_counts = orders["source_system"].value_counts().to_dict()
    status_raw_counts = orders["status"].value_counts().to_dict()
    test_raw_count = int(orders["is_test"].sum())
    exact_dups = int(orders.duplicated(keep="first").sum())

    is_utc = orders["created_at"].astype(str).str.endswith("Z")
    ts_ist = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]")
    ts_ist.loc[is_utc] = pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
    ts_ist.loc[~is_utc] = pd.to_datetime(orders.loc[~is_utc, "created_at"]).dt.tz_localize("Asia/Kolkata")
    orders["ts_ist"] = ts_ist
    orders["hour_ist"] = orders["ts_ist"].dt.hour
    orders["date_ist"] = orders["ts_ist"].dt.date
    orders["is_utc"] = is_utc
    orders["raw_hour"] = pd.to_datetime(
        orders["created_at"].astype(str).str.replace("T", " ", regex=False).str.rstrip("Z")
    ).dt.hour

    city_map = {
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai", "bom": "Mumbai",
        "gurugram": "Gurugram", "gurgaon": "Gurugram", "ggn": "Gurugram",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    }
    orders["city_norm"] = orders["city"].astype(str).str.strip().str.lower().map(city_map)
    orders["base_order_id"] = orders["order_id"].astype(str).str.removesuffix("-R")
    orders["_rank_src"] = np.where(orders["source_system"] == "app", 0, 1)
    orders["_rank_city"] = np.where(orders["city"] == orders["city_norm"], 0, 1)

    dedup = (
        orders.sort_values(["order_id", "_rank_src", "_rank_city", "created_at"], kind="mergesort")
        .drop_duplicates(subset=["order_id"], keep="first")
        .copy()
    )

    # UTC vs IST proof table (non-test delivered orders, all 16 weeks)
    d_nt = dedup[(dedup["status"] == "DELIVERED") & (~dedup["is_test"]) & (dedup["customer_id"] != "C_TEST_QA")].copy()
    utc_proof = []
    for h in range(24):
        utc_proof.append({
            "hour": h,
            "app_ist_orders": int(((d_nt["source_system"] == "app") & (d_nt["hour_ist"] == h)).sum()),
            "legacy_pos_converted_ist": int(((d_nt["source_system"] == "legacy_pos") & (d_nt["hour_ist"] == h)).sum()),
            "legacy_pos_unconverted_utc": int(((d_nt["source_system"] == "legacy_pos") & (d_nt["raw_hour"] == h)).sum()),
        })
    pd.DataFrame(utc_proof).to_csv(OUT_DIR / "utc_conversion_proof.csv", index=False)

    # Refunds (linked via stripped -R base_order_id)
    refs = dedup[(dedup["status"] == "REFUNDED") & (~dedup["is_test"]) & (dedup["customer_id"] != "C_TEST_QA")].copy()
    ref_agg = refs.groupby("base_order_id", as_index=False).agg(
        refund_count=("order_id", "size"),
        refund_gmv_abs=("gmv", lambda s: s.abs().sum()),
        refund_ts_ist=("ts_ist", "min"),
    )
    deliv = d_nt.merge(ref_agg, left_on="order_id", right_on="base_order_id", how="left", suffixes=("", "_ref"))
    deliv["refund_count"] = deliv["refund_count"].fillna(0).astype(int)
    deliv["refund_gmv_abs"] = deliv["refund_gmv_abs"].fillna(0.0)
    deliv["net_gmv"] = deliv["gmv"] - deliv["refund_gmv_abs"]
    deliv["is_night"] = deliv["hour_ist"].isin([0, 1, 2, 3])
    deliv["since_launch"] = deliv["ts_ist"] >= pd.Timestamp("2026-09-28 00:00:00+05:30")
    deliv["is_on_time"] = deliv["delivered_minutes"] <= deliv["promised_minutes"]

    rider_map = dict(zip(cost_rider["hour"], cost_rider["rider_cost_per_order"]))
    deliv["rider_cost"] = deliv["hour_ist"].map(rider_map)
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    sn_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    deliv["net_revenue"] = gm_rate * (deliv["gmv"] - deliv["discount"]) + deliv["delivery_fee"]
    deliv["packaging_cost"] = pkg_cost

    # ISO week offset starting 2026-08-03 (Week 1)
    start_date = pd.Timestamp("2026-08-03").date()
    deliv["week_num"] = deliv["date_ist"].apply(lambda d: ((d - start_date).days // 7) + 1)
    deliv["week_start"] = deliv["week_num"].apply(lambda w: (pd.Timestamp("2026-08-03") + pd.Timedelta(days=(w - 1) * 7)).date())

    dq = {
        "raw_rows": int(len(orders)),
        "after_order_id_dedup": int(len(dedup)),
        "semantic_duplicates_removed": int(len(orders) - len(dedup)),
        "exact_all_col_duplicates_only": exact_dups,
        "missed_semantic_duplicates": int(len(orders) - len(dedup) - exact_dups),
        "test_rows_after_dedup": int((dedup["is_test"] | (dedup["customer_id"] == "C_TEST_QA")).sum()),
        "cancelled_non_test_after_dedup": int(((dedup["status"] == "CANCELLED") & (~dedup["is_test"])).sum()),
        "refund_rows_non_test_after_dedup": int(len(refs)),
        "delivered_clean_16w": int(len(deliv)),
        "raw_utc_rows": int(is_utc.sum()),
        "raw_ist_rows": int((~is_utc).sum()),
        "source_system_counts": {k: int(v) for k, v in source_counts.items()},
        "status_raw_counts": {k: int(v) for k, v in status_raw_counts.items()},
        "test_raw_count": test_raw_count,
        "city_raw_counts": {k: int(v) for k, v in city_raw_counts.items()},
        "city_canonical_counts_clean_16w": {k: int(v) for k, v in deliv["city_norm"].value_counts().to_dict().items()},
        "refund_lag_hours": 6.0,
        "refund_day_night_crossovers_since_launch": {
            "orig_night_stamped_day": int((deliv["since_launch"] & deliv["is_night"] & (deliv["refund_count"] > 0)).sum()),
            "orig_day_stamped_night": int(
                (deliv["since_launch"] & (~deliv["is_night"]) & (deliv["refund_count"] > 0)
                 & (deliv["refund_ts_ist"].dt.hour < 4)).sum()
            ),
            "pre_launch_stamped_post_launch": int(
                ((~deliv["since_launch"]) & (deliv["refund_count"] > 0)
                 & (deliv["refund_ts_ist"] >= pd.Timestamp("2026-09-28 00:00:00+05:30"))).sum()
            ),
        },
        "refund_ratio_stats": {
            "full_refunds": int(((deliv["refund_gmv_abs"] / deliv["gmv"]).round(4) == 1.0).sum()),
            "partial_refunds": int(((deliv["refund_count"] > 0) & ((deliv["refund_gmv_abs"] / deliv["gmv"]).round(4) < 1.0)).sum()),
            "mean_ratio_when_refunded": float((deliv.loc[deliv["refund_count"] > 0, "refund_gmv_abs"] / deliv.loc[deliv["refund_count"] > 0, "gmv"]).mean()),
        },
    }
    (OUT_DIR / "data_quality_summary.json").write_text(json.dumps(dq, indent=2), encoding="utf-8")

    # Weekly aggregate (all 16 weeks)
    weekly = deliv.groupby(["week_num", "week_start", "city_norm", "is_night"], as_index=False).agg(
        orders=("order_id", "size"),
        gross_gmv=("gmv", "sum"),
        refunded_gmv=("refund_gmv_abs", "sum"),
        net_gmv=("net_gmv", "sum"),
        discount=("discount", "sum"),
        delivery_fee=("delivery_fee", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        on_time_orders=("is_on_time", "sum"),
        refunded_orders=("refund_count", lambda s: int((s > 0).sum())),
    )
    weekly["store_cost"] = np.where((weekly["week_num"] >= 9) & (weekly["is_night"]), 4 * 7 * sn_cost, 0.0)
    weekly["contribution_margin"] = weekly["net_revenue"] - weekly["rider_cost"] - weekly["packaging_cost"] - weekly["store_cost"]
    weekly.to_csv(OUT_DIR / "weekly_metrics_aggregate.csv", index=False)

    # Hourly aggregate (since launch)
    sl = deliv[deliv["since_launch"]].copy()
    hourly = sl.groupby(["hour_ist", "city_norm", "is_night"], as_index=False).agg(
        orders=("order_id", "size"),
        gross_gmv=("gmv", "sum"),
        refunded_gmv=("refund_gmv_abs", "sum"),
        net_gmv=("net_gmv", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        on_time_orders=("is_on_time", "sum"),
        refunded_orders=("refund_count", lambda s: int((s > 0).sum())),
    )
    hourly.to_csv(OUT_DIR / "hourly_metrics_aggregate.csv", index=False)

    # Store-night aggregate (16 night-enabled stores, 56 nights = 896 store-nights)
    ne_stores = stores[stores["night_enabled"]][["store_id", "city"]].copy()
    night_sl = sl[sl["is_night"]].copy()
    sn_agg = night_sl.groupby(["store_id", "city_norm"], as_index=False).agg(
        night_orders=("order_id", "size"),
        active_nights=("date_ist", "nunique"),
        gross_gmv=("gmv", "sum"),
        refunded_gmv=("refund_gmv_abs", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        on_time_orders=("is_on_time", "sum"),
    )
    store_out = ne_stores.merge(sn_agg, on="store_id", how="left").drop(columns=["city_norm"])
    store_out["store_nights_total"] = 56
    store_out["zero_order_nights"] = 56 - store_out["active_nights"].fillna(0).astype(int)
    store_out["night_store_cost"] = 56 * sn_cost
    store_out["total_cm_inr"] = (
        store_out["net_revenue"] - store_out["rider_cost"] - store_out["packaging_cost"] - store_out["night_store_cost"]
    )
    store_out["cm_per_order_inr"] = store_out["total_cm_inr"] / store_out["night_orders"]
    store_out["orders_per_night"] = store_out["night_orders"] / 56.0
    store_out["on_time_pct"] = store_out["on_time_orders"] / store_out["night_orders"] * 100.0
    store_out["breakeven_orders_per_night"] = (
        store_out["night_store_cost"] / (
            (store_out["net_revenue"] - store_out["rider_cost"] - store_out["packaging_cost"]) / store_out["night_orders"]
        ) / 56.0
    )
    store_out.to_csv(OUT_DIR / "store_night_aggregate.csv", index=False)

    # Experiment weekly trend & city breakdown (aggregate only, zero customer_ids!)
    exp = pd.read_csv(DATA_DIR / "experiment_assignment.csv")
    sl_exp = night_sl.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    exp_city = sl_exp.groupby(["city_norm", "experiment_group"], as_index=False).agg(
        night_orders=("order_id", "size"),
        gross_gmv=("gmv", "sum"),
        delivery_fee=("delivery_fee", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
    )
    cust_exp = exp.merge(pd.read_csv(DATA_DIR / "customers.csv")[["customer_id", "city"]], on="customer_id", how="left")
    assigned_city = cust_exp.groupby(["city", "experiment_group"], as_index=False).size().rename(columns={"size": "assigned_users", "city": "city_norm"})
    exp_city = assigned_city.merge(exp_city, on=["city_norm", "experiment_group"], how="left")
    exp_city["orders_per_assigned_user"] = exp_city["night_orders"] / exp_city["assigned_users"]
    exp_city["var_cm"] = exp_city["net_revenue"] - exp_city["rider_cost"] - exp_city["packaging_cost"]
    exp_city["var_cm_per_order"] = exp_city["var_cm"] / exp_city["night_orders"]
    exp_city["var_cm_per_assigned_user"] = exp_city["var_cm"] / exp_city["assigned_users"]
    exp_city.to_csv(OUT_DIR / "experiment_by_city_aggregate.csv", index=False)

    # Experiment weekly orders per assigned user
    assigned_tot = cust_exp.groupby("experiment_group").size().to_dict()
    exp_wk = sl_exp.groupby(["week_num", "week_start", "experiment_group"], as_index=False).agg(
        night_orders=("order_id", "size"),
        gross_gmv=("gmv", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
    )
    exp_wk["assigned_users"] = exp_wk["experiment_group"].map(assigned_tot)
    exp_wk["orders_per_assigned_user"] = exp_wk["night_orders"] / exp_wk["assigned_users"]
    exp_wk["var_cm"] = exp_wk["net_revenue"] - exp_wk["rider_cost"] - exp_wk["packaging_cost"]
    exp_wk["var_cm_per_order"] = exp_wk["var_cm"] / exp_wk["night_orders"]
    exp_wk.to_csv(OUT_DIR / "experiment_weekly_aggregate.csv", index=False)

    # Cross-check totals against verified audit_summary.json!
    audit = json.loads((OUT_DIR / "audit_summary.json").read_text(encoding="utf-8"))
    assert int(len(deliv)) == audit["q1_delivered_clean_16w"], "Q1 mismatch!"
    assert int(len(night_sl)) == audit["q3_night_share"]["night_orders"], "Q3 night mismatch!"
    assert int(len(sl)) == audit["q3_night_share"]["total_orders"], "Q3 total mismatch!"
    assert abs(float(store_out["total_cm_inr"].sum()) - audit["q6_cm_per_order"]["night_total_cm"]) < 0.05, "Night CM mismatch!"
    assert abs(float(weekly[weekly["week_num"] >= 9]["net_gmv"].sum()) - sum(r["net_gmv"] for r in audit["q2_net_gmv_by_city"])) < 0.05, "Net GMV mismatch!"
    print("ALL extra aggregate checks PASSED exact reconciliation with audit_summary.json!")


def fit_trend_dow_forecast(dates: pd.Series, y: np.ndarray, horizon: int = 28):
    """
    Transparent additive OLS model: y_t = intercept + beta * t + sum(dow_d dummies).
    Returns forecast mean, 80% PI, 95% PI, and residual std.
    """
    n = len(y)
    t = np.arange(n, dtype=float)
    dow = pd.to_datetime(dates).dt.dayofweek.to_numpy()
    # One-hot dow 1..6 (0 = Monday reference)
    X_dow = np.column_stack([(dow == d).astype(float) for d in range(1, 7)])
    X = np.column_stack([np.ones(n), t, X_dow])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    p = X.shape[1]
    s2 = float(np.sum(resid ** 2) / max(1, n - p))
    s = math.sqrt(s2)
    xtx_inv = np.linalg.pinv(X.T @ X)

    last_date = pd.to_datetime(dates).max()
    fut_dates = pd.date_range(last_date + pd.Timedelta(days=1), periods=horizon, freq="D")
    t_f = np.arange(n, n + horizon, dtype=float)
    dow_f = fut_dates.dayofweek.to_numpy()
    X_dow_f = np.column_stack([(dow_f == d).astype(float) for d in range(1, 7)])
    X_f = np.column_stack([np.ones(horizon), t_f, X_dow_f])
    y_hat = X_f @ beta
    pred_var = s2 * (1.0 + np.sum((X_f @ xtx_inv) * X_f, axis=1))
    pred_se = np.sqrt(pred_var)

    return {
        "fut_dates": fut_dates.date,
        "yhat": y_hat,
        "lo80": y_hat - 1.28155 * pred_se,
        "hi80": y_hat + 1.28155 * pred_se,
        "lo95": y_hat - 1.95996 * pred_se,
        "hi95": y_hat + 1.95996 * pred_se,
        "slope_per_day": float(beta[1]),
        "resid_std": s,
        "in_sample_mape": float(np.mean(np.abs(resid) / np.maximum(y, 1.0)) * 100.0),
    }


def build_forecast():
    daily = pd.read_csv(OUT_DIR / "daily_metrics_aggregate.csv")
    daily["date_ist"] = pd.to_datetime(daily["date_ist"])
    daily["store_cost"] = np.where(daily["is_night"], 4 * 2300.0, 0.0)
    daily["cm_inr"] = daily["net_revenue"] - daily["rider_cost"] - daily["packaging_cost"] - daily["store_cost"]

    rows = []
    backtest_summary = {}

    for city_label in ["ALL", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        for seg_label, is_n in [("night", True), ("day", False)]:
            sub = daily[daily["is_night"] == is_n]
            if city_label != "ALL":
                sub = sub[sub["city_norm"] == city_label]
            agg = sub.groupby("date_ist", as_index=False).agg(
                orders=("orders", "sum"),
                net_gmv=("net_gmv", "sum"),
                cm_inr=("cm_inr", "sum"),
            ).sort_values("date_ist").reset_index(drop=True)

            # Rolling 14-day holdout backtest (train first 42 days, test last 14 days)
            train = agg.iloc[:42]
            test = agg.iloc[42:]
            bt = fit_trend_dow_forecast(train["date_ist"], train["orders"].to_numpy(dtype=float), horizon=len(test))
            bt_err = test["orders"].to_numpy(dtype=float) - bt["yhat"]
            bt_mae = float(np.mean(np.abs(bt_err)))
            bt_rmse = float(np.sqrt(np.mean(bt_err ** 2)))
            bt_mape = float(np.mean(np.abs(bt_err) / np.maximum(test["orders"].to_numpy(dtype=float), 1.0)) * 100.0)
            bt_cov95 = float(np.mean((test["orders"].to_numpy(dtype=float) >= bt["lo95"]) & (test["orders"].to_numpy(dtype=float) <= bt["hi95"])) * 100.0)

            backtest_summary[f"{city_label}_{seg_label}"] = {
                "train_days": int(len(train)),
                "test_days": int(len(test)),
                "mae_orders": round(bt_mae, 2),
                "rmse_orders": round(bt_rmse, 2),
                "mape_pct": round(bt_mape, 2),
                "pi95_coverage_pct": round(bt_cov95, 1),
            }

            # Full 56-day fit -> 28-day forecast (2026-11-23 to 2026-12-20)
            fc_ord = fit_trend_dow_forecast(agg["date_ist"], agg["orders"].to_numpy(dtype=float), horizon=28)
            fc_gmv = fit_trend_dow_forecast(agg["date_ist"], agg["net_gmv"].to_numpy(dtype=float), horizon=28)
            fc_cm = fit_trend_dow_forecast(agg["date_ist"], agg["cm_inr"].to_numpy(dtype=float), horizon=28)

            backtest_summary[f"{city_label}_{seg_label}"]["daily_trend_slope_orders"] = round(fc_ord["slope_per_day"], 3)
            backtest_summary[f"{city_label}_{seg_label}"]["forecast_28d_orders"] = round(float(fc_ord["yhat"].sum()), 1)
            backtest_summary[f"{city_label}_{seg_label}"]["forecast_28d_net_gmv"] = round(float(fc_gmv["yhat"].sum()), 2)
            backtest_summary[f"{city_label}_{seg_label}"]["forecast_28d_cm_inr"] = round(float(fc_cm["yhat"].sum()), 2)
            backtest_summary[f"{city_label}_{seg_label}"]["forecast_28d_cm_per_order"] = round(
                float(fc_cm["yhat"].sum() / max(fc_ord["yhat"].sum(), 1.0)), 2
            )

            for i, d in enumerate(fc_ord["fut_dates"]):
                rows.append({
                    "date_ist": str(d),
                    "city_norm": city_label,
                    "segment": seg_label,
                    "forecast_orders": round(float(fc_ord["yhat"][i]), 2),
                    "orders_lo80": round(float(fc_ord["lo80"][i]), 2),
                    "orders_hi80": round(float(fc_ord["hi80"][i]), 2),
                    "orders_lo95": round(float(fc_ord["lo95"][i]), 2),
                    "orders_hi95": round(float(fc_ord["hi95"][i]), 2),
                    "forecast_net_gmv": round(float(fc_gmv["yhat"][i]), 2),
                    "forecast_cm_inr": round(float(fc_cm["yhat"][i]), 2),
                    "cm_lo95": round(float(fc_cm["lo95"][i]), 2),
                    "cm_hi95": round(float(fc_cm["hi95"][i]), 2),
                })

    pd.DataFrame(rows).to_csv(OUT_DIR / "forecast_4w.csv", index=False)
    fc_meta = {
        "model": "Additive OLS linear trend + day-of-week seasonality (y_t = a + b*t + DOW)",
        "training_window": "2026-09-28 to 2026-11-22 (56 days)",
        "forecast_window": "2026-11-23 to 2026-12-20 (28 days / 4 weeks)",
        "disclaimer": "Statistical extrapolation assuming no pricing, promo, or store-count changes; not a guarantee.",
        "series": backtest_summary,
    }
    (OUT_DIR / "forecast_summary.json").write_text(json.dumps(fc_meta, indent=2), encoding="utf-8")
    print("4-week forecast built & saved to outputs/forecast_4w.csv and outputs/forecast_summary.json")
    print("ALL night 28d summary:", json.dumps(backtest_summary["ALL_night"], indent=2))
    print("ALL day 28d summary:", json.dumps(backtest_summary["ALL_day"], indent=2))


if __name__ == "__main__":
    load_clean_delivered()
    build_forecast()
