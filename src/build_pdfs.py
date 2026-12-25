"""
Builds two publication-grade PDF deliverables using ReportLab + bundled
DejaVuSans Unicode fonts (clean rendering for ₹, −, ≤, ≥, χ², ↔, →):
  1. reports/Zippto_Night_Owl_CFO_Memo.pdf   (strictly 1 page)
  2. reports/Zippto_Night_Owl_Final_Report.pdf (complete executive report)

Uses EXCLUSIVELY verified non-PII aggregate files in outputs/ and charts in assets/.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
ASSETS = ROOT / "assets"
REP = ROOT / "reports"
REP.mkdir(parents=True, exist_ok=True)

# Register Unicode TTF fonts
TTF_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DV", str(TTF_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DV-B", str(TTF_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DV-I", str(TTF_DIR / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("DV-M", str(TTF_DIR / "DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-B")

# Colors
C_NAVY = colors.HexColor("#0F2744")
C_BLUE = colors.HexColor("#1D4ED8")
C_TEAL = colors.HexColor("#0D9488")
C_AMBER = colors.HexColor("#D97706")
C_RED = colors.HexColor("#DC2626")
C_RED_BG = colors.HexColor("#FEF2F2")
C_TEAL_BG = colors.HexColor("#F0FDFA")
C_AMBER_BG = colors.HexColor("#FFFBEB")
C_GRAY_BG = colors.HexColor("#F8FAFC")
C_BORDER = colors.HexColor("#CBD5E1")
C_MUTED = colors.HexColor("#475569")
C_LIGHT = colors.HexColor("#E2E8F0")


def make_styles():
    return {
        "title": ParagraphStyle("title", fontName="DV-B", fontSize=22, leading=27, textColor=colors.white, spaceAfter=6),
        "subtitle": ParagraphStyle("subtitle", fontName="DV", fontSize=11, leading=15, textColor=colors.HexColor("#CBD5E1")),
        "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=13.5, leading=17, textColor=C_NAVY, spaceBefore=12, spaceAfter=5),
        "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=10.2, leading=13.5, textColor=C_NAVY, spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("body", fontName="DV", fontSize=8.6, leading=12.4, textColor=colors.HexColor("#1E293B"), spaceAfter=4.5),
        "small": ParagraphStyle("small", fontName="DV", fontSize=7.4, leading=10.2, textColor=C_MUTED, spaceAfter=3),
        "code": ParagraphStyle("code", fontName="DV-M", fontSize=6.1, leading=8.0, textColor=colors.HexColor("#0F172A"), backColor=C_GRAY_BG, borderPadding=5),
        "callout_red": ParagraphStyle("callout_red", fontName="DV", fontSize=8.4, leading=12, textColor=colors.HexColor("#7F1D1D")),
        "callout_teal": ParagraphStyle("callout_teal", fontName="DV", fontSize=8.3, leading=11.8, textColor=colors.HexColor("#134E4A")),
        "callout_amber": ParagraphStyle("callout_amber", fontName="DV", fontSize=8.2, leading=11.6, textColor=colors.HexColor("#78350F")),
        "tbl_hdr": ParagraphStyle("tbl_hdr", fontName="DV-B", fontSize=7.2, leading=9.2, textColor=colors.white),
        "tbl_cell": ParagraphStyle("tbl_cell", fontName="DV", fontSize=7.1, leading=9.3, textColor=colors.HexColor("#1E293B")),
        "tbl_cell_b": ParagraphStyle("tbl_cell_b", fontName="DV-B", fontSize=7.1, leading=9.3, textColor=C_NAVY),
        "kpi_lbl": ParagraphStyle("kpi_lbl", fontName="DV-B", fontSize=6.2, leading=7.8, textColor=C_MUTED, alignment=TA_CENTER),
        "kpi_val": ParagraphStyle("kpi_val", fontName="DV-B", fontSize=11.5, leading=14, textColor=C_NAVY, alignment=TA_CENTER),
        "kpi_sub": ParagraphStyle("kpi_sub", fontName="DV", fontSize=6.1, leading=7.8, textColor=C_MUTED, alignment=TA_CENTER),
        "memo_h": ParagraphStyle("memo_h", fontName="DV-B", fontSize=9.2, leading=11.5, textColor=C_NAVY, spaceBefore=6, spaceAfter=2.5),
        "memo_b": ParagraphStyle("memo_b", fontName="DV", fontSize=7.2, leading=9.6, textColor=colors.HexColor("#1E293B"), spaceAfter=2.0),
        "memo_cell": ParagraphStyle("memo_cell", fontName="DV", fontSize=6.6, leading=8.4, textColor=colors.HexColor("#1E293B")),
        "memo_hdr": ParagraphStyle("memo_hdr", fontName="DV-B", fontSize=6.6, leading=8.2, textColor=colors.white),
    }


def styled_table(data, col_widths, styles, hdr_color=C_NAVY, font_size=7.0, aligns=None, pad_v=4.0, pad_h=5.0, bold_last=False):
    rows = []
    for r_idx, row in enumerate(data):
        r_cells = []
        for c_idx, val in enumerate(row):
            if r_idx == 0:
                p_style = styles["tbl_hdr"] if font_size >= 7.0 else styles["memo_hdr"]
            elif bold_last and r_idx == len(data) - 1:
                p_style = styles["tbl_cell_b"]
            else:
                p_style = styles["tbl_cell"] if font_size >= 7.0 else styles["memo_cell"]
            if aligns and c_idx < len(aligns):
                p_style = ParagraphStyle(f"al_{r_idx}_{c_idx}", parent=p_style, alignment=aligns[c_idx])
            r_cells.append(val if hasattr(val, "wrap") else Paragraph(str(val), p_style))
        rows.append(r_cells)
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), hdr_color),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, C_GRAY_BG]),
        ("GRID", (0, 0), (-1, -1), 0.35, C_LIGHT),
        ("LINEBELOW", (0, 0), (-1, 0), 1.0, hdr_color),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
        ("LEFTPADDING", (0, 0), (-1, -1), pad_h),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad_h),
    ]
    if bold_last:
        cmds.append(("LINEABOVE", (0, -1), (-1, -1), 0.8, C_NAVY))
        cmds.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EFF6FF")))
    t.setStyle(TableStyle(cmds))
    return t


def callout_box(text, bg, border_col, style, width=17.4 * cm):
    t = Table([[Paragraph(text, style)]], colWidths=[width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, border_col),
        ("BOX", (0, 0), (-1, -1), 0.4, C_LIGHT),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
    ]))
    return t


def add_img(filename: str, width_cm: float, caption: str, styles):
    p = ASSETS / filename
    raw_img = Image(str(p))
    aspect = raw_img.imageHeight / raw_img.imageWidth
    w_pt = width_cm * cm
    h_pt = w_pt * aspect
    img = Image(str(p), width=w_pt, height=h_pt, kind="proportional")
    return KeepTogether([img, Spacer(1, 2), Paragraph(caption, styles["small"]), Spacer(1, 5)])


def footer_cb(title_left: str):
    def _draw(canvas, doc):
        canvas.saveState()
        w, h = A4
        canvas.setStrokeColor(C_LIGHT)
        canvas.setLineWidth(0.5)
        canvas.line(1.8 * cm, 1.35 * cm, w - 1.8 * cm, 1.35 * cm)
        canvas.setFont("DV", 6.8)
        canvas.setFillColor(C_MUTED)
        canvas.drawString(1.8 * cm, 0.95 * cm, title_left)
        canvas.drawRightString(w - 1.8 * cm, 0.95 * cm, f"Page {doc.page} · Verified Aggregate Only (Zero PII)")
        canvas.restoreState()
    return _draw


# ============================================================================
# 1. ONE-PAGE CFO DECISION MEMO PDF
# ============================================================================
def build_cfo_memo(audit, dq, fc_meta):
    styles = make_styles()
    out_path = REP / "Zippto_Night_Owl_CFO_Memo.pdf"
    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4,
        leftMargin=1.35 * cm, rightMargin=1.35 * cm, topMargin=0.95 * cm, bottomMargin=1.25 * cm,
    )
    W = A4[0] - 2.7 * cm
    story = []

    # Compact Navy Header Banner
    hdr = Table([
        [
            Paragraph("<b>MEMORANDUM — ZIPPTO NIGHT OWL</b><br/><font size='8' color='#CBD5E1'>Executive Decision Memo: Unit Economics &amp; Free-Delivery Experiment</font>",
                      ParagraphStyle("mh", fontName="DV-B", fontSize=13, leading=16, textColor=colors.white)),
            Paragraph("<font size='7' color='#E2E8F0'><b>TO:</b> Chief Financial Officer<br/><b>FROM:</b> Data Analytics &amp; Audit<br/><b>DATE:</b> 25 Dec 2026<br/><b>AUDIT:</b> 36/36 SQL↔Py PASS</font>",
                      ParagraphStyle("mm", fontName="DV", fontSize=7, leading=9.5, textColor=colors.white, alignment=TA_RIGHT)),
        ]
    ], colWidths=[W * 0.68, W * 0.32])
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
    ]))
    story.append(hdr)
    story.append(Spacer(1, 6))

    # Decision Banner
    story.append(callout_box(
        "<b>EXECUTIVE DECISION: DO NOT SCALE UNIVERSAL FREE NIGHT DELIVERY.</b> Retain the <b>₹25 night delivery fee</b> "
        "(pilot a ₹599+ MOV gate in BLR &amp; MUM) and consolidate night hubs in <b>Hyderabad</b> &amp; <b>Gurugram</b>. "
        "Free delivery lifted orders/user by <b>+14.85%</b> (<i>p</i> = 1.66e-10), but <b>decayed from +36.6% (Wk 9) to −0.03% (Wk 16)</b> "
        "(novelty DiD <i>p</i> = 5.43e-9), left conversion &amp; AOV flat (<i>p</i> = 0.377 / 0.707), and <b>destroyed −₹12.48/user (−30.96%, <i>p</i> = 5.50e-48)</b>.",
        C_RED_BG, C_RED, styles["callout_red"], width=W
    ))
    story.append(Spacer(1, 6))

    # KPI Strip (5 cards)
    kpis = [
        ("NIGHT ORDERS (8 WK)", "29,343", "16.89% share · 85.7% repeat"),
        ("POST-LAUNCH NET GMV", "₹95.12M", "BLR #1 ₹32.1M · HYD #4 ₹16.8M"),
        ("NIGHT CM / ORDER", "−₹21.52", "vs. Day +₹97.17 (excl. ref adj)"),
        ("WORST CITY (NIGHT)", "Hyderabad", "−₹52.14 / ord · GGN −₹50.65"),
        ("EXP. VAR CM / USER", "−₹12.48", "−30.96% (₹27.82 vs ₹40.30)"),
    ]
    kt = Table([
        [Paragraph(lbl, styles["kpi_lbl"]) for lbl, _, _ in kpis],
        [Paragraph(val, ParagraphStyle("kv", parent=styles["kpi_val"], fontSize=11, textColor=(C_RED if "−" in val or val == "Hyderabad" else C_NAVY))) for _, val, _ in kpis],
        [Paragraph(sub, styles["kpi_sub"]) for _, _, sub in kpis],
    ], colWidths=[W / 5.0] * 5)
    kt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_GRAY_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, C_LIGHT),
        ("LINEABOVE", (0, 0), (-1, 0), 2.2, C_NAVY),
        ("LINEABOVE", (2, 0), (4, 0), 2.2, C_RED),
        ("TOPPADDING", (0, 0), (-1, 0), 4),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 4),
        ("TOPPADDING", (0, 1), (-1, 1), 1),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 1),
    ]))
    story.append(kt)
    story.append(Spacer(1, 5))

    # Core Findings Table
    story.append(Paragraph("1. Verified Business Findings (Post-Launch: 28 Sep – 22 Nov 2026, 56 Nights)", styles["memo_h"]))
    f_rows = [
        ["Dimension", "Verified Metric", "CFO Takeaway"],
        ["Demand & Retention", "29,343 night orders (16.89%); repeat rate <b>85.72%</b> (7,687 / 8,968 buyers)", "Sticky habit exists; demand is not the problem"],
        ["Basket & SLA", "Night AOV ₹475.08, On-Time <b>80.31%</b> (15m) vs. Day ₹575.30, 66.58% (10m)", "17.4% smaller baskets compress ₹ gross margin"],
        ["Night P&amp;L (Q6)", "Net rev ₹113.71 − Rider ₹58.00 − Pkg ₹7.00 − Store ₹70.23 = <b>−₹21.52/ord</b>", "Total loss −₹631,513 vs. Day profit +₹14.03M"],
        ["City Split (Q7)", "HYD <b>−₹52.14</b> · GGN −₹50.65 · MUM −₹9.41 · BLR −₹1.77 / night order", "HYD/GGN at ~23 ord/store-night vs. ~45+ break-even"],
        ["Refunds (Q9)", "Night <b>2.72%</b> (₹379k) vs. Day 1.81% (₹1.50M); linked via <i>-R</i> ID", "1.50× higher refund rate; adds −₹2.84/ord margin drag"],
        ["A/B Test (Q12)", "0.7467 vs 0.6501 ord/user (+14.85%); SRM p=0.339; A/A p=0.826", "Lifts frequency of existing buyers; destroys margin"],
    ]
    story.append(styled_table(f_rows, [W * 0.19, W * 0.48, W * 0.33], styles, font_size=6.6, pad_v=2.3, pad_h=4.0))
    story.append(Spacer(1, 2))

    # Mini side-by-side charts (proportional width/height via matplotlib pixel aspect)
    from PIL import Image as PILImage
    w_half = W * 0.485
    with PILImage.open(ASSETS / "fig4_unit_economics_waterfall.png") as pw:
        h_wf = w_half * (pw.height / pw.width)
    with PILImage.open(ASSETS / "fig7_experiment_forest.png") as pe:
        h_ex = w_half * (pe.height / pe.width)
    img_wf = Image(str(ASSETS / "fig4_unit_economics_waterfall.png"), width=w_half, height=h_wf)
    img_ex = Image(str(ASSETS / "fig7_experiment_forest.png"), width=w_half, height=h_ex)
    ct = Table([[img_wf, "", img_ex]], colWidths=[w_half, W - 2 * w_half, w_half])
    ct.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    story.append(ct)
    story.append(Paragraph("<i>Figure A: Night vs. Day CM/order waterfall (left). Figure B: Free-delivery A/B lift vs. variable CM destruction (right).</i>", styles["small"]))

    # Forecast & Risks
    story.append(Paragraph("2. Status-Quo 4-Week Outlook &amp; Key Risks", styles["memo_h"]))
    fn = fc_meta["series"]["ALL_night"]
    story.append(Paragraph(
        f"• <b>Extrapolated 4-Week Forecast (23 Nov – 20 Dec 2026):</b> {fn['forecast_28d_orders']:,.0f} night orders, "
        f"₹{fn['forecast_28d_net_gmv']/1e6:.2f}M net GMV, <b>−₹{abs(fn['forecast_28d_cm_inr']):,.0f} CM (−₹{abs(fn['forecast_28d_cm_per_order']):.2f}/order)</b> "
        f"[14-day backtest MAPE = {fn['mape_pct']:.2f}%; assumes no pricing or store changes].<br/>"
        "• <b>Subsidy Lock-In Risk:</b> Scaling ₹0 delivery to all 42,000 users erodes ~₹12.48/user per 8-week cycle in variable CM, turning Bengaluru negative.<br/>"
        "• <b>Consolidation &amp; Refund Risk:</b> Closing HYD/GGN stores may increase delivery time past the 15-min SLA; night refunds (2.72%) erode a further ₹2.84/order in lost goods margin (margin-adjusted night CM = <b>−₹24.36/order</b>; 100%-absorbed = −₹34.44/order).<br/>"
        "• <b>Audit-Traps Eliminated:</b> Raw data contained 102,224 UTC rows, 3,702 duplicates (2,569 missed by exact-row dedup), and a 6.0-hour refund timestamp lag that falsely inflates night refund rate from 2.72% to 3.71% if unlinked.",
        styles["memo_b"],
    ))

    # 30/60/90 Day Action Plan
    story.append(Paragraph("3. Recommended 30 / 60 / 90-Day Action Plan", styles["memo_h"]))
    act_rows = [
        ["Horizon", "Action", "Owner", "Expected Impact"],
        ["0–30 Days", "Retire universal free delivery; keep ₹25 fee. Patch ETL (UTC→IST, -R join, order_id dedup).", "Growth / Data", "Stops ~₹255k+ 8-wk subsidy drag; accurate KPIs"],
        ["31–60 Days", "Consolidate HYD &amp; GGN from 4→2 night hubs; pilot ₹599+ MOV free-delivery gate in BLR &amp; MUM.", "Ops / Pricing", "Saves ~₹515k/8-wk fixed store cost; tests AOV lift"],
        ["61–90 Days", "Investigate night refund drivers (target 2.72%→&lt;2.0%) &amp; trim 02:00–04:00 IST rider idle cost.", "CX / Supply", "Recovers ₹3–₹8/order variable CM; path to break-even"],
    ]
    story.append(styled_table(act_rows, [W * 0.13, W * 0.45, W * 0.15, W * 0.27], styles, hdr_color=C_TEAL, font_size=6.6, pad_v=2.3, pad_h=4.0))
    story.append(Spacer(1, 3))

    story.append(callout_box(
        "<b>Bottom Line:</b> Night Owl proves strong customer pull (<b>85.7% repeat</b>, <b>80.3% SLA</b>), but current unit economics destroy "
        "<b>−₹631.5k</b> per 8 weeks due to fixed store-night under-utilization and delivery-fee discounting. Hold the ₹25 fee, "
        "consolidate HYD/GGN hubs, and gate promos by basket size before any further expansion.",
        C_TEAL_BG, C_TEAL, styles["callout_teal"], width=W
    ))

    doc.build(story, onFirstPage=footer_cb("Zippto Night Owl — Confidential One-Page CFO Decision Memo"),
              onLaterPages=footer_cb("Zippto Night Owl — Confidential One-Page CFO Decision Memo"))
    print("Built:", out_path)


# ============================================================================
# 2. COMPLETE EXECUTIVE PDF REPORT
# ============================================================================
def build_final_report(audit, dq, fc_meta):
    styles = make_styles()
    out_path = REP / "Zippto_Night_Owl_Final_Report.pdf"
    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.8 * cm,
    )
    W = A4[0] - 3.6 * cm
    story = []

    # ---- COVER PAGE ----
    cover_banner = Table([[
        [
            Paragraph("INDIA AI OPEN · DATA ANALYST AUDIT &amp; STRATEGY REPORT",
                      ParagraphStyle("cv_eye", fontName="DV-B", fontSize=8.5, leading=12, textColor=colors.HexColor("#93C5FD"), spaceAfter=10)),
            Paragraph("Zippto Night Owl",
                      ParagraphStyle("cv_t", fontName="DV-B", fontSize=28, leading=32, textColor=colors.white, spaceAfter=6)),
            Paragraph("Data Audit, Unit Economics &amp;<br/>Free-Delivery Experiment Evaluation",
                      ParagraphStyle("cv_s", fontName="DV", fontSize=15.5, leading=21, textColor=colors.HexColor("#E2E8F0"), spaceAfter=14)),
            Paragraph("16-Week Audited Dataset (3 Aug – 22 Nov 2026) · 340,249 Raw Rows → 316,981 Clean Delivered Orders",
                      ParagraphStyle("cv_m", fontName="DV", fontSize=9.3, leading=13, textColor=colors.HexColor("#CBD5E1"), spaceAfter=14)),
            Paragraph("✓ DUAL-METHOD VERIFICATION: 36 / 36 SQL ↔ PYTHON CHECKS PASS (0 MISMATCHES)",
                      ParagraphStyle("cv_b1", fontName="DV-B", fontSize=8.4, leading=12, textColor=colors.HexColor("#A7F3D0"), spaceAfter=2)),
            Paragraph("✓ PRIVACY COMPLIANT: AGGREGATE-ONLY REPORT · ZERO PII / CUSTOMER IDs",
                      ParagraphStyle("cv_b2", fontName="DV-B", fontSize=8.4, leading=12, textColor=colors.HexColor("#A7F3D0"))),
        ]
    ]], colWidths=[W])
    cover_banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_NAVY),
        ("TOPPADDING", (0, 0), (-1, -1), 40),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 40),
        ("LEFTPADDING", (0, 0), (-1, -1), 24),
        ("RIGHTPADDING", (0, 0), (-1, -1), 24),
    ]))
    story.append(Spacer(1, 2.2 * cm))
    story.append(cover_banner)
    story.append(Spacer(1, 1.4 * cm))

    meta_tbl = [
        ["Prepared For", "Chief Financial Officer &amp; Leadership Team, Zippto"],
        ["Analysis Window", "Full 16 weeks: 3 Aug – 22 Nov 2026 · Post-launch Night Owl: 28 Sep – 22 Nov 2026 (56 nights)"],
        ["Verification Engines", "Method 1: SQLite 3.50.4 SQL (sql/audit_and_metrics.sql) · Method 2: Python/pandas/NumPy"],
        ["Statistical Methods", "Welch's t-test (exact incomplete beta), Fieller, Delta, 20,000-rep Bootstrap, SRM χ², OLS + DOW Forecast"],
        ["Report Date", "25 December 2026"],
        ["Executive Decision", "DO NOT scale universal free night delivery · Retain ₹25 fee · Consolidate HYD &amp; GGN hubs"],
    ]
    story.append(styled_table([["Report Metadata", "Details"]] + meta_tbl, [W * 0.30, W * 0.70], styles, pad_v=6.0))
    story.append(Spacer(1, 1.5 * cm))
    story.append(callout_box(
        "<b>Contents:</b>  1. Executive Summary  ·  2. Data Cleaning &amp; Quality Audit  ·  3. Methodology &amp; SQL Queries  ·  "
        "4. All 12 Verified Business Answers &amp; 36/36 Reconciliation  ·  5. Unit Economics &amp; Store Break-Even  ·  "
        "6. Refunds &amp; Delivery SLA  ·  7. A/B Experiment &amp; Statistical Inference  ·  8. Four-Week Forecast &amp; Limitations  ·  "
        "9. Strategic Recommendations  ·  10. Privacy &amp; Reproducibility Appendix",
        C_GRAY_BG, C_NAVY, styles["body"], width=W
    ))
    story.append(PageBreak())

    # ---- SECTION 1: EXECUTIVE SUMMARY ----
    story.append(Paragraph("1. Executive Summary", styles["h1"]))
    story.append(Paragraph(
        "Zippto launched <b>Night Owl</b> (00:00–03:59 IST delivery across 16 night-enabled stores in Bengaluru, Mumbai, Gurugram, and Hyderabad) "
        "on <b>28 September 2026</b> (Week 9). Over the subsequent 8 weeks (56 nights through 22 November 2026), Night Owl captured "
        "<b>29,343 delivered orders (16.89% of total volume)</b>, generated <b>₹13.94M in gross GMV</b>, delivered an impressive "
        "<b>80.31% on-time rate (15-min SLA)</b>, and achieved an <b>85.72% repeat rate</b> among night customers.",
        styles["body"],
    ))
    story.append(Paragraph(
        "Despite strong operational execution and repeat demand, Night Owl is <b>unprofitable at current pricing and footprint</b>: "
        "contribution margin per night order is <b>−₹21.52</b> (total <b>−₹631,513</b> across 8 weeks), compared to <b>+₹97.17</b> for day orders "
        "(<b>+₹14.03M</b>). Fixed night store costs (₹2,300/store-night = ₹2,060,800 total, or ₹70.23/order) and peak rider costs (₹58.00/order) "
        "exceed night net revenue (₹113.71/order). The shortfall is heavily concentrated in <b>Hyderabad (−₹52.14/order)</b> and "
        "<b>Gurugram (−₹50.65/order)</b>, while Mumbai (−₹9.41) and Bengaluru (−₹1.77) sit near break-even.",
        styles["body"],
    ))
    story.append(callout_box(
        "<b>Headline Experiment Verdict (Q12):</b> Eliminating the ₹25 night delivery fee increased night orders per assigned user by "
        "<b>+14.85%</b> (0.7467 vs. 0.6501, Welch <i>p</i> = 1.66e-10, 95% bootstrap CI [+10.02%, +19.82%]). However, it produced "
        "<b>no statistically significant lift in new-user conversion</b> (21.53% vs. 21.18%, <i>p</i> = 0.377) and reduced "
        "<b>variable contribution margin per assigned user by −₹12.48 (−30.96%, <i>p</i> = 5.50e-48)</b>. "
        "Recommendation: <b>Do not scale universal free night delivery.</b>",
        C_RED_BG, C_RED, styles["callout_red"], width=W
    ))
    story.append(Spacer(1, 5))
    story.append(add_img("fig2_weekly_launch_trend.png", 15.8, "Figure 1: 16-week clean delivered order volume showing Night Owl launch in Week 9 (28 Sep 2026).", styles))

    # ---- SECTION 2: DATA CLEANING & QUALITY AUDIT ----
    story.append(PageBreak())
    story.append(Paragraph("2. Data Cleaning &amp; Quality Audit", styles["h1"]))
    story.append(Paragraph(
        "Raw ingestion uncovered <b>four high-severity data-quality traps</b> that materially distort business metrics if handled naively. "
        "Every issue was resolved deterministically in both SQL and Python without altering the original dataset files.",
        styles["body"],
    ))
    dq_rows = [
        ["Audit Check / Trap", "Naive Result (Wrong)", "Verified Result (Fixed)", "Impact / Root Cause"],
        ["UTC → IST Timestamps (Q11)", "Night orders: 23,837 (13.73%)", "Night orders: <b>29,343 (16.89%)</b>", "102,224 legacy_pos rows end in 'Z' (+05:30 needed)"],
        ["Duplicate Orders (Q10)", "Exact-row dedup: 1,133 rows", "Semantic order_id dedup: <b>3,702 rows</b>", "2,569 missed due to city spelling &amp; UTC/IST diff"],
        ["Refund Key &amp; 6h Lag (Q9)", "0 joins; or Night ref <b>3.71%</b>", "10,005/10,005 joined; Night <b>2.72%</b>", "'-R' suffix + exact 6.0h lag crosses day/night"],
        ["Store-Night Zero Orders (Q6)", "Excl. store cost: +₹48.71/ord", "Full 896-night spine: <b>−₹21.52/ord</b>", "Min 10 ord/night (0 zero-order nights); ₹2.06M fixed"],
        ["City Spellings (Q2/Q7)", "13 fragmented city labels", "<b>4 canonical cities</b>, 0 unmapped", "Matched 100% against stores.csv (0 mismatches)"],
        ["Test / QA Orders", "917 raw rows (₹1.00 GMV)", "<b>Removed</b> (is_test=1 / C_TEST_QA)", "886 raw DELIVERED + 31 CANCELLED excluded"],
    ]
    story.append(styled_table(dq_rows, [W * 0.24, W * 0.23, W * 0.24, W * 0.29], styles, pad_v=4.0))
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "<b>Cleaning Pipeline Funnel:</b> 340,249 raw CSV rows → minus 3,702 duplicate rows = 336,547 unique <i>order_id</i> rows → "
        "minus 901 non-duplicate test rows = 335,646 real rows → split into <b>316,981 DELIVERED</b> (Q1), <b>10,005 REFUNDED</b> "
        "(linked via base_order_id), and <b>8,661 CANCELLED</b>. Post-launch window (≥ 2026-09-28 00:00 IST) contains <b>173,726</b> delivered orders.",
        styles["body"],
    ))
    story.append(add_img("fig1_utc_conversion_proof.png", 16.8, "Figure 2: Hourly distribution proving legacy_pos (+05:30 IST) aligns identically with native app IST orders (zero orders 04:00–05:59 IST).", styles))
    story.append(PageBreak())

    # ---- SECTION 3: METHODOLOGY & KEY SQL QUERIES ----
    story.append(Paragraph("3. Methodology, Definitions &amp; Reference SQL", styles["h1"]))
    story.append(Paragraph(
        "All definitions follow <i>questions.md</i> and <i>cost_sheet.json</i> verbatim: "
        "<b>Night</b> = 00:00:00–03:59:59 IST (<i>hour_ist IN 0..3</i>); <b>Day</b> = all other hours IST; "
        "<b>Since launch</b> = ≥ 2026-09-28 00:00:00 IST; <b>Net revenue</b> = 0.22 × (GMV − discount) + delivery_fee; "
        "<b>Packaging</b> = ₹7.00/order; <b>Night store cost</b> = ₹2,300 per night-enabled store per night; "
        "<b>Rider cost</b> = joined by <i>hour_ist</i> (₹58 for 00–03, ₹42 for 04–05 &amp; 22–23, ₹34 for 06–21).",
        styles["body"],
    ))
    sql_excerpt = """-- Core Standardization, Semantic Dedup, Refund Link & Store-Night Spine (SQLite 3.50.4)
CREATE VIEW v_orders_standardized AS
SELECT order_id, REPLACE(order_id, '-R', '') AS base_order_id, customer_id, store_id,
       CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
            WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
            WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' ELSE 'UNKNOWN' END AS city,
       CASE WHEN created_at LIKE '%Z' OR source_system = 'legacy_pos'
            THEN datetime(REPLACE(REPLACE(created_at, 'T', ' '), 'Z', ''), '+5 hours', '+30 minutes')
            ELSE datetime(created_at) END AS ts_ist,
       status, CAST(gmv AS REAL) AS gmv, CAST(discount AS REAL) AS discount,
       CAST(delivery_fee AS REAL) AS delivery_fee, promised_minutes, delivered_minutes, is_test
FROM raw_orders;

-- Complete Store-Night Spine (guarantees 0-order nights are always priced!)
WITH RECURSIVE dates(night_date) AS (
    SELECT date('2026-09-28') UNION ALL
    SELECT date(night_date, '+1 day') FROM dates WHERE night_date < date('2026-11-22')
)
SELECT st.store_id, st.city, d.night_date, COALESCE(n.cnt, 0) AS night_order_count, 2300.0 AS store_cost
FROM raw_stores st CROSS JOIN dates d
LEFT JOIN (SELECT store_id, date_ist, COUNT(*) AS cnt FROM v_delivered_clean
           WHERE since_launch = 1 AND is_night = 1 GROUP BY store_id, date_ist) n
  ON st.store_id = n.store_id AND d.night_date = n.date_ist
WHERE LOWER(TRIM(CAST(st.night_enabled AS TEXT))) IN ('1', 'true', 'yes');"""
    story.append(Preformatted(sql_excerpt, styles["code"]))
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "The full executable SQL file (<i>sql/audit_and_metrics.sql</i>) contains all 7 views and 12 tagged queries (<i>[Q1]</i>–<i>[Q12]</i>). "
        "Method 2 (<i>src/audit_dual_verify.py</i>) re-implements every metric independently using pandas/NumPy timezone-aware parsing and "
        "pure-Python exact regularized incomplete beta functions for Student's <i>t</i> p-values (no scipy dependency required).",
        styles["body"],
    ))

    # ---- SECTION 4: ALL 12 VERIFIED ANSWERS & RECONCILIATION ----
    story.append(Paragraph("4. The 12 Verified Business Answers &amp; Reconciliation", styles["h1"]))
    q_rows = [
        ["Q#", "Business Question", "Verified Answer", "SQL↔Py"],
        ["Q1", "Delivered orders after cleaning (all 16 weeks)", "<b>316,981</b> orders", "PASS (0)"],
        ["Q2", "Net GMV by city since launch (ranked)", "1. BLR ₹32,123,771.74 · 2. MUM ₹29,164,027.49<br/>3. GGN ₹17,017,372.66 · 4. HYD ₹16,815,852.52", "PASS (0)"],
        ["Q3", "Share of orders since launch that are night (%)", "<b>16.8904%</b> (29,343 / 173,726)", "PASS"],
        ["Q4", "Average order value (gross GMV) since launch", "Night: <b>₹475.08</b> · Day: <b>₹575.30</b><br/>(Net-of-refund: Night ₹462.16 · Day ₹564.89)", "PASS"],
        ["Q5", "On-time % (delivered ≤ promised minutes)", "Night: <b>80.3122%</b> (15m SLA) · Day: <b>66.5840%</b> (10m SLA)<br/>(Strict &lt;: Night 71.66% · Day 55.63%)", "PASS"],
        ["Q6", "Contribution margin per order since launch", "Night: <b>−₹21.5218</b> (−₹631,513.43 total)<br/>Day: <b>+₹97.1743</b> (+₹14,030,313.76 total)", "PASS"],
        ["Q7", "City with most negative CM per night order", "<b>Hyderabad (−₹52.1431)</b> &lt; GGN (−₹50.6547)<br/>&lt; MUM (−₹9.4084) &lt; BLR (−₹1.7692)", "PASS"],
        ["Q8", "Night repeat rate (≥2 of ≥1 night buyers)", "<b>85.7159%</b> (7,687 / 8,968 customers)", "PASS"],
        ["Q9", "Refund rate (refunded GMV % of GMV)", "Night: <b>2.7188%</b> (₹378,998.28)<br/>Day: <b>1.8104%</b> (₹1,503,782.75)", "PASS"],
        ["Q10", "Duplicate order rows removed", "<b>3,702</b> total raw (3,461 non-test DELIVERED,<br/>16 test DELIVERED, 123 REFUNDED, 102 CANCELLED)", "PASS (0)"],
        ["Q11", "Raw rows stamped in UTC", "<b>102,224</b> (100% legacy_pos, ends with 'Z')", "PASS (0)"],
        ["Q12", "Free-delivery vs control night orders/user &amp; lift", "Free delivery: <b>0.746706</b> (15,754 / 21,098)<br/>Control: <b>0.650129</b> (13,589 / 20,902) · Lift: <b>+14.8550%</b>", "PASS"],
    ]
    story.append(styled_table(q_rows, [W * 0.06, W * 0.36, W * 0.48, W * 0.10], styles, pad_v=3.8))
    story.append(Spacer(1, 4))
    story.append(callout_box(
        "<b>Reconciliation Summary (outputs/reconciliation_table.csv):</b> All <b>36 automated checks PASS (0 mismatches)</b>. "
        "Integer counts, city ranks, and totals match to <b>0.000000</b>; floating-point percentages and ₹/order ratios agree to "
        "≤ <b>4.76e-5</b> (strictly from SQL ROUND(..., 4)).",
        C_TEAL_BG, C_TEAL, styles["callout_teal"], width=W
    ))
    story.append(PageBreak())

    # ---- SECTION 5: UNIT ECONOMICS & STORE BREAK-EVEN ----
    story.append(Paragraph("5. Unit Economics, City Ranking &amp; Store Break-Even", styles["h1"]))
    story.append(add_img("fig3_city_net_gmv_and_cm.png", 17.0, "Figure 3: Q2 Net GMV ranking (left) and Q7 Night CM per order by city (right).", styles))
    story.append(add_img("fig4_unit_economics_waterfall.png", 17.0, "Figure 4: Per-order Contribution Margin waterfall (Night vs. Day, exact cost_sheet.json formula).", styles))

    # City economic table with refund sensitivity
    q7 = pd.read_csv(OUT / "city_metrics_aggregate.csv")
    c_rows = [["City", "Night Ord", "Net Rev", "Rider+Pkg", "Store Fixed", "CM / Ord (Base)", "Ref-Adj (22%)", "Ref-Adj (100%)"]]
    for r in q7.itertuples():
        c_rows.append([
            r.city, f"{r.night_orders:,}", f"₹{r.net_revenue:,.0f}", f"₹{r.rider_cost+r.packaging_cost:,.0f}",
            f"₹{r.city_store_cost:,.0f}", f"−₹{abs(r.cm_per_night_order):.2f}",
            f"−₹{abs(r.cm_per_night_order_ref_margin_adj):.2f}", f"−₹{abs(r.cm_per_night_order_ref_full_adj):.2f}",
        ])
    story.append(styled_table(c_rows, [W*0.14, W*0.10, W*0.13, W*0.13, W*0.13, W*0.13, W*0.12, W*0.12], styles, pad_v=3.5))
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "<i>Sensitivity Note:</i> Across all three refund treatments (base exact <i>cost_sheet.json</i>, 22% lost goods margin on refunds, "
        "and worst-case 100% refund absorption), Hyderabad remains the most negative city and the city ordering is unchanged.",
        styles["small"],
    ))
    story.append(add_img("fig5_store_breakeven.png", 16.8, "Figure 5: Actual orders/store-night vs. break-even threshold across all 16 night-enabled stores (56 nights).", styles))
    story.append(PageBreak())

    # ---- SECTION 6: REFUNDS & DELIVERY PERFORMANCE ----
    story.append(Paragraph("6. Refund Analysis &amp; Delivery SLA Performance", styles["h1"]))
    story.append(Paragraph(
        "Every deduplicated refund row (<b>10,005 / 10,005</b>) carries an <b>-R</b> suffix on <i>order_id</i> and is stamped "
        "<b>exactly 6.0 hours after</b> its originating delivered order. Consequently, 100% of the <b>1,357 night-order refunds</b> "
        "are stamped during daytime hours (06:00–09:59 IST), while <b>1,459 day-order refunds</b> (18:00–21:59 IST) are stamped "
        "between 00:00 and 03:59 IST—and <b>33 pre-launch orders</b> spill into post-launch. Attributing refunds to the original order "
        "is mandatory for accurate period and segment reporting.",
        styles["body"],
    ))
    story.append(add_img("fig6_refund_trap_and_ontime.png", 16.8, "Figure 6: Q9 Refund rate with 6-hour lag trap comparison (left) and Q5 On-time SLA performance (right).", styles))
    story.append(Paragraph(
        "<b>Refund Severity Profile:</b> Of the 10,005 matched refunds (all 16 weeks), only <b>66 (0.66%)</b> are full 100% refunds; "
        "<b>9,939 (99.34%)</b> are partial refunds ranging from 20% to 100% of original GMV (mean ratio = <b>0.6001</b>). "
        "Post-launch order-level refund incidence is <b>4.62%</b> at night vs. <b>2.99%</b> during the day (<b>1.55× higher</b>).",
        styles["body"],
    ))
    story.append(Paragraph(
        "<b>Delivery SLA Nuance:</b> Night orders carry a <b>15-minute promise</b> (vs. 10 minutes during the day), which helps explain "
        "the higher on-time percentage (<b>80.31%</b> vs. <b>66.58%</b> using <i>delivered ≤ promised</i>). Under a strict inequality "
        "(<i>&lt; promised</i>), Night is <b>71.66%</b> and Day is <b>55.63%</b> (2,539 night and 15,823 day orders arrived at the exact promised minute).",
        styles["body"],
    ))

    # ---- SECTION 7: A/B EXPERIMENT & STATISTICAL INFERENCE ----
    story.append(Paragraph("7. Free-Delivery A/B Experiment &amp; Statistical Inference", styles["h1"]))
    story.append(Paragraph(
        "All <b>42,000 customers</b> were assigned on 28 September 2026 to <b>free_delivery (n = 21,098)</b> or <b>control (n = 20,902)</b>. "
        "Treatment compliance was <b>100% exact</b> (₹0.00 fee on all 15,754 treatment night orders; ₹25.00 on all 13,589 control night orders; "
        "₹15.00 on all day orders). Pre-experiment diagnostics passed cleanly: <b>SRM χ² = 0.915 (p = 0.3389)</b> and "
        "<b>pre-launch A/A day orders = 3.408 vs. 3.414 (p = 0.8257)</b>.",
        styles["body"],
    ))
    story.append(add_img("fig7_experiment_forest.png", 17.0, "Figure 7: Relative lift and 95% CIs across inference methods, conversion/frequency decomposition, and variable CM per assigned user.", styles))

    exp = audit["q12_experiment"]
    p = exp["primary_orders_per_assigned_user"]
    vcm = exp["variable_cm_per_assigned_user"]
    cond = exp["conditional_orders_per_ordering_user"]
    conv = exp["conversion_1plus_night"]
    pois = exp["poisson_rate_ratio"]
    sp = exp["day_orders_since_launch_spillover"]
    e_rows = [
        ["Metric / Test", "Treatment", "Control", "Diff / Lift", "95% CI", "p-value"],
        ["Night orders / user (Welch)", f"{p['mean_treat']:.4f}", f"{p['mean_ctrl']:.4f}", f"+{p['lift_pct']:.2f}%", "[+10.02%, +19.82%]*", f"{p['p_value_welch']:.2e}"],
        ["Night orders / user (Naive Poisson)", f"{p['mean_treat']:.4f}", f"{p['mean_ctrl']:.4f}", f"+{pois['lift_pct']:.2f}%", "[+12.25%, +17.52%]**", f"{pois['p_value']:.2e}"],
        ["Conversion (≥1 night order)", f"{conv['p_treat']*100:.2f}%", f"{conv['p_ctrl']*100:.2f}%", f"+{conv['diff_pp']:.2f} pp", "[−0.43, +1.14] pp", f"{conv['p_value']:.4f}"],
        ["Orders | ≥1 night order (freq.)", f"{cond['mean_treat']:.4f}", f"{cond['mean_ctrl']:.4f}", f"+{cond['lift_pct']:.2f}%", "[+10.57%, +15.39%]*", f"{cond['p_value_welch']:.2e}"],
        ["Variable CM / assigned user", f"₹{vcm['mean_treat']:.2f}", f"₹{vcm['mean_ctrl']:.2f}", f"−₹{abs(vcm['abs_diff']):.2f} ({vcm['lift_pct']:.2f}%)", "[−34.31%, −27.25%]*", f"{vcm['p_value_welch']:.2e}"],
        ["Day orders/user (spillover check)", f"{sp['mean_treat']:.4f}", f"{sp['mean_ctrl']:.4f}", f"+{sp['lift_pct']:.2f}%", "[−0.83%, +2.71%]*", f"{sp['p_value_welch']:.4f}"],
    ]
    story.append(styled_table(e_rows, [W*0.29, W*0.11, W*0.11, W*0.17, W*0.20, W*0.12], styles, pad_v=3.4))
    story.append(Paragraph("<i>* 20,000-rep multinomial bootstrap (2k for float CM). ** Naive Poisson ignores overdispersion (Var/Mean ≈ 3.27–3.58) and understates CI width by ~46%.</i>", styles["small"]))
    story.append(Paragraph(
        "<b>City-Level Heterogeneity (Welch):</b> Gurugram <b>+21.88%</b> (p = 1.46e-4), Mumbai <b>+18.12%</b> (p = 2.05e-5), "
        "Bengaluru <b>+10.74%</b> (p = 0.0057), Hyderabad <b>+10.47%</b> (p = 0.0558, borderline). All city-level SRM checks pass "
        "(BLR p = 0.257, GGN p = 0.426, HYD p = 0.963, MUM p = 0.237).",
        styles["body"],
    ))
    story.append(Paragraph(
        "<b>Novelty Effect &amp; Order-Level Parity (Final Audit Finding):</b> Weekly lift decayed sharply from <b>+36.57% (Wk 9)</b> "
        "and +27.19% (Wk 10) to +10.19%–14.42% (Wk 11–14), +7.47% (Wk 15), and <b>−0.03% (Wk 16)</b>. Comparing first half "
        "(Wk 9–12: <b>+22.37%</b>) vs. second half (Wk 13–16: <b>+7.46%</b>) yields a highly significant novelty DiD of "
        "<b>−0.0477 orders/user (z = −5.833, p = 5.43e-9)</b>. Order-level AOV (₹475.54 vs. ₹474.54, p = 0.707), discount "
        "(₹10.73 vs. ₹10.97, p = 0.378), refund rate (2.70% vs. 2.73%), and on-time SLA (80.36% vs. 80.26%) were virtually identical—"
        "confirming the <b>−₹24.73/order</b> variable CM drop (₹37.26 vs. ₹61.99) is almost 100% the waived ₹25 delivery fee.",
        styles["body"],
    ))
    story.append(PageBreak())

    # ---- SECTION 8: 4-WEEK FORECAST & LIMITATIONS ----
    story.append(Paragraph("8. Four-Week Extrapolated Forecast &amp; Limitations", styles["h1"]))
    story.append(callout_box(
        "<b>Forecast Disclaimer:</b> The projections below are <b>statistical extrapolations</b> (additive OLS linear trend + "
        "day-of-week seasonality trained on 56 post-launch days) assuming constant pricing, promo mix, and active store count. "
        "They are <b>not actuals</b> and should be used strictly for status-quo baseline planning.",
        C_AMBER_BG, C_AMBER, styles["callout_amber"], width=W
    ))
    story.append(Spacer(1, 4))
    story.append(add_img("fig8_forecast_4w.png", 17.0, "Figure 8: Night orders actuals (56 days) + 28-day forecast (23 Nov – 20 Dec 2026) with 80% &amp; 95% prediction intervals.", styles))

    fc_rows = [["Scope (28 Days)", "14d Holdout MAPE", "Trend Slope/Day", "Proj. Orders", "Proj. Net GMV", "Proj. CM (₹/ord)"]]
    for key, lbl in [("ALL_night", "ALL — Night"), ("ALL_day", "ALL — Day"),
                     ("Bengaluru_night", "Bengaluru — Night"), ("Mumbai_night", "Mumbai — Night"),
                     ("Gurugram_night", "Gurugram — Night"), ("Hyderabad_night", "Hyderabad — Night")]:
        m = fc_meta["series"][key]
        cm_s = f"₹{m['forecast_28d_cm_inr']:,.0f} (₹{m['forecast_28d_cm_per_order']:.2f})"
        fc_rows.append([lbl, f"{m['mape_pct']:.2f}%", f"{m['daily_trend_slope_orders']:+.2f}",
                        f"{m['forecast_28d_orders']:,.0f}", f"₹{m['forecast_28d_net_gmv']/1e6:.2f}M", cm_s])
    story.append(styled_table(fc_rows, [W*0.21, W*0.14, W*0.14, W*0.13, W*0.14, W*0.24], styles, pad_v=3.5))
    story.append(Spacer(1, 5))
    story.append(Paragraph("<b>Key Analytical Limitations:</b>", styles["h2"]))
    story.append(Paragraph(
        "• <b>Fixed vs. Variable Store Accounting:</b> Cost sheet provides a flat ₹2,300/store-night; actual utilities, security, and "
        "rider retention bonuses may differ when consolidating hubs.<br/>"
        "• <b>Linear Elasticity Assumption:</b> The interactive dashboard simulator interpolates linearly between ₹25 and ₹0; "
        "true willingness-to-pay for intermediate fees (₹15, ₹19) or MOV gates (₹599+) requires live A/B testing.<br/>"
        "• <b>Short Post-Launch History:</b> Only 56 days (8 weeks) exist post-launch; seasonal festivals, weather shocks, or competitor "
        "promotions are not modeled in the 4-week forecast.<br/>"
        "• <b>Unobserved Refund Root Causes:</b> Order-level data lacks item/SKU and customer-complaint reason codes needed to separate "
        "missing items, spoilage, or delivery delays behind the 2.72% night refund rate.",
        styles["body"],
    ))

    # ---- SECTION 9: RECOMMENDATIONS ----
    story.append(PageBreak())
    story.append(Paragraph("9. Strategic Recommendations &amp; 90-Day Roadmap", styles["h1"]))
    rec_rows = [
        ["Priority", "Initiative", "Target / Timeline", "Expected Financial Impact"],
        ["P0 — Immediate", "End universal free delivery; keep ₹25 night fee", "Days 0–30", "Stops ~₹255k+ 8-wk subsidy drag in treatment arm"],
        ["P0 — Immediate", "Harden BI ETL (UTC→IST, -R join, order_id dedup)", "Days 0–30", "Eliminates 2,569 dup / 5,506 UTC / +36% refund bias"],
        ["P1 — High", "Consolidate HYD &amp; GGN from 4 → 2 night hubs", "Days 31–60", "Saves ~₹515,200 fixed store cost per 8 weeks"],
        ["P1 — High", "Pilot ₹599+ MOV free-delivery gate in BLR &amp; MUM", "Days 31–60", "Tests profitable AOV uplift without subsidizing ₹300 baskets"],
        ["P2 — Medium", "Audit night refunds (target 2.72% → &lt;2.0%)", "Days 61–90", "Recovers ~₹1.5–₹3.0/order lost goods margin"],
        ["P2 — Medium", "Optimize 02:00–04:00 IST rider shifts", "Days 61–90", "Lowers idle rider cost per order across trough hours"],
    ]
    story.append(styled_table(rec_rows, [W*0.16, W*0.36, W*0.15, W*0.33], styles, hdr_color=C_TEAL, pad_v=4.0))

    # ---- SECTION 10: PRIVACY & REPRODUCIBILITY APPENDIX ----
    story.append(Paragraph("10. Privacy, Security &amp; Reproducibility Appendix", styles["h1"]))
    story.append(Paragraph(
        "• <b>Data Privacy Controls:</b> Original raw dataset directory (<i>1797833337810-zippto_night_owl_v1.1/</i>), customer-level CSVs, "
        "ZIP files, secrets, and local caches are excluded via <i>.gitignore</i>. Automated regex scans confirm <b>0 customer IDs, "
        "0 order IDs, 0 rider IDs, and 0 credentials/tokens</b> exist in any dashboard file, report, chart, or aggregate output.<br/>"
        "• <b>Reproducible Pipeline:</b><br/>"
        "  1. <i>python src/audit_dual_verify.py</i> → executes SQLite SQL + independent Python pipeline (36/36 PASS).<br/>"
        "  2. <i>python src/build_extra_aggregates_and_forecast.py</i> → builds non-PII dashboard tables &amp; 4-week forecast.<br/>"
        "  3. <i>python src/generate_charts.py</i> → generates 8 publication-grade PNG charts in <i>assets/</i>.<br/>"
        "  4. <i>python src/build_pdfs.py</i> → builds the 1-page CFO memo PDF and this final executive report.<br/>"
        "  5. <i>streamlit run app.py</i> → launches the interactive Plotly dashboard (aggregate-only, zero PII).",
        styles["body"],
    ))

    doc.build(story, onFirstPage=footer_cb("Zippto Night Owl — Executive Audit & Strategy Report"),
              onLaterPages=footer_cb("Zippto Night Owl — Executive Audit & Strategy Report"))
    print("Built:", out_path)


def main():
    audit = json.loads((OUT / "audit_summary.json").read_text(encoding="utf-8"))
    dq = json.loads((OUT / "data_quality_summary.json").read_text(encoding="utf-8"))
    fc_meta = json.loads((OUT / "forecast_summary.json").read_text(encoding="utf-8"))
    build_cfo_memo(audit, dq, fc_meta)
    build_final_report(audit, dq, fc_meta)


if __name__ == "__main__":
    main()
