# Employee Attrition Analysis — Data Analytics & BI Report

*Generated on 2026-12-30 12:16:52 using **Python, SQL (SQLite), Excel, and Power BI / Tableau** assets (**Zero Machine Learning**).*

---

## 1. Executive Summary

- **Dataset:** Kaggle IBM HR Analytics (`1,470` employees, `35` raw columns, `0` missing values, `0` duplicates)
- **Active Headcount:** **`1,233`** | **Total Leavers:** **`237`**
- **Overall Attrition Rate:** **`16.12%`**
- **Avg Monthly Income:** **`$6,503`** | **Avg Tenure:** **`7.01` yrs**
- **Historical Replacement Cost (1.5× salary):** **`$20,421,738`**
- **Active High/Critical Risk Employees (Rule-Based Scorecard):** **`136`**

---

## 2. Department Breakdown (SQL Output)

| Department | Headcount | Leavers | Attrition % | OverTime % | Avg Income | Replacement Cost |
|---|---:|---:|---:|---:|---:|---:|
| Sales | 446 | 92 | 20.6% | 28.7% | $6,959 | $9,784,404 |
| Human Resources | 63 | 12 | 19.1% | 27.0% | $6,655 | $802,602 |
| Research & Development | 961 | 133 | 13.8% | 28.2% | $6,281 | $9,834,732 |

---

## 3. Key Statistical Drivers (FDR-Adjusted Hypothesis Tests)

### Top Numeric & Ordinal Drivers (Mann-Whitney U & Effect Size)

| Feature | Mean (Stay) | Mean (Leave) | Rank-Biserial r | Cohen's d | FDR q-value |
|---|---:|---:|---:|---:|---:|
| `TotalWorkingYears` | 11.86 | 8.24 | -0.312 | -0.484 | 3.69e-13 |
| `MonthlyIncome` | 6832.74 | 4787.09 | -0.311 | -0.479 | 3.69e-13 |
| `YearsAtCompany` | 7.37 | 5.13 | -0.298 | -0.372 | 1.85e-12 |
| `JobLevel` | 2.15 | 1.64 | -0.283 | -0.493 | 1.85e-12 |
| `EngagementScore` | 2.77 | 2.53 | -0.283 | -0.531 | 1.27e-11 |
| `YearsInCurrentRole` | 4.48 | 2.90 | -0.280 | -0.462 | 1.85e-11 |

### Top Categorical Drivers (Chi-Square & Cramér's V)

| Feature | Cramér's V | Highest-Risk Group | Lowest-Risk Group | FDR q-value |
|---|---:|---|---|---:|
| `OverTime` | 0.244 | Yes (30.5%) | No (10.4%) | 9.79e-20 |
| `JobRole` | 0.242 | Sales Representative (39.8%) | Research Director (2.5%) | 1.10e-14 |
| `TenureBand` | 0.227 | 0-1 yrs (34.9%) | 11+ yrs (8.1%) | 9.21e-15 |
| `IncomeBand` | 0.209 | <$3k (28.6%) | $10k+ (8.9%) | 2.14e-13 |
| `AgeGroup` | 0.178 | 18-29 (27.9%) | 40-49 (9.7%) | 8.62e-10 |

### Top High-Risk Multi-Factor Segments (n ≥ 25)

| Segment | Headcount | Attrition Rate | Lift vs Baseline |
|---|---:|---:|---:|
| OverTime=Yes & IncomeBand=<$3k | 114 | 56.1% | 3.48× |
| JobRole=Laboratory Technician & OverTime=Yes | 62 | 50.0% | 3.10× |
| OverTime=Yes & MaritalStatus=Single | 131 | 49.6% | 3.08× |
| StockOptionLevel=0 & OverTime=Yes | 182 | 45.1% | 2.79× |
| BusinessTravel=Travel_Frequently & OverTime=Yes | 86 | 41.9% | 2.60× |
| Department=Sales & TenureBand=0-1 yrs | 61 | 39.3% | 2.44× |

---

## 4. Transparent Rule-Based Risk Scorecard (Zero ML)

Employees are scored 0–100 using additive, business-interpretable rules grounded in observed attrition drivers (overtime strain, low/below-median pay, early tenure, no stock options, frequent travel, low satisfaction/WLB, long commute, promotion gap).

| Risk Tier | Total Employees | Historical Leavers | Observed Attrition % | Active Employees |
|---|---:|---:|---:|---:|
| **Low** | 594 | 33 | 5.6% | 561 |
| **Moderate** | 608 | 72 | 11.8% | 536 |
| **High** | 230 | 103 | 44.8% | 127 |
| **Critical** | 38 | 29 | 76.3% | 9 |

---

## 5. Multi-Tool Deliverables

| Tool | Artifact Path | What It Contains |
|---|---|---|
| **Python** | `src/`, `reports/figures/*.png`, `app.py` | Data cleaning, hypothesis tests, Kaplan-Meier survival curves, 6 charts, interactive Streamlit analytics dashboard |
| **SQL (SQLite)** | `data/processed/hr_attrition.db`, `sql/attrition_analytics.sql`, `outputs/sql_results/*.csv` | Star schema (`dim_employees`, `dim_department_role`, `fact_attrition`, `vw_hr_analytics`) + 12 queries (CTEs, window functions, Pareto) |
| **Excel** | `excel/Employee_Attrition_Executive_Workbook.xlsx` | 6-sheet workbook with live formulas (`COUNTIFS`, `SUMIFS`, `AVERAGEIFS`), conditional formatting, 4 native charts, PivotTable-ready `Clean_Data` |
| **Power BI / Tableau** | `bi/` (6 files) | Star-schema CSV exports, `powerbi_dax_measures.dax`, `tableau_blueprint.md`, pre-computed survival curves |
