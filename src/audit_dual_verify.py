"""
Zippto Night Owl v1.1 - Dual-Method Verification & Statistical Audit
====================================================================
Method 1: SQLite SQL (sql/audit_and_metrics.sql) executed on raw loaded tables
Method 2: Independent Python / pandas / NumPy vectorized pipeline

Saves ONLY non-PII aggregate results to outputs/.
Does NOT modify, move, rename, or delete any original dataset files.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "1797833337810-zippto_night_owl_v1.1"
SQL_PATH = ROOT / "sql" / "audit_and_metrics.sql"
OUT_DIR = ROOT / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# ----------------------------------------------------------------------------
# Pure-Python exact statistical functions (no scipy dependency required)
# ----------------------------------------------------------------------------
def norm_cdf(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


def norm_sf_two_sided(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2.0))


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for regularized incomplete beta I_x(a, b) (Numerical Recipes)."""
    MAXIT = 200
    EPS = 3.0e-15
    FPMIN = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < EPS:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def student_t_two_sided_p(t_stat: float, df: float) -> float:
    x = df / (df + t_stat * t_stat)
    return betainc(0.5 * df, 0.5, x)


def student_t_crit_95(df: float) -> float:
    """Solve P(|T_df| <= t) = 0.95 via bisection."""
    lo, hi = 1.9, 2.5
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if student_t_two_sided_p(mid, df) > 0.05:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def chi2_1df_p(chi2_stat: float) -> float:
    return math.erfc(math.sqrt(chi2_stat / 2.0))


def welch_test(x_treat: np.ndarray, x_ctrl: np.ndarray, rng: np.random.Generator, n_boot: int = 20000) -> dict:
    nt, nc = len(x_treat), len(x_ctrl)
    mt, mc = float(np.mean(x_treat)), float(np.mean(x_ctrl))
    vt, vc = float(np.var(x_treat, ddof=1)), float(np.var(x_ctrl, ddof=1))
    diff = mt - mc
    se_diff = math.sqrt(vt / nt + vc / nc)
    t_stat = diff / se_diff
    df = (vt / nt + vc / nc) ** 2 / ((vt / nt) ** 2 / (nt - 1) + (vc / nc) ** 2 / (nc - 1))
    t_crit = student_t_crit_95(df)
    p_welch = student_t_two_sided_p(t_stat, df)
    p_z = norm_sf_two_sided(t_stat)

    diff_ci = (diff - t_crit * se_diff, diff + t_crit * se_diff)

    # Relative lift (%) CIs: Delta method & Fieller's theorem
    lift_pct = (diff / mc) * 100.0 if mc != 0 else float("nan")
    if mc > 0:
        ratio = mt / mc
        se_ratio_delta = math.sqrt((vt / nt) / (mc ** 2) + (mt ** 2 * vc / nc) / (mc ** 4))
        lift_ci_delta = ((ratio - 1.0 - 1.9599639845 * se_ratio_delta) * 100.0,
                         (ratio - 1.0 + 1.9599639845 * se_ratio_delta) * 100.0)
        # Fieller's exact asymptotic CI for ratio mt / mc
        z = 1.959963984540054
        g = (z ** 2) * (vc / nc) / (mc ** 2)
        se_sq_t = vt / nt
        se_sq_c = vc / nc
        mid = ratio
        disc = max(0.0, (1.0 - g) * se_sq_t / (mc ** 2) + (ratio ** 2) * se_sq_c / (mc ** 2))
        lo_f = (mid - z * math.sqrt(disc)) / (1.0 - g)
        hi_f = (mid + z * math.sqrt(disc)) / (1.0 - g)
        lift_ci_fieller = ((lo_f - 1.0) * 100.0, (hi_f - 1.0) * 100.0)
    else:
        lift_ci_delta = (float("nan"), float("nan"))
        lift_ci_fieller = (float("nan"), float("nan"))

    # Multinomial/frequency-count bootstrap (exact for integer arrays, super fast & exact!)
    # Fallback to chunked direct bootstrap for floats
    is_int = np.all(x_treat == np.floor(x_treat)) and np.all(x_ctrl == np.floor(x_ctrl))
    if is_int:
        ut, ct = np.unique(x_treat.astype(np.int64), return_counts=True)
        uc, cc = np.unique(x_ctrl.astype(np.int64), return_counts=True)
        pt = ct / nt
        pc = cc / nc
        bt_counts = rng.multinomial(nt, pt, size=n_boot)
        bc_counts = rng.multinomial(nc, pc, size=n_boot)
        boot_mt = (bt_counts @ ut) / nt
        boot_mc = (bc_counts @ uc) / nc
    else:
        boot_mt = np.empty(n_boot)
        boot_mc = np.empty(n_boot)
        for i in range(n_boot):
            boot_mt[i] = x_treat[rng.integers(0, nt, size=nt)].mean()
            boot_mc[i] = x_ctrl[rng.integers(0, nc, size=nc)].mean()
    boot_diff = boot_mt - boot_mc
    boot_lift = (boot_diff / boot_mc) * 100.0
    diff_ci_boot = (float(np.percentile(boot_diff, 2.5)), float(np.percentile(boot_diff, 97.5)))
    lift_ci_boot = (float(np.percentile(boot_lift, 2.5)), float(np.percentile(boot_lift, 97.5)))

    return {
        "n_treat": nt,
        "n_ctrl": nc,
        "mean_treat": mt,
        "mean_ctrl": mc,
        "sd_treat": math.sqrt(vt),
        "sd_ctrl": math.sqrt(vc),
        "abs_diff": diff,
        "se_diff": se_diff,
        "t_stat": t_stat,
        "welch_df": df,
        "t_crit_95": t_crit,
        "p_value_welch": p_welch,
        "p_value_z": p_z,
        "diff_ci95_welch": list(diff_ci),
        "diff_ci95_bootstrap": list(diff_ci_boot),
        "lift_pct": lift_pct,
        "lift_ci95_delta": list(lift_ci_delta),
        "lift_ci95_fieller": list(lift_ci_fieller),
        "lift_ci95_bootstrap": list(lift_ci_boot),
        "n_boot": n_boot,
    }


def two_prop_z_test(k1: int, n1: int, k2: int, n2: int) -> dict:
    p1 = k1 / n1
    p2 = k2 / n2
    diff = p1 - p2
    p_pool = (k1 + k2) / (n1 + n2)
    se_pool = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2))
    se_unpool = math.sqrt(p1 * (1.0 - p1) / n1 + p2 * (1.0 - p2) / n2)
    z = diff / se_pool
    z_crit = 1.959963984540054
    return {
        "p_treat": p1,
        "p_ctrl": p2,
        "diff_pp": diff * 100.0,
        "ci95_pp": [(diff - z_crit * se_unpool) * 100.0, (diff + z_crit * se_unpool) * 100.0],
        "rel_lift_pct": ((p1 / p2) - 1.0) * 100.0,
        "z_stat": z,
        "p_value": norm_sf_two_sided(z),
    }


def poisson_rate_ratio_test(sum_t: int, n_t: int, sum_c: int, n_c: int) -> dict:
    """Conditional exact-approx (log rate ratio Wald) test for Poisson counts."""
    r_t = sum_t / n_t
    r_c = sum_c / n_c
    log_rr = math.log(r_t / r_c)
    se_log_rr = math.sqrt(1.0 / sum_t + 1.0 / sum_c)
    z = log_rr / se_log_rr
    z_crit = 1.959963984540054
    ci_lo = (math.exp(log_rr - z_crit * se_log_rr) - 1.0) * 100.0
    ci_hi = (math.exp(log_rr + z_crit * se_log_rr) - 1.0) * 100.0
    return {
        "rate_treat": r_t,
        "rate_ctrl": r_c,
        "lift_pct": ((r_t / r_c) - 1.0) * 100.0,
        "ci95_lift_pct": [ci_lo, ci_hi],
        "z_stat": z,
        "p_value": norm_sf_two_sided(z),
        "note": "Assumes Poisson (Var = Mean); compare to Welch/bootstrap for overdispersion check",
    }


# ----------------------------------------------------------------------------
# Load raw files
# ----------------------------------------------------------------------------
def load_raw():
    orders = pd.read_csv(DATA_DIR / "orders.csv", low_memory=False)
    customers = pd.read_csv(DATA_DIR / "customers.csv")
    stores = pd.read_csv(DATA_DIR / "stores.csv")
    riders = pd.read_csv(DATA_DIR / "riders.csv")
    exp = pd.read_csv(DATA_DIR / "experiment_assignment.csv")
    cost_rider = pd.read_csv(DATA_DIR / "cost_rider_by_hour.csv")
    with open(DATA_DIR / "cost_sheet.json", encoding="utf-8") as f:
        cost_sheet = json.load(f)
    return orders, customers, stores, riders, exp, cost_rider, cost_sheet


# ----------------------------------------------------------------------------
# Method 1: SQLite SQL Pipeline
# ----------------------------------------------------------------------------
def run_method_sql(orders, customers, stores, riders, exp, cost_rider) -> dict:
    conn = sqlite3.connect(":memory:")
    orders.to_sql("raw_orders", conn, index=False)
    customers.to_sql("raw_customers", conn, index=False)
    stores.to_sql("raw_stores", conn, index=False)
    riders.to_sql("raw_riders", conn, index=False)
    exp.to_sql("raw_experiment_assignment", conn, index=False)
    cost_rider.to_sql("raw_cost_rider_by_hour", conn, index=False)

    sql_text = SQL_PATH.read_text(encoding="utf-8")
    # Split off view definitions vs [Qx] queries
    marker = "-- THE 12 BUSINESS QUESTION QUERIES"
    ddl_part, q_part = sql_text.split(marker, 1)
    # Materialize views as indexed tables in-memory for fast execution of identical SQL logic
    ddl_mat = ddl_part.replace("DROP VIEW IF EXISTS", "DROP TABLE IF EXISTS").replace("CREATE VIEW", "CREATE TABLE")
    conn.executescript(ddl_mat)
    conn.executescript("""
        CREATE INDEX idx_dedup_oid ON v_orders_dedup(order_id);
        CREATE INDEX idx_deliv_oid ON v_delivered_clean(order_id);
        CREATE INDEX idx_deliv_sl_n ON v_delivered_clean(since_launch, is_night);
        CREATE INDEX idx_ref_boid ON v_refunds_clean(base_order_id);
        CREATE INDEX idx_dwr_sl_n ON v_delivered_with_refunds(since_launch, is_night, city);
        CREATE INDEX idx_econ_n_c ON v_order_economics(is_night, city);
    """)

    # Extract each [Qn] query
    queries = {}
    current_key = None
    buf = []
    for line in q_part.splitlines():
        s = line.strip()
        if s.startswith("-- [Q") and s.endswith("]"):
            if current_key and buf:
                queries[current_key] = "\n".join(buf).strip()
            current_key = s.replace("-- [", "").replace("]", "")
            buf = []
        elif current_key is not None:
            buf.append(line)
            if s.endswith(";"):
                queries[current_key] = "\n".join(buf).strip()
                current_key = None
                buf = []

    res = {}
    for k, q in queries.items():
        res[k] = pd.read_sql_query(q, conn)

    # Extra SQL audit checks
    res["audit_utc_crosscheck"] = pd.read_sql_query(
        """
        SELECT source_system,
               SUM(CASE WHEN created_at_raw LIKE '%Z' THEN 1 ELSE 0 END) AS ends_z,
               SUM(CASE WHEN created_at_raw NOT LIKE '%Z' THEN 1 ELSE 0 END) AS no_z,
               COUNT(*) AS total
        FROM v_orders_standardized
        GROUP BY source_system
        """,
        conn,
    )
    res["audit_dup_breakdown"] = pd.read_sql_query(
        """
        SELECT status, is_test,
               COUNT(*) AS raw_rows,
               COUNT(DISTINCT order_id) AS unique_order_ids,
               COUNT(*) - COUNT(DISTINCT order_id) AS dup_rows_removed
        FROM v_orders_standardized
        GROUP BY status, is_test
        ORDER BY status, is_test
        """,
        conn,
    )
    res["audit_store_nights"] = pd.read_sql_query(
        """
        SELECT COUNT(*) AS total_store_nights,
               SUM(CASE WHEN night_order_count = 0 THEN 1 ELSE 0 END) AS zero_order_nights,
               MIN(night_order_count) AS min_orders,
               MAX(night_order_count) AS max_orders,
               ROUND(SUM(night_store_cost_inr), 2) AS total_store_cost
        FROM v_store_night_spine
        """,
        conn,
    )
    res["audit_unmapped_city"] = pd.read_sql_query(
        "SELECT COUNT(*) AS n FROM v_orders_standardized WHERE city = 'UNKNOWN'", conn
    )
    res["audit_orphan_refunds"] = pd.read_sql_query(
        """
        SELECT COUNT(*) AS orphan_refunds
        FROM v_refunds_clean r
        LEFT JOIN v_delivered_clean d ON r.base_order_id = d.order_id
        WHERE d.order_id IS NULL
        """,
        conn,
    )
    res["audit_hour_check"] = pd.read_sql_query(
        """
        SELECT hour_ist, COUNT(*) AS orders
        FROM v_delivered_clean
        WHERE since_launch = 1
        GROUP BY hour_ist
        ORDER BY hour_ist
        """,
        conn,
    )
    conn.close()
    return res


# ----------------------------------------------------------------------------
# Method 2: Independent Python / pandas / NumPy Pipeline
# ----------------------------------------------------------------------------
def run_method_python(orders, customers, stores, riders, exp, cost_rider, cost_sheet) -> dict:
    df = orders.copy()
    raw_rows = len(df)
    raw_utc_by_z = int(df["created_at"].astype(str).str.endswith("Z").sum())
    raw_utc_by_src = int((df["source_system"] == "legacy_pos").sum())

    # Convert timestamps independently using pandas timezone-aware arithmetic
    is_utc = df["created_at"].astype(str).str.endswith("Z")
    ts_ist = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, Asia/Kolkata]")
    ts_ist.loc[is_utc] = pd.to_datetime(df.loc[is_utc, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
    ts_ist.loc[~is_utc] = pd.to_datetime(df.loc[~is_utc, "created_at"]).dt.tz_localize("Asia/Kolkata")
    df["ts_ist"] = ts_ist
    df["hour_ist"] = df["ts_ist"].dt.hour
    df["date_ist"] = df["ts_ist"].dt.date
    df["is_night"] = df["hour_ist"].isin([0, 1, 2, 3])
    df["since_launch"] = df["ts_ist"] >= pd.Timestamp("2026-09-28 00:00:00+05:30")

    # Normalize city using independent lookup from stores & regex/prefix rules
    city_map = {
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai", "bom": "Mumbai",
        "gurugram": "Gurugram", "gurgaon": "Gurugram", "ggn": "Gurugram",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    }
    df["city_norm"] = df["city"].astype(str).str.strip().str.lower().map(city_map)
    assert df["city_norm"].notna().all(), "Unmapped city found!"

    # Audit exact all-col duplicates vs semantic order_id duplicates
    exact_all_col_dups = int(orders.duplicated(keep="first").sum())
    df["base_order_id"] = df["order_id"].astype(str).str.removesuffix("-R")

    # Deduplicate by order_id (preferring 'app' then canonical city)
    df["_rank_src"] = np.where(df["source_system"] == "app", 0, 1)
    df["_rank_city"] = np.where(df["city"] == df["city_norm"], 0, 1)
    df_sorted = df.sort_values(["order_id", "_rank_src", "_rank_city", "created_at"], kind="mergesort")
    dedup = df_sorted.drop_duplicates(subset=["order_id"], keep="first").copy()
    dup_removed_total = raw_rows - len(dedup)

    # Verify zero semantic duplicates remain with different order_id
    check_event_dups = int(
        dedup.duplicated(subset=["customer_id", "store_id", "ts_ist", "status", "gmv"]).sum()
    )

    # Clean delivered & refunds
    is_real = (~dedup["is_test"]) & (dedup["customer_id"] != "C_TEST_QA")
    deliv = dedup[(dedup["status"] == "DELIVERED") & is_real].copy()
    refs = dedup[(dedup["status"] == "REFUNDED") & is_real].copy()

    ref_agg = refs.groupby("base_order_id", as_index=False).agg(
        refund_count=("order_id", "size"),
        refund_gmv_neg=("gmv", "sum"),
        refund_ts_ist=("ts_ist", "min"),
    )
    ref_agg["refund_gmv_abs"] = ref_agg["refund_gmv_neg"].abs()

    deliv = deliv.merge(ref_agg, left_on="order_id", right_on="base_order_id", how="left", suffixes=("", "_ref"))
    deliv["refund_count"] = deliv["refund_count"].fillna(0).astype(int)
    deliv["refund_gmv_neg"] = deliv["refund_gmv_neg"].fillna(0.0)
    deliv["refund_gmv_abs"] = deliv["refund_gmv_abs"].fillna(0.0)
    deliv["net_gmv"] = deliv["gmv"] + deliv["refund_gmv_neg"]
    deliv["is_on_time"] = deliv["delivered_minutes"] <= deliv["promised_minutes"]

    # Join rider costs
    rider_map = dict(zip(cost_rider["hour"], cost_rider["rider_cost_per_order"]))
    deliv["rider_cost"] = deliv["hour_ist"].map(rider_map)
    assert deliv["rider_cost"].notna().all()

    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    store_night_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    deliv["net_revenue"] = gm_rate * (deliv["gmv"] - deliv["discount"]) + deliv["delivery_fee"]
    deliv["packaging_cost"] = pkg_cost

    # Since launch subsets
    sl = deliv[deliv["since_launch"]].copy()
    night_sl = sl[sl["is_night"]].copy()
    day_sl = sl[~sl["is_night"]].copy()

    # Complete store-night spine (including zero-order nights)
    all_nights = pd.date_range("2026-09-28", sl["date_ist"].max(), freq="D").date
    ne_stores = stores[stores["night_enabled"]][["store_id", "city"]].copy()
    spine = ne_stores.assign(_k=1).merge(pd.DataFrame({"night_date": all_nights, "_k": 1}), on="_k").drop(columns=["_k"])
    sn_counts = night_sl.groupby(["store_id", "date_ist"]).size().reset_index(name="night_order_count")
    spine = spine.merge(sn_counts, left_on=["store_id", "night_date"], right_on=["store_id", "date_ist"], how="left").drop(columns=["date_ist"])
    spine["night_order_count"] = spine["night_order_count"].fillna(0).astype(int)
    spine["store_cost"] = store_night_cost
    total_night_store_cost = float(spine["store_cost"].sum())

    # Q1
    q1 = int(len(deliv))

    # Q2
    q2_df = sl.groupby("city_norm", as_index=False).agg(
        delivered_orders=("order_id", "size"),
        gross_gmv=("gmv", "sum"),
        refunded_gmv=("refund_gmv_abs", "sum"),
        net_gmv=("net_gmv", "sum"),
    ).sort_values("net_gmv", ascending=False).reset_index(drop=True)
    q2_df["rank"] = np.arange(1, len(q2_df) + 1)

    # Q3
    q3_share = float(len(night_sl) / len(sl) * 100.0)

    # Q4
    q4_night_aov = float(night_sl["gmv"].mean())
    q4_day_aov = float(day_sl["gmv"].mean())
    q4_night_net_aov = float(night_sl["net_gmv"].mean())
    q4_day_net_aov = float(day_sl["net_gmv"].mean())

    # Q5
    q5_night_ot = float(night_sl["is_on_time"].mean() * 100.0)
    q5_day_ot = float(day_sl["is_on_time"].mean() * 100.0)
    q5_night_ot_lt = float((night_sl["delivered_minutes"] < night_sl["promised_minutes"]).mean() * 100.0)
    q5_day_ot_lt = float((day_sl["delivered_minutes"] < day_sl["promised_minutes"]).mean() * 100.0)

    # Q6
    night_nr = float(night_sl["net_revenue"].sum())
    night_rc = float(night_sl["rider_cost"].sum())
    night_pc = float(night_sl["packaging_cost"].sum())
    night_cm_total = night_nr - night_rc - night_pc - total_night_store_cost
    night_cm_per_order = night_cm_total / len(night_sl)

    # Sensitivity: CM adjusted for refunded goods margin (0.22 * refund_gmv_abs) and full refund (1.0 * refund_gmv_abs)
    night_ref_abs = float(night_sl["refund_gmv_abs"].sum())
    day_ref_abs = float(day_sl["refund_gmv_abs"].sum())

    day_nr = float(day_sl["net_revenue"].sum())
    day_rc = float(day_sl["rider_cost"].sum())
    day_pc = float(day_sl["packaging_cost"].sum())
    day_cm_total = day_nr - day_rc - day_pc
    day_cm_per_order = day_cm_total / len(day_sl)

    # Q6 alternative wrong check: mean of store-night CM/orders vs ratio of totals!
    sn_econ = night_sl.groupby(["store_id", "date_ist"], as_index=False).agg(
        n=("order_id", "size"),
        nr=("net_revenue", "sum"),
        rc=("rider_cost", "sum"),
        pc=("packaging_cost", "sum"),
    )
    sn_econ["cm_per_order_sn"] = (sn_econ["nr"] - sn_econ["rc"] - sn_econ["pc"] - store_night_cost) / sn_econ["n"]
    unweighted_mean_sn_cm = float(sn_econ["cm_per_order_sn"].mean())

    # Q7
    city_sc = spine.groupby("city", as_index=False).agg(
        store_nights=("night_date", "size"),
        zero_order_nights=("night_order_count", lambda s: int((s == 0).sum())),
        city_store_cost=("store_cost", "sum"),
    )
    city_n = night_sl.groupby("city_norm", as_index=False).agg(
        night_orders=("order_id", "size"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        refunded_gmv=("refund_gmv_abs", "sum"),
        gross_gmv=("gmv", "sum"),
    )
    q7_df = city_sc.merge(city_n, left_on="city", right_on="city_norm").drop(columns=["city_norm"])
    q7_df["total_night_cm"] = q7_df["net_revenue"] - q7_df["rider_cost"] - q7_df["packaging_cost"] - q7_df["city_store_cost"]
    q7_df["cm_per_night_order"] = q7_df["total_night_cm"] / q7_df["night_orders"]
    q7_df["cm_per_night_order_ref_margin_adj"] = (q7_df["total_night_cm"] - gm_rate * q7_df["refunded_gmv"]) / q7_df["night_orders"]
    q7_df["cm_per_night_order_ref_full_adj"] = (q7_df["total_night_cm"] - q7_df["refunded_gmv"]) / q7_df["night_orders"]
    q7_df = q7_df.sort_values("cm_per_night_order", ascending=True).reset_index(drop=True)

    # Q8
    cust_night_counts = night_sl.groupby("customer_id").size()
    q8_1p = int(len(cust_night_counts))
    q8_2p = int((cust_night_counts >= 2).sum())
    q8_rate = float(q8_2p / q8_1p * 100.0)

    # Q9
    q9_night_rate = float(night_ref_abs / night_sl["gmv"].sum() * 100.0)
    q9_day_rate = float(day_ref_abs / day_sl["gmv"].sum() * 100.0)
    q9_night_order_rate = float((night_sl["refund_count"] > 0).mean() * 100.0)
    q9_day_order_rate = float((day_sl["refund_count"] > 0).mean() * 100.0)

    # Q12: Experiment on ALL 42,000 assigned users
    user_night = night_sl.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "size"),
        night_gmv=("gmv", "sum"),
        night_net_gmv=("net_gmv", "sum"),
        night_net_rev=("net_revenue", "sum"),
        night_rc=("rider_cost", "sum"),
        night_pc=("packaging_cost", "sum"),
    )
    user_day_sl = day_sl.groupby("customer_id", as_index=False).agg(
        day_orders_sl=("order_id", "size"),
        day_gmv_sl=("gmv", "sum"),
    )
    pre_day = deliv[~deliv["since_launch"]]
    user_day_pre = pre_day.groupby("customer_id", as_index=False).agg(
        day_orders_pre=("order_id", "size"),
        day_gmv_pre=("gmv", "sum"),
    )

    u = exp.merge(customers[["customer_id", "city"]], on="customer_id", how="left")
    u = u.merge(user_night, on="customer_id", how="left")
    u = u.merge(user_day_sl, on="customer_id", how="left")
    u = u.merge(user_day_pre, on="customer_id", how="left")
    for c in ["night_orders", "night_gmv", "night_net_gmv", "night_net_rev", "night_rc", "night_pc",
              "day_orders_sl", "day_gmv_sl", "day_orders_pre", "day_gmv_pre"]:
        u[c] = u[c].fillna(0.0)
    u["night_cm_var"] = u["night_net_rev"] - u["night_rc"] - u["night_pc"]

    ut = u[u["experiment_group"] == "free_delivery"]
    uc = u[u["experiment_group"] == "control"]

    rng = np.random.default_rng(20261225)
    exp_primary = welch_test(ut["night_orders"].to_numpy(), uc["night_orders"].to_numpy(), rng, n_boot=20000)
    exp_poisson = poisson_rate_ratio_test(
        int(ut["night_orders"].sum()), len(ut), int(uc["night_orders"].sum()), len(uc)
    )
    exp_conv = two_prop_z_test(
        int((ut["night_orders"] > 0).sum()), len(ut),
        int((uc["night_orders"] > 0).sum()), len(uc),
    )
    # Conditional orders per ordering user
    exp_cond = welch_test(
        ut.loc[ut["night_orders"] > 0, "night_orders"].to_numpy(),
        uc.loc[uc["night_orders"] > 0, "night_orders"].to_numpy(),
        rng, n_boot=10000,
    )
    # Variable CM per assigned user (before fixed store cost)
    exp_var_cm = welch_test(ut["night_cm_var"].to_numpy(), uc["night_cm_var"].to_numpy(), rng, n_boot=2000)
    # Day-order cannibalization / spillover check (since launch)
    exp_day_sl = welch_test(ut["day_orders_sl"].to_numpy(), uc["day_orders_sl"].to_numpy(), rng, n_boot=5000)
    # Pre-launch A/A balance check (weeks 1-8)
    exp_aa_pre = welch_test(ut["day_orders_pre"].to_numpy(), uc["day_orders_pre"].to_numpy(), rng, n_boot=5000)

    # SRM chi-square check (expected 50/50 split)
    n_t, n_c = len(ut), len(uc)
    n_tot = n_t + n_c
    srm_chi2 = ((n_t - n_tot / 2) ** 2 + (n_c - n_tot / 2) ** 2) / (n_tot / 2)
    srm_p = chi2_1df_p(srm_chi2)

    # City-level experiment stratification check
    exp_by_city = []
    for city, g in u.groupby("city"):
        gt = g[g["experiment_group"] == "free_delivery"]
        gc = g[g["experiment_group"] == "control"]
        w = welch_test(gt["night_orders"].to_numpy(), gc["night_orders"].to_numpy(), rng, n_boot=2000)
        exp_by_city.append({
            "city": city,
            "n_treat": len(gt),
            "n_ctrl": len(gc),
            "mean_treat": w["mean_treat"],
            "mean_ctrl": w["mean_ctrl"],
            "lift_pct": w["lift_pct"],
            "diff_ci95_welch": w["diff_ci95_welch"],
            "p_value_welch": w["p_value_welch"],
        })

    # Naive/WRONG comparison quantification (to highlight traps clearly!)
    # Trap 1: No UTC->IST conversion
    raw_hour = pd.to_datetime(orders["created_at"].astype(str).str.replace("T", " ").str.rstrip("Z")).dt.hour
    raw_dt = pd.to_datetime(orders["created_at"].astype(str).str.replace("T", " ").str.rstrip("Z"))
    naive_deliv_nontest = orders[(orders["status"] == "DELIVERED") & (~orders["is_test"])].drop_duplicates(subset=["order_id"]).copy()
    nh = pd.to_datetime(naive_deliv_nontest["created_at"].astype(str).str.replace("T", " ").str.rstrip("Z"))
    naive_sl_no_utc = naive_deliv_nontest[nh >= "2026-09-28"]
    naive_night_no_utc = naive_sl_no_utc[nh.loc[naive_sl_no_utc.index].dt.hour < 4]

    # Trap 3: Refunds attributed by REFUND row timestamp instead of linked original order timestamp
    ref_sl_naive = refs[refs["since_launch"]]
    ref_night_naive_gmv = float(ref_sl_naive[ref_sl_naive["is_night"]]["gmv"].abs().sum())
    ref_day_naive_gmv = float(ref_sl_naive[~ref_sl_naive["is_night"]]["gmv"].abs().sum())

    # Trap 6: Naive experiment using ONLY ordering users (excluding 0-order users!)
    wrong_exp_t = float(ut.loc[ut["night_orders"] > 0, "night_orders"].mean())
    wrong_exp_c = float(uc.loc[uc["night_orders"] > 0, "night_orders"].mean())

    # Daily aggregate (non-PII) for future dashboard readiness
    daily_agg = sl.groupby(["date_ist", "city_norm", "is_night"], as_index=False).agg(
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
    )

    return {
        "raw_rows": raw_rows,
        "exact_all_col_dups": exact_all_col_dups,
        "check_event_dups_after_dedup": check_event_dups,
        "q1": q1,
        "q2": q2_df,
        "q3_night_orders": int(len(night_sl)),
        "q3_total_orders": int(len(sl)),
        "q3_share_pct": q3_share,
        "q4_night_aov": q4_night_aov,
        "q4_day_aov": q4_day_aov,
        "q4_night_net_aov": q4_night_net_aov,
        "q4_day_net_aov": q4_day_net_aov,
        "q5_night_ot_pct": q5_night_ot,
        "q5_day_ot_pct": q5_day_ot,
        "q5_night_ot_lt_pct": q5_night_ot_lt,
        "q5_day_ot_lt_pct": q5_day_ot_lt,
        "q6": {
            "night_orders": int(len(night_sl)),
            "night_net_revenue": night_nr,
            "night_rider_cost": night_rc,
            "night_packaging_cost": night_pc,
            "night_store_cost": total_night_store_cost,
            "night_total_cm": night_cm_total,
            "night_cm_per_order": night_cm_per_order,
            "night_cm_per_order_ref_margin_adj": (night_cm_total - gm_rate * night_ref_abs) / len(night_sl),
            "night_cm_per_order_ref_full_adj": (night_cm_total - night_ref_abs) / len(night_sl),
            "night_cm_unweighted_store_night_mean": unweighted_mean_sn_cm,
            "day_orders": int(len(day_sl)),
            "day_net_revenue": day_nr,
            "day_rider_cost": day_rc,
            "day_packaging_cost": day_pc,
            "day_store_cost": 0.0,
            "day_total_cm": day_cm_total,
            "day_cm_per_order": day_cm_per_order,
            "day_cm_per_order_ref_margin_adj": (day_cm_total - gm_rate * day_ref_abs) / len(day_sl),
            "day_cm_per_order_ref_full_adj": (day_cm_total - day_ref_abs) / len(day_sl),
            "total_store_nights": int(len(spine)),
            "zero_order_store_nights": int((spine["night_order_count"] == 0).sum()),
        },
        "q7": q7_df,
        "q8_1plus": q8_1p,
        "q8_2plus": q8_2p,
        "q8_repeat_pct": q8_rate,
        "q9_night_refund_gmv": night_ref_abs,
        "q9_day_refund_gmv": day_ref_abs,
        "q9_night_refund_rate_pct": q9_night_rate,
        "q9_day_refund_rate_pct": q9_day_rate,
        "q9_night_order_refund_rate_pct": q9_night_order_rate,
        "q9_day_order_refund_rate_pct": q9_day_order_rate,
        "q10_dup_removed_total": dup_removed_total,
        "q11_utc_by_z": raw_utc_by_z,
        "q11_utc_by_src": raw_utc_by_src,
        "q12": {
            "srm": {"n_treat": n_t, "n_ctrl": n_c, "chi2": srm_chi2, "p_value": srm_p},
            "primary_orders_per_assigned_user": exp_primary,
            "poisson_rate_ratio": exp_poisson,
            "conversion_1plus_night": exp_conv,
            "conditional_orders_per_ordering_user": exp_cond,
            "variable_cm_per_assigned_user": exp_var_cm,
            "day_orders_since_launch_spillover": exp_day_sl,
            "pre_launch_aa_day_orders": exp_aa_pre,
            "by_city": exp_by_city,
            "group_totals": {
                "free_delivery": {
                    "assigned": int(len(ut)),
                    "ordering": int((ut["night_orders"] > 0).sum()),
                    "night_orders": int(ut["night_orders"].sum()),
                    "night_gmv": float(ut["night_gmv"].sum()),
                    "night_var_cm": float(ut["night_cm_var"].sum()),
                },
                "control": {
                    "assigned": int(len(uc)),
                    "ordering": int((uc["night_orders"] > 0).sum()),
                    "night_orders": int(uc["night_orders"].sum()),
                    "night_gmv": float(uc["night_gmv"].sum()),
                    "night_var_cm": float(uc["night_cm_var"].sum()),
                },
            },
        },
        "traps_comparison": {
            "naive_no_utc_night_orders_sl": int(len(naive_night_no_utc)),
            "naive_no_utc_night_share_pct": float(len(naive_night_no_utc) / len(naive_sl_no_utc) * 100.0),
            "exact_all_col_dups_only": exact_all_col_dups,
            "missed_semantic_dups": dup_removed_total - exact_all_col_dups,
            "naive_refund_ts_night_gmv": ref_night_naive_gmv,
            "naive_refund_ts_day_gmv": ref_day_naive_gmv,
            "naive_refund_ts_night_rate_pct": float(ref_night_naive_gmv / night_sl["gmv"].sum() * 100.0),
            "naive_refund_ts_day_rate_pct": float(ref_day_naive_gmv / day_sl["gmv"].sum() * 100.0),
            "wrong_exp_ordering_users_only_treat": wrong_exp_t,
            "wrong_exp_ordering_users_only_ctrl": wrong_exp_c,
            "wrong_exp_ordering_users_only_lift_pct": float((wrong_exp_t / wrong_exp_c - 1.0) * 100.0),
            "naive_cm_night_excl_store_cost": float((night_nr - night_rc - night_pc) / len(night_sl)),
        },
        "daily_agg": daily_agg,
    }


def reconcile(sql_r: dict, py_r: dict) -> list[dict]:
    checks = []

    def add_check(q, metric, sql_val, py_val, tol=1e-4):
        diff = abs(float(sql_val) - float(py_val))
        status = "PASS" if diff <= tol else "MISMATCH"
        checks.append({
            "question": q,
            "metric": metric,
            "sql_value": round(float(sql_val), 6),
            "python_value": round(float(py_val), 6),
            "abs_diff": round(diff, 8),
            "status": status,
        })

    add_check("Q1", "Delivered orders (16w clean)", sql_r["Q1"].iloc[0, 0], py_r["q1"], tol=0)

    for _, row in sql_r["Q2"].iterrows():
        c = row["city"]
        prow = py_r["q2"][py_r["q2"]["city_norm"] == c].iloc[0]
        add_check("Q2", f"Net GMV ({c})", row["net_gmv"], prow["net_gmv"], tol=0.01)
        add_check("Q2", f"Rank ({c})", row["city_rank"], prow["rank"], tol=0)

    add_check("Q3", "Night share (%)", sql_r["Q3"].iloc[0]["night_share_pct"], py_r["q3_share_pct"], tol=1e-4)
    add_check("Q3", "Night orders", sql_r["Q3"].iloc[0]["night_orders"], py_r["q3_night_orders"], tol=0)
    add_check("Q3", "Total orders since launch", sql_r["Q3"].iloc[0]["total_orders"], py_r["q3_total_orders"], tol=0)

    for seg, pv in [("night", py_r["q4_night_aov"]), ("day", py_r["q4_day_aov"])]:
        sv = sql_r["Q4"].loc[sql_r["Q4"]["segment"] == seg, "aov_gross_gmv"].iloc[0]
        add_check("Q4", f"AOV gross GMV ({seg})", sv, pv, tol=1e-4)

    for seg, pv in [("night", py_r["q5_night_ot_pct"]), ("day", py_r["q5_day_ot_pct"])]:
        sv = sql_r["Q5"].loc[sql_r["Q5"]["segment"] == seg, "on_time_pct_lte"].iloc[0]
        add_check("Q5", f"On-time % <= promised ({seg})", sv, pv, tol=1e-4)

    for seg, pv in [("night", py_r["q6"]["night_cm_per_order"]), ("day", py_r["q6"]["day_cm_per_order"])]:
        sv = sql_r["Q6"].loc[sql_r["Q6"]["segment"] == seg, "cm_per_order_inr"].iloc[0]
        add_check("Q6", f"CM per order INR ({seg})", sv, pv, tol=1e-4)
    add_check("Q6", "Night store cost total INR",
              sql_r["Q6"].loc[sql_r["Q6"]["segment"] == "night", "total_night_store_cost"].iloc[0],
              py_r["q6"]["night_store_cost"], tol=0.01)

    for _, row in sql_r["Q7"].iterrows():
        c = row["city"]
        prow = py_r["q7"][py_r["q7"]["city"] == c].iloc[0]
        add_check("Q7", f"Night CM/order ({c})", row["cm_per_night_order"], prow["cm_per_night_order"], tol=1e-4)

    add_check("Q8", "Night customers >=1", sql_r["Q8"].iloc[0]["night_customers_1plus"], py_r["q8_1plus"], tol=0)
    add_check("Q8", "Night customers >=2", sql_r["Q8"].iloc[0]["night_customers_2plus"], py_r["q8_2plus"], tol=0)
    add_check("Q8", "Night repeat rate (%)", sql_r["Q8"].iloc[0]["repeat_rate_pct"], py_r["q8_repeat_pct"], tol=1e-4)

    for seg, pv in [("night", py_r["q9_night_refund_rate_pct"]), ("day", py_r["q9_day_refund_rate_pct"])]:
        sv = sql_r["Q9"].loc[sql_r["Q9"]["segment"] == seg, "refund_rate_pct"].iloc[0]
        add_check("Q9", f"Refund rate % of GMV ({seg})", sv, pv, tol=1e-4)

    add_check("Q10", "Duplicate rows removed (total raw)", sql_r["Q10"].iloc[0]["duplicate_rows_removed_total"], py_r["q10_dup_removed_total"], tol=0)
    add_check("Q11", "Raw UTC rows (by Z)", sql_r["Q11"].iloc[0]["raw_rows_utc_by_Z"], py_r["q11_utc_by_z"], tol=0)
    add_check("Q11", "Raw UTC rows (by source_system)", sql_r["Q11"].iloc[0]["raw_rows_utc_by_source"], py_r["q11_utc_by_src"], tol=0)

    exp_s = sql_r["Q12"].set_index("experiment_group")
    add_check("Q12", "Assigned users (free_delivery)", exp_s.loc["free_delivery", "assigned_users"], py_r["q12"]["primary_orders_per_assigned_user"]["n_treat"], tol=0)
    add_check("Q12", "Assigned users (control)", exp_s.loc["control", "assigned_users"], py_r["q12"]["primary_orders_per_assigned_user"]["n_ctrl"], tol=0)
    add_check("Q12", "Night orders/assigned user (free_delivery)", exp_s.loc["free_delivery", "night_orders_per_assigned_user"], py_r["q12"]["primary_orders_per_assigned_user"]["mean_treat"], tol=1e-6)
    add_check("Q12", "Night orders/assigned user (control)", exp_s.loc["control", "night_orders_per_assigned_user"], py_r["q12"]["primary_orders_per_assigned_user"]["mean_ctrl"], tol=1e-6)
    sql_lift = (exp_s.loc["free_delivery", "total_night_orders"] / exp_s.loc["free_delivery", "assigned_users"]) / (exp_s.loc["control", "total_night_orders"] / exp_s.loc["control", "assigned_users"]) - 1.0
    add_check("Q12", "Relative lift (%)", sql_lift * 100.0, py_r["q12"]["primary_orders_per_assigned_user"]["lift_pct"], tol=1e-6)

    return checks


def main():
    orders, customers, stores, riders, exp, cost_rider, cost_sheet = load_raw()
    print("Running Method 1 (SQLite SQL)...")
    sql_r = run_method_sql(orders, customers, stores, riders, exp, cost_rider)
    print("Running Method 2 (Independent Python/pandas/NumPy)...")
    py_r = run_method_python(orders, customers, stores, riders, exp, cost_rider, cost_sheet)

    checks = reconcile(sql_r, py_r)
    rec_df = pd.DataFrame(checks)
    n_pass = int((rec_df["status"] == "PASS").sum())
    n_fail = int((rec_df["status"] != "PASS").sum())
    print(f"\n=== RECONCILIATION SUMMARY: {n_pass}/{len(rec_df)} PASS, {n_fail} MISMATCH ===")
    print(rec_df.to_string(index=False))

    print("\n=== SQL EXTRA AUDIT TABLES ===")
    for k in ["audit_utc_crosscheck", "audit_dup_breakdown", "audit_store_nights", "audit_unmapped_city", "audit_orphan_refunds"]:
        print(f"\n-- {k} --")
        print(sql_r[k].to_string(index=False))

    print("\n=== Q2 (CITY NET GMV RANK) ===")
    print(sql_r["Q2"].to_string(index=False))
    print("\n=== Q4 (AOV) ===")
    print(sql_r["Q4"].to_string(index=False))
    print("\n=== Q5 (ON-TIME %) ===")
    print(sql_r["Q5"].to_string(index=False))
    print("\n=== Q6 (CM / ORDER) ===")
    print(sql_r["Q6"].to_string(index=False))
    print("Q6 Python sensitivities:", json.dumps(py_r["q6"], indent=2))
    print("\n=== Q7 (CITY NIGHT CM / ORDER) ===")
    print(sql_r["Q7"].to_string(index=False))
    print("\n=== Q9 (REFUND RATE) ===")
    print(sql_r["Q9"].to_string(index=False))
    print("\n=== Q12 (EXPERIMENT + CIs + P-VALUES) ===")
    print(sql_r["Q12"].to_string(index=False))
    print(json.dumps(py_r["q12"], indent=2))
    print("\n=== TRAPS / SENSITIVITY COMPARISON ===")
    print(json.dumps(py_r["traps_comparison"], indent=2))

    # Save non-PII aggregate outputs ONLY
    rec_df.to_csv(OUT_DIR / "reconciliation_table.csv", index=False)
    py_r["q7"].to_csv(OUT_DIR / "city_metrics_aggregate.csv", index=False)
    py_r["daily_agg"].to_csv(OUT_DIR / "daily_metrics_aggregate.csv", index=False)

    exp_diag_rows = [
        {"metric": "night_orders_per_assigned_user", **py_r["q12"]["primary_orders_per_assigned_user"]},
        {"metric": "conditional_orders_per_ordering_user", **py_r["q12"]["conditional_orders_per_ordering_user"]},
        {"metric": "variable_cm_per_assigned_user_inr", **py_r["q12"]["variable_cm_per_assigned_user"]},
        {"metric": "day_orders_since_launch_spillover", **py_r["q12"]["day_orders_since_launch_spillover"]},
        {"metric": "pre_launch_aa_day_orders", **py_r["q12"]["pre_launch_aa_day_orders"]},
    ]
    pd.DataFrame(exp_diag_rows).to_csv(OUT_DIR / "experiment_diagnostics.csv", index=False)

    summary = {
        "reconciliation_passed": n_pass,
        "reconciliation_total": len(rec_df),
        "reconciliation_mismatches": n_fail,
        "q1_delivered_clean_16w": py_r["q1"],
        "q2_net_gmv_by_city": py_r["q2"].to_dict(orient="records"),
        "q3_night_share": {
            "night_orders": py_r["q3_night_orders"],
            "total_orders": py_r["q3_total_orders"],
            "night_share_pct": py_r["q3_share_pct"],
        },
        "q4_aov": {
            "night_gross_gmv": py_r["q4_night_aov"],
            "day_gross_gmv": py_r["q4_day_aov"],
            "night_net_gmv": py_r["q4_night_net_aov"],
            "day_net_gmv": py_r["q4_day_net_aov"],
        },
        "q5_ontime": {
            "night_lte_pct": py_r["q5_night_ot_pct"],
            "day_lte_pct": py_r["q5_day_ot_pct"],
            "night_lt_pct": py_r["q5_night_ot_lt_pct"],
            "day_lt_pct": py_r["q5_day_ot_lt_pct"],
        },
        "q6_cm_per_order": py_r["q6"],
        "q7_city_night_cm": py_r["q7"].to_dict(orient="records"),
        "q8_night_repeat_rate": {
            "customers_1plus": py_r["q8_1plus"],
            "customers_2plus": py_r["q8_2plus"],
            "repeat_rate_pct": py_r["q8_repeat_pct"],
        },
        "q9_refund_rate": {
            "night_refunded_gmv": py_r["q9_night_refund_gmv"],
            "day_refunded_gmv": py_r["q9_day_refund_gmv"],
            "night_refund_rate_pct": py_r["q9_night_refund_rate_pct"],
            "day_refund_rate_pct": py_r["q9_day_refund_rate_pct"],
            "night_order_refund_rate_pct": py_r["q9_night_order_refund_rate_pct"],
            "day_order_refund_rate_pct": py_r["q9_day_order_refund_rate_pct"],
        },
        "q10_duplicates_removed": {
            "total_raw_duplicate_rows": py_r["q10_dup_removed_total"],
            "exact_all_col_duplicates_only": py_r["exact_all_col_dups"],
            "breakdown": sql_r["audit_dup_breakdown"].to_dict(orient="records"),
        },
        "q11_raw_utc_rows": {
            "by_Z": py_r["q11_utc_by_z"],
            "by_source_system": py_r["q11_utc_by_src"],
        },
        "q12_experiment": py_r["q12"],
        "traps_comparison": py_r["traps_comparison"],
    }
    (OUT_DIR / "audit_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSaved non-PII aggregate outputs to {OUT_DIR}")

    if n_fail > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
