"""Build executive Excel workbook with live formulas, conditional formatting & native charts."""

from __future__ import annotations

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from .config import EXCEL_WORKBOOK_PATH, ensure_directories

# Theme palette
NAVY = "1E3A5F"
SLATE = "334155"
TEAL = "2A9D8F"
CORAL = "E63946"
LIGHT_BG = "F1F5F9"
CARD_BG = "F8FAFC"
BORDER_COLOR = "CBD5E1"
WHITE = "FFFFFF"

THIN_BORDER = Border(
    left=Side(style="thin", color=BORDER_COLOR),
    right=Side(style="thin", color=BORDER_COLOR),
    top=Side(style="thin", color=BORDER_COLOR),
    bottom=Side(style="thin", color=BORDER_COLOR),
)
HEADER_FILL = PatternFill("solid", fgColor=NAVY)
SUBHEADER_FILL = PatternFill("solid", fgColor="2E5077")
CARD_FILL = PatternFill("solid", fgColor=CARD_BG)
ALT_FILL = PatternFill("solid", fgColor=LIGHT_BG)
HEADER_FONT = Font(color=WHITE, bold=True, size=10, name="Calibri")
TITLE_FONT = Font(color=WHITE, bold=True, size=16, name="Calibri")
SECTION_FONT = Font(color=NAVY, bold=True, size=11, name="Calibri")
KPI_LABEL_FONT = Font(color=SLATE, bold=True, size=9, name="Calibri")
KPI_VALUE_FONT = Font(color=NAVY, bold=True, size=15, name="Calibri")
DATA_FONT = Font(color="0F172A", size=9.5, name="Calibri")


def _auto_fit_columns(ws, min_width: int = 10, max_width: int = 38) -> None:
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            val = cell.value
            if val is None or (isinstance(val, str) and val.startswith("=")):
                continue
            max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = max(min_width, min(max_width, max_len + 3))


def _style_table_header(ws, row: int, start_col: int, headers: list[str]) -> None:
    for offset, text in enumerate(headers):
        cell = ws.cell(row=row, column=start_col + offset, value=text)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[row].height = 26


def _add_banner(ws, title: str, subtitle: str, max_col: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(row=1, column=1, value=title)
    c1.font = TITLE_FONT
    c1.fill = HEADER_FILL
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 34

    c2 = ws.cell(row=2, column=1, value=subtitle)
    c2.font = Font(color="E2E8F0", italic=True, size=9.5, name="Calibri")
    c2.fill = SUBHEADER_FILL
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20


def build_excel_workbook(df: pd.DataFrame, sql_results: dict[str, pd.DataFrame]) -> None:
    """Create formula-driven Executive Analytics Workbook (zero ML)."""
    ensure_directories()
    wb = Workbook()

    # ------------------------------------------------------------------
    # Sheet 6 (created early so formulas know exact Clean_Data columns)
    # ------------------------------------------------------------------
    clean_cols = [
        "EmployeeNumber", "Department", "JobRole", "Age", "AgeGroup", "Gender",
        "MaritalStatus", "EducationLabel", "BusinessTravel", "OverTime",
        "JobLevel", "MonthlyIncome", "AnnualSalary", "RoleMedianIncome",
        "PayGapVsRoleMedianPct", "IncomeBand", "PercentSalaryHike",
        "StockOptionLevel", "DistanceFromHome", "CommuteBand",
        "YearsAtCompany", "TenureBand", "YearsInCurrentRole",
        "YearsSinceLastPromotion", "PromotionGapBand", "YearsWithCurrManager",
        "JobSatisfaction", "EnvironmentSatisfaction", "WorkLifeBalance",
        "JobInvolvement", "EngagementScore", "Attrition", "AttritionFlag",
        "EstReplacementCost", "RiskScore_RuleBased", "RiskTier",
        "TopRiskDrivers", "RecommendedAction",
    ]
    clean_df = df[clean_cols].copy()
    n_rows = len(clean_df)
    data_last = n_rows + 1
    col_letter = {name: get_column_letter(i + 1) for i, name in enumerate(clean_cols)}

    # Helper to build Excel range references to Clean_Data
    def rng(col_name: str) -> str:
        ltr = col_letter[col_name]
        return f"Clean_Data!${ltr}$2:${ltr}${data_last}"

    # ------------------------------------------------------------------
    # 1. EXECUTIVE DASHBOARD
    # ------------------------------------------------------------------
    ws_dash = wb.active
    ws_dash.title = "Executive_Dashboard"
    ws_dash.views.sheetView[0].showGridLines = False

    _add_banner(
        ws_dash,
        "EMPLOYEE ATTRITION ANALYTICS — EXECUTIVE DASHBOARD",
        "Kaggle IBM HR Analytics Dataset  |  Live Excel Formulas (COUNTIFS / SUMIFS / AVERAGEIFS)  |  Zero ML",
        max_col=12,
    )

    # KPI Cards (rows 4-5)
    kpis = [
        ("TOTAL HEADCOUNT", f"=COUNTA({rng('EmployeeNumber')})", "#,##0"),
        ("ACTIVE EMPLOYEES", f'=COUNTIF({rng("Attrition")},"No")', "#,##0"),
        ("TOTAL LEAVERS", f'=COUNTIF({rng("Attrition")},"Yes")', "#,##0"),
        ("ATTRITION RATE", f'=AVERAGE({rng("AttritionFlag")})', "0.0%"),
        ("HISTORICAL COST (1.5×)", f'=SUMIF({rng("Attrition")},"Yes",{rng("EstReplacementCost")})', "$#,##0"),
        ("HIGH/CRIT ACTIVE", f'=COUNTIFS({rng("Attrition")},"No",{rng("RiskTier")},"High")+COUNTIFS({rng("Attrition")},"No",{rng("RiskTier")},"Critical")', "#,##0"),
    ]
    for i, (label, formula, num_fmt) in enumerate(kpis):
        c_start = 1 + i * 2
        ws_dash.merge_cells(start_row=4, start_column=c_start, end_row=4, end_column=c_start + 1)
        ws_dash.merge_cells(start_row=5, start_column=c_start, end_row=5, end_column=c_start + 1)
        lc = ws_dash.cell(row=4, column=c_start, value=label)
        vc = ws_dash.cell(row=5, column=c_start, value=formula)
        for col_i in (c_start, c_start + 1):
            ws_dash.cell(row=4, column=col_i).fill = CARD_FILL
            ws_dash.cell(row=5, column=col_i).fill = CARD_FILL
            ws_dash.cell(row=4, column=col_i).border = THIN_BORDER
            ws_dash.cell(row=5, column=col_i).border = THIN_BORDER
        lc.font = KPI_LABEL_FONT
        lc.alignment = Alignment(horizontal="center", vertical="center")
        vc.font = KPI_VALUE_FONT
        vc.number_format = num_fmt
        vc.alignment = Alignment(horizontal="center", vertical="center")
    ws_dash.row_dimensions[4].height = 19
    ws_dash.row_dimensions[5].height = 30

    # Department Summary Table (live formulas)
    ws_dash.cell(row=7, column=1, value="1. Department Attrition & Cost Summary (Live Formulas)").font = SECTION_FONT
    dept_headers = ["Department", "Headcount", "Leavers", "Attrition %", "Avg Income ($)", "OverTime %", "Replacement Cost ($)"]
    _style_table_header(ws_dash, 8, 1, dept_headers)
    depts = sorted(df["Department"].unique())
    for i, dept in enumerate(depts):
        r = 9 + i
        ws_dash.cell(r, 1, dept)
        ws_dash.cell(r, 2, f'=COUNTIF({rng("Department")},A{r})').number_format = "#,##0"
        ws_dash.cell(r, 3, f'=COUNTIFS({rng("Department")},A{r},{rng("Attrition")},"Yes")').number_format = "#,##0"
        ws_dash.cell(r, 4, f"=IF(B{r}=0,0,C{r}/B{r})").number_format = "0.0%"
        ws_dash.cell(r, 5, f'=AVERAGEIF({rng("Department")},A{r},{rng("MonthlyIncome")})').number_format = "$#,##0"
        ws_dash.cell(r, 6, f'=COUNTIFS({rng("Department")},A{r},{rng("OverTime")},"Yes")/B{r}').number_format = "0.0%"
        ws_dash.cell(r, 7, f'=SUMIFS({rng("EstReplacementCost")},{rng("Department")},A{r},{rng("Attrition")},"Yes")').number_format = "$#,##0"
        for c in range(1, 8):
            cell = ws_dash.cell(r, c)
            cell.border = THIN_BORDER
            cell.font = DATA_FONT
            if i % 2 == 1:
                cell.fill = ALT_FILL
    # Total row
    tr = 9 + len(depts)
    ws_dash.cell(tr, 1, "Total / Company")
    ws_dash.cell(tr, 2, f"=SUM(B9:B{tr-1})").number_format = "#,##0"
    ws_dash.cell(tr, 3, f"=SUM(C9:C{tr-1})").number_format = "#,##0"
    ws_dash.cell(tr, 4, f"=C{tr}/B{tr}").number_format = "0.0%"
    ws_dash.cell(tr, 5, f'=AVERAGE({rng("MonthlyIncome")})').number_format = "$#,##0"
    ws_dash.cell(tr, 6, f'=COUNTIF({rng("OverTime")},"Yes")/B{tr}').number_format = "0.0%"
    ws_dash.cell(tr, 7, f"=SUM(G9:G{tr-1})").number_format = "$#,##0"
    for c in range(1, 8):
        cell = ws_dash.cell(tr, c)
        cell.border = THIN_BORDER
        cell.font = Font(bold=True, size=9.5, color=NAVY)
        cell.fill = PatternFill("solid", fgColor="E2E8F0")

    # OverTime Impact Table
    ws_dash.cell(row=14, column=1, value="2. OverTime Impact (Live Formulas)").font = SECTION_FONT
    _style_table_header(ws_dash, 15, 1, ["OverTime", "Headcount", "Leavers", "Attrition %", "Avg Income ($)", "Avg WLB", "Replacement Cost ($)"])
    for i, ot in enumerate(["No", "Yes"]):
        r = 16 + i
        ws_dash.cell(r, 1, ot)
        ws_dash.cell(r, 2, f'=COUNTIF({rng("OverTime")},A{r})').number_format = "#,##0"
        ws_dash.cell(r, 3, f'=COUNTIFS({rng("OverTime")},A{r},{rng("Attrition")},"Yes")').number_format = "#,##0"
        ws_dash.cell(r, 4, f"=C{r}/B{r}").number_format = "0.0%"
        ws_dash.cell(r, 5, f'=AVERAGEIF({rng("OverTime")},A{r},{rng("MonthlyIncome")})').number_format = "$#,##0"
        ws_dash.cell(r, 6, f'=AVERAGEIF({rng("OverTime")},A{r},{rng("WorkLifeBalance")})').number_format = "0.00"
        ws_dash.cell(r, 7, f'=SUMIFS({rng("EstReplacementCost")},{rng("OverTime")},A{r},{rng("Attrition")},"Yes")').number_format = "$#,##0"
        for c in range(1, 8):
            cell = ws_dash.cell(r, c)
            cell.border = THIN_BORDER
            cell.font = DATA_FONT
            if i % 2 == 1:
                cell.fill = ALT_FILL

    # Rule-Based Risk Tier Validation Table
    ws_dash.cell(row=20, column=1, value="3. Rule-Based Risk Scorecard Summary (Live Formulas — No ML)").font = SECTION_FONT
    _style_table_header(ws_dash, 21, 1, ["Risk Tier", "Total Staff", "Historical Leavers", "Observed Attr. %", "Active Staff", "Active Exposure ($)", "Avg Risk Score"])
    for i, tier in enumerate(["Low", "Moderate", "High", "Critical"]):
        r = 22 + i
        ws_dash.cell(r, 1, tier)
        ws_dash.cell(r, 2, f'=COUNTIF({rng("RiskTier")},A{r})').number_format = "#,##0"
        ws_dash.cell(r, 3, f'=COUNTIFS({rng("RiskTier")},A{r},{rng("Attrition")},"Yes")').number_format = "#,##0"
        ws_dash.cell(r, 4, f"=IF(B{r}=0,0,C{r}/B{r})").number_format = "0.0%"
        ws_dash.cell(r, 5, f'=COUNTIFS({rng("RiskTier")},A{r},{rng("Attrition")},"No")').number_format = "#,##0"
        ws_dash.cell(r, 6, f'=SUMIFS({rng("EstReplacementCost")},{rng("RiskTier")},A{r},{rng("Attrition")},"No")').number_format = "$#,##0"
        ws_dash.cell(r, 7, f'=AVERAGEIF({rng("RiskTier")},A{r},{rng("RiskScore_RuleBased")})').number_format = "0.0"
        for c in range(1, 8):
            cell = ws_dash.cell(r, c)
            cell.border = THIN_BORDER
            cell.font = DATA_FONT
            if i % 2 == 1:
                cell.fill = ALT_FILL

    # Embedded Native Excel Charts on Dashboard
    ch_dept = BarChart()
    ch_dept.type = "col"
    ch_dept.title = "Attrition Rate by Department"
    ch_dept.y_axis.title = "Attrition %"
    ch_dept.y_axis.number_format = "0%"
    ch_dept.legend = None
    data_ref = Reference(ws_dash, min_col=4, min_row=8, max_row=11)
    cat_ref = Reference(ws_dash, min_col=1, min_row=9, max_row=11)
    ch_dept.add_data(data_ref, titles_from_data=True)
    ch_dept.set_categories(cat_ref)
    ch_dept.series[0].graphicalProperties.solidFill = NAVY
    ch_dept.width = 13.5
    ch_dept.height = 7.5
    ws_dash.add_chart(ch_dept, "I7")

    ch_ot = BarChart()
    ch_ot.type = "col"
    ch_ot.title = "Attrition Rate: OverTime No vs Yes"
    ch_ot.y_axis.number_format = "0%"
    ch_ot.legend = None
    ch_ot.add_data(Reference(ws_dash, min_col=4, min_row=15, max_row=17), titles_from_data=True)
    ch_ot.set_categories(Reference(ws_dash, min_col=1, min_row=16, max_row=17))
    ch_ot.series[0].graphicalProperties.solidFill = CORAL
    ch_ot.width = 13.5
    ch_ot.height = 7.0
    ws_dash.add_chart(ch_ot, "I19")

    # Dashboard column widths
    dash_widths = {1: 24, 2: 12, 3: 13, 4: 13, 5: 15, 6: 16, 7: 20, 8: 3, 9: 14, 10: 14, 11: 14, 12: 14}
    for col_idx, w in dash_widths.items():
        ws_dash.column_dimensions[get_column_letter(col_idx)].width = w

    # ------------------------------------------------------------------
    # 2. JOB ROLE ANALYSIS (Live Formulas + Bar Chart)
    # ------------------------------------------------------------------
    ws_role = wb.create_sheet("Job_Role_Analysis")
    ws_role.views.sheetView[0].showGridLines = False
    _add_banner(ws_role, "JOB ROLE ATTRITION & COMPENSATION BENCHMARKS", "Live COUNTIFS / AVERAGEIFS / SUMIFS formulas linked to Clean_Data", 8)
    _style_table_header(ws_role, 4, 1, ["Job Role", "Headcount", "Leavers", "Attrition %", "Avg Income ($)", "Median Pay Gap %", "OverTime %", "Replacement Cost ($)"])
    roles = df.groupby("JobRole")["AttritionFlag"].mean().sort_values(ascending=False).index.tolist()
    for i, role in enumerate(roles):
        r = 5 + i
        ws_role.cell(r, 1, role)
        ws_role.cell(r, 2, f'=COUNTIF({rng("JobRole")},A{r})').number_format = "#,##0"
        ws_role.cell(r, 3, f'=COUNTIFS({rng("JobRole")},A{r},{rng("Attrition")},"Yes")').number_format = "#,##0"
        ws_role.cell(r, 4, f"=C{r}/B{r}").number_format = "0.0%"
        ws_role.cell(r, 5, f'=AVERAGEIF({rng("JobRole")},A{r},{rng("MonthlyIncome")})').number_format = "$#,##0"
        ws_role.cell(r, 6, f'=AVERAGEIF({rng("JobRole")},A{r},{rng("PayGapVsRoleMedianPct")})/100').number_format = "0.0%"
        ws_role.cell(r, 7, f'=COUNTIFS({rng("JobRole")},A{r},{rng("OverTime")},"Yes")/B{r}').number_format = "0.0%"
        ws_role.cell(r, 8, f'=SUMIFS({rng("EstReplacementCost")},{rng("JobRole")},A{r},{rng("Attrition")},"Yes")').number_format = "$#,##0"
        for c in range(1, 9):
            cell = ws_role.cell(r, c)
            cell.border = THIN_BORDER
            cell.font = DATA_FONT
            if i % 2 == 1:
                cell.fill = ALT_FILL
    ws_role.conditional_formatting.add(
        f"D5:D{4+len(roles)}",
        ColorScaleRule(start_type="num", start_value=0.05, start_color="BBF7D0",
                       mid_type="num", mid_value=0.16, mid_color="FEF08A",
                       end_type="num", end_value=0.40, end_color="FCA5A5"),
    )
    ch_role = BarChart()
    ch_role.type = "bar"
    ch_role.title = "Attrition Rate by Job Role"
    ch_role.legend = None
    ch_role.x_axis.number_format = "0%"
    ch_role.add_data(Reference(ws_role, min_col=4, min_row=4, max_row=4 + len(roles)), titles_from_data=True)
    ch_role.set_categories(Reference(ws_role, min_col=1, min_row=5, max_row=4 + len(roles)))
    ch_role.series[0].graphicalProperties.solidFill = TEAL
    ch_role.width = 20
    ch_role.height = 11
    ws_role.add_chart(ch_role, "A16")
    _auto_fit_columns(ws_role)

    # ------------------------------------------------------------------
    # 3. TENURE & PAY BANDS
    # ------------------------------------------------------------------
    ws_tb = wb.create_sheet("Tenure_And_Pay_Bands")
    ws_tb.views.sheetView[0].showGridLines = False
    _add_banner(ws_tb, "TENURE, INCOME & COMMUTE SEGMENT ANALYSIS", "All metrics computed dynamically via Excel formulas", 7)

    def _band_table(start_row: int, title: str, col_name: str, values: list[str], label: str) -> int:
        ws_tb.cell(start_row, 1, title).font = SECTION_FONT
        _style_table_header(ws_tb, start_row + 1, 1, [label, "Headcount", "Leavers", "Attrition %", "Retention %", "Avg Income ($)", "Replacement Cost ($)"])
        for i, val in enumerate(values):
            r = start_row + 2 + i
            ws_tb.cell(r, 1, val)
            ws_tb.cell(r, 2, f'=COUNTIF({rng(col_name)},A{r})').number_format = "#,##0"
            ws_tb.cell(r, 3, f'=COUNTIFS({rng(col_name)},A{r},{rng("Attrition")},"Yes")').number_format = "#,##0"
            ws_tb.cell(r, 4, f"=IF(B{r}=0,0,C{r}/B{r})").number_format = "0.0%"
            ws_tb.cell(r, 5, f"=1-D{r}").number_format = "0.0%"
            ws_tb.cell(r, 6, f'=AVERAGEIF({rng(col_name)},A{r},{rng("MonthlyIncome")})').number_format = "$#,##0"
            ws_tb.cell(r, 7, f'=SUMIFS({rng("EstReplacementCost")},{rng(col_name)},A{r},{rng("Attrition")},"Yes")').number_format = "$#,##0"
            for c in range(1, 8):
                cell = ws_tb.cell(r, c)
                cell.border = THIN_BORDER
                cell.font = DATA_FONT
                if i % 2 == 1:
                    cell.fill = ALT_FILL
        return start_row + 2 + len(values) + 2

    next_r = _band_table(4, "Attrition by Tenure Band", "TenureBand", ["0-1 yrs", "2-3 yrs", "4-6 yrs", "7-10 yrs", "11+ yrs"], "Tenure Band")
    next_r = _band_table(next_r, "Attrition by Monthly Income Band", "IncomeBand", ["<$3k", "$3k-$6k", "$6k-$10k", "$10k+"], "Income Band")
    _band_table(next_r, "Attrition by Commute Distance Band", "CommuteBand", ["Near (1-5 mi)", "Medium (6-10 mi)", "Far (11-20 mi)", "Very Far (21+ mi)"], "Commute Band")

    ch_ten = BarChart()
    ch_ten.type = "col"
    ch_ten.title = "Attrition Rate by Tenure Band"
    ch_ten.legend = None
    ch_ten.y_axis.number_format = "0%"
    ch_ten.add_data(Reference(ws_tb, min_col=4, min_row=5, max_row=10), titles_from_data=True)
    ch_ten.set_categories(Reference(ws_tb, min_col=1, min_row=6, max_row=10))
    ch_ten.series[0].graphicalProperties.solidFill = "2E86AB"
    ch_ten.width = 14
    ch_ten.height = 8
    ws_tb.add_chart(ch_ten, "I4")
    _auto_fit_columns(ws_tb)

    # ------------------------------------------------------------------
    # 4. ACTIVE RISK SCORECARD (Rule-Based, No ML)
    # ------------------------------------------------------------------
    ws_risk = wb.create_sheet("Risk_Scorecard")
    active_sc = df[df["Attrition"] == "No"].sort_values(
        ["RiskScore_RuleBased", "EstReplacementCost"], ascending=[False, False]
    )
    risk_cols = [
        "EmployeeNumber", "Department", "JobRole", "Age", "MonthlyIncome",
        "PayGapVsRoleMedianPct", "OverTime", "YearsAtCompany", "StockOptionLevel",
        "JobSatisfaction", "WorkLifeBalance", "EstReplacementCost",
        "RiskScore_RuleBased", "RiskTier", "TopRiskDrivers", "RecommendedAction",
    ]
    _style_table_header(ws_risk, 1, 1, risk_cols)
    for r_idx, (_, row) in enumerate(active_sc[risk_cols].iterrows(), start=2):
        for c_idx, col_name in enumerate(risk_cols, start=1):
            cell = ws_risk.cell(r_idx, c_idx, row[col_name])
            cell.font = DATA_FONT
            cell.border = THIN_BORDER
            if col_name in {"MonthlyIncome", "EstReplacementCost"}:
                cell.number_format = "$#,##0"
            elif col_name == "PayGapVsRoleMedianPct":
                cell.number_format = "0.0\"%\""
    ws_risk.freeze_panes = "A2"
    ws_risk.auto_filter.ref = f"A1:{get_column_letter(len(risk_cols))}{len(active_sc)+1}"
    ws_risk.conditional_formatting.add(
        f"M2:M{len(active_sc)+1}",
        ColorScaleRule(start_type="num", start_value=10, start_color="BBF7D0",
                       mid_type="num", mid_value=45, mid_color="FEF08A",
                       end_type="num", end_value=80, end_color="FCA5A5"),
    )
    red_fill = PatternFill("solid", fgColor="FEE2E2")
    ws_risk.conditional_formatting.add(
        f"N2:N{len(active_sc)+1}",
        FormulaRule(formula=['$N2="Critical"'], fill=red_fill, font=Font(color="991B1B", bold=True)),
    )
    _auto_fit_columns(ws_risk, min_width=11, max_width=40)

    # ------------------------------------------------------------------
    # 5. SQL QUERY OUTPUTS SNAPSHOT
    # ------------------------------------------------------------------
    ws_sql = wb.create_sheet("SQL_Query_Outputs")
    ws_sql.views.sheetView[0].showGridLines = False
    _add_banner(ws_sql, "SQL ANALYTICS QUERY OUTPUTS (SQLite)", "Generated from sql/attrition_analytics.sql (CTEs, Window Functions, Joins)", 9)
    cur_r = 4
    selected_queries = [
        "03_job_role_ranking",
        "04_overtime_travel_matrix",
        "05_income_quartile_analysis",
        "07_pay_equity_vs_role_median",
        "10_high_risk_segments",
        "12_cost_pareto_by_role",
    ]
    for qname in selected_queries:
        if qname not in sql_results:
            continue
        qdf = sql_results[qname]
        ws_sql.cell(cur_r, 1, f"Query: {qname}").font = SECTION_FONT
        _style_table_header(ws_sql, cur_r + 1, 1, list(qdf.columns))
        for r_off, (_, row) in enumerate(qdf.iterrows()):
            rr = cur_r + 2 + r_off
            for c_off, val in enumerate(row):
                cell = ws_sql.cell(rr, 1 + c_off, val)
                cell.font = DATA_FONT
                cell.border = THIN_BORDER
                if r_off % 2 == 1:
                    cell.fill = ALT_FILL
        cur_r += len(qdf) + 4
    _auto_fit_columns(ws_sql, min_width=12, max_width=32)

    # ------------------------------------------------------------------
    # 6. CLEAN DATA (PivotTable-ready Excel Table)
    # ------------------------------------------------------------------
    ws_data = wb.create_sheet("Clean_Data")
    for c_idx, col_name in enumerate(clean_cols, start=1):
        ws_data.cell(1, c_idx, col_name)
    for r_idx, (_, row) in enumerate(clean_df.iterrows(), start=2):
        for c_idx, col_name in enumerate(clean_cols, start=1):
            cell = ws_data.cell(r_idx, c_idx, row[col_name])
            if col_name in {"MonthlyIncome", "AnnualSalary", "RoleMedianIncome", "EstReplacementCost"}:
                cell.number_format = "$#,##0"
    table_ref = f"A1:{get_column_letter(len(clean_cols))}{n_rows+1}"
    tbl = Table(displayName="tbl_HRAttrition", ref=table_ref)
    tbl.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws_data.add_table(tbl)
    ws_data.freeze_panes = "A2"
    _auto_fit_columns(ws_data, min_width=11, max_width=34)

    wb.save(EXCEL_WORKBOOK_PATH)
