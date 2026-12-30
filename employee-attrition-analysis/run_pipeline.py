"""End-to-end Data Analytics & BI pipeline (Python + SQL + Excel + Power BI/Tableau, NO ML)."""

from __future__ import annotations

import json
from datetime import datetime

from src.bi_export import export_bi_package
from src.config import (
    ANALYTICS_SUMMARY_PATH,
    DB_PATH,
    EXCEL_WORKBOOK_PATH,
    REPORT_PATH,
    SQL_RESULTS_DIR,
    ensure_directories,
)
from src.data_loader import clean_data, ensure_dataset, load_raw_data, validate_data_quality
from src.eda_stats import run_statistical_eda
from src.excel_builder import build_excel_workbook
from src.sql_analytics import build_sqlite_warehouse, run_all_sql_queries


def _write_markdown_report(
    dq: dict,
    stats_summary: dict,
    sql_results: dict,
    bi_paths: dict,
) -> None:
    top_num = stats_summary["numeric_tests"][:6]
    top_cat = stats_summary["categorical_tests"][:5]
    top_segs = stats_summary["high_risk_segments"][:6]
    tier_val = stats_summary["risk_tier_validation"]
    dept_df = sql_results["02_department_summary"]
    kpi_row = sql_results["01_executive_kpis"].iloc[0]

    num_rows = "\n".join(
        f"| `{r['Feature']}` | {r['Mean_Stay']:.2f} | {r['Mean_Leave']:.2f} | {r['Rank_Biserial_r']:+.3f} | {r['Cohens_d']:+.3f} | {r['MWU_q_value_FDR']:.2e} |"
        for r in top_num
    )
    cat_rows = "\n".join(
        f"| `{r['Feature']}` | {r['Cramers_V']:.3f} | {r['Highest_Risk_Category']} ({r['Highest_Risk_Rate']*100:.1f}%) | {r['Lowest_Risk_Category']} ({r['Lowest_Risk_Rate']*100:.1f}%) | {r['q_value_FDR']:.2e} |"
        for r in top_cat
    )
    seg_rows = "\n".join(
        f"| {r['Segment']} | {r['Headcount']} | {r['AttritionRate']*100:.1f}% | {r['LiftVsBaseline']:.2f}× |"
        for r in top_segs
    )
    dept_rows = "\n".join(
        f"| {r['department']} | {int(r['headcount'])} | {int(r['leavers'])} | {r['attrition_rate_pct']:.1f}% | {r['overtime_share_pct']:.1f}% | ${r['avg_monthly_income']:,.0f} | ${r['total_replacement_cost_usd']:,.0f} |"
        for _, r in dept_df.iterrows()
    )
    tier_rows = "\n".join(
        f"| **{r['RiskTier']}** | {int(r['Total_Headcount'])} | {int(r['Leavers'])} | {r['Observed_Attrition_Rate']*100:.1f}% | {stats_summary['active_risk_tier_counts'].get(r['RiskTier'], 0)} |"
        for r in tier_val
    )

    report = f"""# Employee Attrition Analysis — Data Analytics & BI Report

*Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} using **Python, SQL (SQLite), Excel, and Power BI / Tableau** assets (**Zero Machine Learning**).*

---

## 1. Executive Summary

- **Dataset:** Kaggle IBM HR Analytics (`{dq['n_rows']:,}` employees, `{dq['n_columns']}` raw columns, `{dq['missing_values_total']}` missing values, `{dq['duplicate_rows']}` duplicates)
- **Active Headcount:** **`{int(kpi_row['active_employees']):,}`** | **Total Leavers:** **`{int(kpi_row['total_leavers']):,}`**
- **Overall Attrition Rate:** **`{kpi_row['attrition_rate_pct']:.2f}%`**
- **Avg Monthly Income:** **`${kpi_row['avg_monthly_income']:,.0f}`** | **Avg Tenure:** **`{kpi_row['avg_tenure_years']:.2f}` yrs**
- **Historical Replacement Cost (1.5× salary):** **`${kpi_row['historical_replacement_cost_usd']:,.0f}`**
- **Active High/Critical Risk Employees (Rule-Based Scorecard):** **`{stats_summary['active_risk_tier_counts'].get('High', 0) + stats_summary['active_risk_tier_counts'].get('Critical', 0)}`**

---

## 2. Department Breakdown (SQL Output)

| Department | Headcount | Leavers | Attrition % | OverTime % | Avg Income | Replacement Cost |
|---|---:|---:|---:|---:|---:|---:|
{dept_rows}

---

## 3. Key Statistical Drivers (FDR-Adjusted Hypothesis Tests)

### Top Numeric & Ordinal Drivers (Mann-Whitney U & Effect Size)

| Feature | Mean (Stay) | Mean (Leave) | Rank-Biserial r | Cohen's d | FDR q-value |
|---|---:|---:|---:|---:|---:|
{num_rows}

### Top Categorical Drivers (Chi-Square & Cramér's V)

| Feature | Cramér's V | Highest-Risk Group | Lowest-Risk Group | FDR q-value |
|---|---:|---|---|---:|
{cat_rows}

### Top High-Risk Multi-Factor Segments (n ≥ 25)

| Segment | Headcount | Attrition Rate | Lift vs Baseline |
|---|---:|---:|---:|
{seg_rows}

---

## 4. Transparent Rule-Based Risk Scorecard (Zero ML)

Employees are scored 0–100 using additive, business-interpretable rules grounded in observed attrition drivers (overtime strain, low/below-median pay, early tenure, no stock options, frequent travel, low satisfaction/WLB, long commute, promotion gap).

| Risk Tier | Total Employees | Historical Leavers | Observed Attrition % | Active Employees |
|---|---:|---:|---:|---:|
{tier_rows}

---

## 5. Multi-Tool Deliverables

| Tool | Artifact Path | What It Contains |
|---|---|---|
| **Python** | `src/`, `reports/figures/*.png`, `app.py` | Data cleaning, hypothesis tests, Kaplan-Meier survival curves, 6 charts, interactive Streamlit analytics dashboard |
| **SQL (SQLite)** | `data/processed/hr_attrition.db`, `sql/attrition_analytics.sql`, `outputs/sql_results/*.csv` | Star schema (`dim_employees`, `dim_department_role`, `fact_attrition`, `vw_hr_analytics`) + 12 queries (CTEs, window functions, Pareto) |
| **Excel** | `excel/Employee_Attrition_Executive_Workbook.xlsx` | 6-sheet workbook with live formulas (`COUNTIFS`, `SUMIFS`, `AVERAGEIFS`), conditional formatting, 4 native charts, PivotTable-ready `Clean_Data` |
| **Power BI / Tableau** | `bi/` ({len(bi_paths)} files) | Star-schema CSV exports, `powerbi_dax_measures.dax`, `tableau_blueprint.md`, pre-computed survival curves |
"""
    REPORT_PATH.write_text(report, encoding="utf-8")


def main() -> None:
    ensure_directories()
    print("[1/5] Loading, validating, and enriching Kaggle IBM HR dataset...", flush=True)
    raw_path = ensure_dataset()
    raw_df = load_raw_data(raw_path)
    dq = validate_data_quality(raw_df)
    clean_df = clean_data(raw_df, save_processed=True)
    print(f"      {dq['n_rows']} rows x {dq['n_columns']} cols | Attrition = {dq['attrition_rate']*100:.2f}%", flush=True)

    print("[2/5] Running Python statistical EDA, survival curves & generating 6 charts...", flush=True)
    stats_summary = run_statistical_eda(clean_df)
    sig_num = sum(1 for r in stats_summary["numeric_tests"] if r["Significant_FDR_05"])
    sig_cat = sum(1 for r in stats_summary["categorical_tests"] if r["Significant_FDR_05"])
    print(f"      Significant drivers (FDR < 0.05): {sig_num} numeric/ordinal, {sig_cat} categorical", flush=True)

    print("[3/5] Building SQLite star-schema warehouse & running 12 SQL queries...", flush=True)
    build_sqlite_warehouse(clean_df)
    sql_results = run_all_sql_queries()
    print(f"      Database: {DB_PATH.name} | Exported {len(sql_results)} SQL result CSVs to {SQL_RESULTS_DIR}", flush=True)

    print("[4/5] Building executive Excel workbook with live formulas & native charts...", flush=True)
    build_excel_workbook(clean_df, sql_results)
    print(f"      Workbook saved: {EXCEL_WORKBOOK_PATH}", flush=True)

    print("[5/5] Exporting Power BI / Tableau star schema, DAX & blueprint...", flush=True)
    bi_paths = export_bi_package(clean_df)
    kpi = sql_results["01_executive_kpis"].iloc[0].to_dict()
    ANALYTICS_SUMMARY_PATH.write_text(
        json.dumps(
            {
                "data_quality": dq,
                "kpis": kpi,
                "active_risk_tier_counts": stats_summary["active_risk_tier_counts"],
                "risk_tier_validation": stats_summary["risk_tier_validation"],
                "sql_queries_executed": list(sql_results.keys()),
                "bi_assets": list(bi_paths.values()),
                "figures": stats_summary["figures"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    _write_markdown_report(dq, stats_summary, sql_results, bi_paths)
    print(f"Done! Report written to {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
