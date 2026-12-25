"""
Generates outputs/experiment_audit_extended.json containing strictly NON-PII
extended experiment diagnostics discovered during final audit:
  - Weekly lift & novelty decay (Wk 9 -> Wk 16) + H2-H1 DiD test
  - Order-level parity (AOV, discount, refund rate, SLA, var CM/order)
  - City-level SRM chi-square tests
  - Promo code breakdown (NIGHT15 vs SAVE15)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "1797833337810-zippto_night_owl_v1.1"
OUT = ROOT / "outputs"


def main():
    orders = pd.read_csv(DATA / "orders.csv", low_memory=False)
    cust = pd.read_csv(DATA / "customers.csv")
    exp = pd.read_csv(DATA / "experiment_assignment.csv")
    cr = pd.read_csv(DATA / "cost_rider_by_hour.csv")

    is_utc = orders["created_at"].astype(str).str.endswith("Z")
    ts = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]")
    ts.loc[is_utc] = pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
    ts.loc[~is_utc] = pd.to_datetime(orders.loc[~is_utc, "created_at"]).dt.tz_localize("Asia/Kolkata")
    orders["ts_ist"] = ts
    orders["hour_ist"] = ts.dt.hour
    orders["date_ist"] = ts.dt.date

    dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()
    deliv = dedup[(dedup["status"] == "DELIVERED") & (~dedup["is_test"])].copy()
    refs = dedup[(dedup["status"] == "REFUNDED") & (~dedup["is_test"])].copy()
    refs["base_oid"] = refs["order_id"].str.removesuffix("-R")
    deliv = deliv.merge(
        refs.groupby("base_oid", as_index=False)["gmv"].sum().rename(columns={"gmv": "ref_gmv"}),
        left_on="order_id", right_on="base_oid", how="left",
    )
    deliv["ref_gmv"] = deliv["ref_gmv"].fillna(0.0)
    deliv["is_night"] = deliv["hour_ist"] < 4
    deliv["sl"] = deliv["ts_ist"] >= pd.Timestamp("2026-09-28 00:00:00+05:30")
    deliv["net_rev"] = 0.22 * (deliv["gmv"] - deliv["discount"]) + deliv["delivery_fee"]
    deliv["rider_cost"] = deliv["hour_ist"].map(dict(zip(cr["hour"], cr["rider_cost_per_order"])))
    deliv["var_cm"] = deliv["net_rev"] - deliv["rider_cost"] - 7.0
    deliv["week_num"] = deliv["date_ist"].apply(lambda d: ((d - pd.Timestamp("2026-08-03").date()).days // 7) + 1)

    sl_n = deliv[deliv["sl"] & deliv["is_night"]].merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    an = exp["experiment_group"].value_counts().to_dict()

    # Order-level group summary
    group_parity = {}
    for grp, g in sl_n.groupby("experiment_group"):
        group_parity[grp] = {
            "orders": int(len(g)),
            "aov_gross_inr": round(float(g["gmv"].mean()), 4),
            "aov_net_inr": round(float((g["gmv"] + g["ref_gmv"]).mean()), 4),
            "avg_discount_inr": round(float(g["discount"].mean()), 4),
            "avg_delivery_fee_inr": round(float(g["delivery_fee"].mean()), 4),
            "refund_rate_pct": round(float(-g["ref_gmv"].sum() / g["gmv"].sum() * 100.0), 4),
            "on_time_pct": round(float((g["delivered_minutes"] <= g["promised_minutes"]).mean() * 100.0), 4),
            "var_cm_per_order_inr": round(float(g["var_cm"].mean()), 4),
        }

    # Welch tests on order-level AOV, discount, var_cm
    welch_order = {}
    for col in ["gmv", "discount", "var_cm"]:
        xt = sl_n[sl_n["experiment_group"] == "free_delivery"][col].to_numpy()
        xc = sl_n[sl_n["experiment_group"] == "control"][col].to_numpy()
        mt, mc = float(xt.mean()), float(xc.mean())
        se = math.sqrt(float(xt.var(ddof=1)) / len(xt) + float(xc.var(ddof=1)) / len(xc))
        z = (mt - mc) / se
        p = math.erfc(abs(z) / math.sqrt(2.0))
        welch_order[col] = {
            "treat_mean": round(mt, 4),
            "ctrl_mean": round(mc, 4),
            "diff": round(mt - mc, 4),
            "ci95": [round(mt - mc - 1.96 * se, 4), round(mt - mc + 1.96 * se, 4)],
            "z_stat": round(z, 3),
            "p_value": p,
        }

    # Weekly novelty decay
    weekly_lift = []
    for w in range(9, 17):
        sub = sl_n[sl_n["week_num"] == w]
        nt = int((sub["experiment_group"] == "free_delivery").sum())
        nc = int((sub["experiment_group"] == "control").sum())
        rt_w, rc_w = nt / an["free_delivery"], nc / an["control"]
        weekly_lift.append({
            "week_num": w,
            "treat_orders_per_user": round(rt_w, 6),
            "ctrl_orders_per_user": round(rc_w, 6),
            "lift_pct": round((rt_w / rc_w - 1.0) * 100.0, 2),
        })

    # H2 - H1 DiD novelty test
    u_h1 = sl_n[sl_n["week_num"].isin([9, 10, 11, 12])].groupby("customer_id").size()
    u_h2 = sl_n[sl_n["week_num"].isin([13, 14, 15, 16])].groupby("customer_id").size()
    eu = exp[["customer_id", "experiment_group"]].copy()
    eu["delta"] = eu["customer_id"].map(u_h2).fillna(0) - eu["customer_id"].map(u_h1).fillna(0)
    dt = eu[eu["experiment_group"] == "free_delivery"]["delta"].to_numpy()
    dc = eu[eu["experiment_group"] == "control"]["delta"].to_numpy()
    se_d = math.sqrt(float(dt.var(ddof=1)) / len(dt) + float(dc.var(ddof=1)) / len(dc))
    z_d = float(dt.mean() - dc.mean()) / se_d
    p_d = math.erfc(abs(z_d) / math.sqrt(2.0))

    h1_sub = sl_n[sl_n["week_num"].isin([9, 10, 11, 12])]
    h2_sub = sl_n[sl_n["week_num"].isin([13, 14, 15, 16])]
    h1_lift = ((h1_sub["experiment_group"] == "free_delivery").sum() / an["free_delivery"]) / ((h1_sub["experiment_group"] == "control").sum() / an["control"]) - 1.0
    h2_lift = ((h2_sub["experiment_group"] == "free_delivery").sum() / an["free_delivery"]) / ((h2_sub["experiment_group"] == "control").sum() / an["control"]) - 1.0

    # City-level SRM
    ec = exp.merge(cust[["customer_id", "city"]], on="customer_id")
    city_srm = []
    for city, g in ec.groupby("city"):
        vc = g["experiment_group"].value_counts()
        nt, nc = int(vc["free_delivery"]), int(vc["control"])
        n = nt + nc
        chi2 = ((nt - n / 2.0) ** 2 + (nc - n / 2.0) ** 2) / (n / 2.0)
        p = math.erfc(math.sqrt(chi2 / 2.0))
        city_srm.append({"city": city, "treat": nt, "ctrl": nc, "chi2": round(chi2, 4), "p_value": round(p, 4)})

    # NIGHT15 promo summary
    night_promos = {}
    for code, g in sl_n.groupby(sl_n["promo_code"].fillna("NONE")):
        night_promos[code] = {
            "orders": int(len(g)),
            "avg_gmv": round(float(g["gmv"].mean()), 2),
            "avg_discount": round(float(g["discount"].mean()), 2),
            "avg_var_cm": round(float(g["var_cm"].mean()), 2),
        }

    out = {
        "group_order_parity": group_parity,
        "welch_order_tests": welch_order,
        "weekly_novelty_decay": weekly_lift,
        "novelty_half_split": {
            "first_half_wk9_12_lift_pct": round(float(h1_lift * 100.0), 2),
            "second_half_wk13_16_lift_pct": round(float(h2_lift * 100.0), 2),
            "did_h2_minus_h1_ord_per_user": round(float(dt.mean() - dc.mean()), 4),
            "did_se": round(se_d, 4),
            "did_z": round(z_d, 3),
            "did_p_value": p_d,
        },
        "city_srm": city_srm,
        "night_promo_summary": night_promos,
    }
    (OUT / "experiment_audit_extended.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Wrote outputs/experiment_audit_extended.json")
    print("Novelty DiD p-value:", f"{p_d:.3e}")


if __name__ == "__main__":
    main()
