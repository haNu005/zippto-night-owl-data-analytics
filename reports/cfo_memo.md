# MEMORANDUM — ZIPPTO NIGHT OWL: UNIT ECONOMICS & EXPERIMENT DECISION

**To:** Chief Financial Officer, Zippto  
**From:** Data Analytics & Business Audit Team  
**Date:** 25 December 2026  
**Subject:** Decision Memo — Night Owl Profitability & Free-Delivery Experiment (28 Sep – 22 Nov 2026)  
**Data Assurance:** Audited & independently verified (`36/36` SQL ↔ Python checks PASS; zero PII exposed)

---

## Executive Decision

**DO NOT scale universal free night delivery.** Retain the **₹25 night delivery fee** (or test a minimum-order-value gate of ₹599+), and execute phased night-store rationalization in **Hyderabad** and **Gurugram** immediately.

While free delivery lifted night orders per assigned user by **+14.85%** (`+0.0966` orders/user, *p* = `1.66e-10`, 95% bootstrap CI `[+10.02%, +19.82%]`), **it failed to acquire new night shoppers** (conversion +0.35 pp, *p* = `0.377`), **decayed via a severe novelty effect to −0.03% lift by Week 16** (Wk 9–12 `+22.37%` → Wk 13–16 `+7.46%`, DiD *p* = `5.43e-9`), and **destroyed −₹12.48 of variable contribution margin per assigned user (−30.96%, *p* = `5.50e-48`)**. Order-level AOV was unchanged (`₹475.54` vs `₹474.54`, *p* = `0.707`), proving the **−₹24.73/order** drop is almost purely the waived ₹25 fee.

---

## Key Verified Findings (8 Weeks Post-Launch: 28 Sep – 22 Nov 2026)

| Metric | Verified Result | Strategic Implication |
|---|---|---|
| **Night Share & Volume** | **29,343 orders (16.89%)** of 173,726 total | Strong demand, **85.72%** repeat rate (`7,687 / 8,968` buyers) |
| **Net GMV (Q2)** | **₹95.12M** (BLR ₹32.12M, MUM ₹29.16M, GGN ₹17.02M, HYD ₹16.82M) | Core cities drive 64.4% of revenue |
| **AOV & On-Time SLA** | Night **₹475.08** / **80.31%** (15m) vs. Day **₹575.30** / **66.58%** (10m) | Smaller night baskets compress rupee gross margin |
| **CM / Order (Q6)** | Night **−₹21.52** (total **−₹631,513**) vs. Day **+₹97.17** (**+₹14.03M**) | ₹58 rider + ₹70.23 fixed store cost overwhelm ₹113.71 net rev |
| **Worst City (Q7)** | **Hyderabad −₹52.14/order**, Gurugram **−₹50.65/order** | Both at ~23 orders/store-night vs. ~45+ break-even |
| **Near-Break-Even Cities** | Mumbai **−₹9.41/order**, Bengaluru **−₹1.77/order** | Within ~1–5 orders/night of break-even |
| **Refund Rate (Q9)** | Night **2.72%** vs. Day **1.81%** (linked `-R` to original order) | Night refund rate is **1.50×** Day |
| **A/B Experiment (Q12)** | **0.7467 vs 0.6501** orders/user (`+14.85%`); **Var CM ₹27.82 vs ₹40.30/user** | Subsidizes existing heavy buyers, no conversion gain |

**Status-Quo 4-Week Forecast (Extrapolation, 23 Nov – 20 Dec 2026):** Night volume is projected at **13,433 orders** (**₹6.25M** net GMV) with **−₹347,884** contribution margin (**−₹25.90/order**; 14-day backtest MAPE = `4.61%`).

---

## Key Risks

1. **Subsidy Lock-In & Margin Drain:** Rolling out ₹0 delivery to the entire 42,000-user base erodes roughly **₹12.48/user per 8-week cycle** in variable contribution margin—turning even Bengaluru sharply negative.
2. **Data-Trap Reporting Risk:** Naive analytics pipelines miss 2,569 semantic duplicates, drop 5,506 UTC-stamped night orders, misattribute 1,459 day refunds to night (6h lag), or ignore overdispersion (`Var/Mean ≈ 3.4`). All reported figures above eliminate these errors.
3. **Churn / SLA Risk from Consolidation:** Closing underperforming night stores in Hyderabad and Gurugram could push delivery times past the 15-min SLA and dampen Zippto's high **85.72%** night repeat rate.
4. **Refund Leakage:** Night refunds (`2.72%` of GMV) deduct a further **₹2.84/order** in lost goods margin (`−₹24.36/order` margin-adjusted CM; `−₹34.44/order` if 100% absorbed).

---

## Recommended 30 / 60 / 90-Day Action Plan

| Horizon | Action | Expected Impact |
|---|---|---|
| **0–30 Days** | **End universal free delivery; keep ₹25 night fee.** Fix upstream UTC timestamping, `-R` refund joins, and semantic deduplication in BI ETL. | Stops **~₹255k+** 8-week subsidy drag from treatment arm; eliminates metric distortion |
| **31–60 Days** | **Consolidate Hyderabad & Gurugram** from 4 → 2 night hubs each (preserving top-demand zones); pilot **₹599+ MOV free-delivery threshold** in Bengaluru & Mumbai. | Cuts ~₹515k fixed store-night cost per 8 wks; lifts AOV & tests true profitable frequency |
| **61–90 Days** | **Audit night-order refund causes** (top SKUs/missing items, target 2.72% → <2.0%) and optimize rider shift scheduling for 02:00–04:00 IST trough. | Recovers ₹3–₹8/order in variable contribution margin; targets positive portfolio night CM |

**Bottom Line:** Night Owl has proven **strong repeat demand (85.72%) and SLA reliability (80.31%)**, but loses money due to **fixed store-night under-utilization and delivery-fee discounting**. Keep the fee, right-size Hyderabad/Gurugram hubs, and gate promos by basket size before expanding further.
