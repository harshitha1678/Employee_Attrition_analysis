"""Export Power BI & Tableau Star Schema datasets, DAX measures, and layout blueprint."""

from __future__ import annotations

import pandas as pd

from .config import BI_DIR, ensure_directories
from .eda_stats import kaplan_meier_curve


def export_bi_package(df: pd.DataFrame) -> dict[str, str]:
    """Generate Power BI & Tableau ready CSVs plus DAX and Tableau formula guides."""
    ensure_directories()
    paths: dict[str, str] = {}

    # Star Schema: Dim Department/Role
    dim_dept_role = (
        df[["Department", "JobRole"]]
        .drop_duplicates()
        .sort_values(["Department", "JobRole"])
        .reset_index(drop=True)
    )
    dim_dept_role.insert(0, "RoleKey", range(1, len(dim_dept_role) + 1))
    p = BI_DIR / "dim_department_role.csv"
    dim_dept_role.to_csv(p, index=False)
    paths["dim_department_role"] = str(p)

    # Star Schema: Dim Employees
    dim_emp = df[
        [
            "EmployeeNumber", "Age", "AgeGroup", "Gender", "MaritalStatus",
            "Education", "EducationLabel", "EducationField", "DistanceFromHome",
            "CommuteBand", "NumCompaniesWorked", "TotalWorkingYears",
        ]
    ].copy()
    p = BI_DIR / "dim_employees.csv"
    dim_emp.to_csv(p, index=False)
    paths["dim_employees"] = str(p)

    # Star Schema: Fact Attrition
    fact = df.merge(dim_dept_role, on=["Department", "JobRole"], how="left")[
        [
            "EmployeeNumber", "RoleKey", "Attrition", "AttritionFlag",
            "BusinessTravel", "OverTime", "JobLevel", "MonthlyIncome",
            "AnnualSalary", "RoleMedianIncome", "PayGapVsRoleMedianPct",
            "IncomeBand", "PercentSalaryHike", "StockOptionLevel",
            "StockOptionLabel", "EnvironmentSatisfaction", "EnvironmentSatisfactionLabel",
            "JobInvolvement", "JobSatisfaction", "JobSatisfactionLabel",
            "PerformanceRating", "PerformanceRatingLabel", "RelationshipSatisfaction",
            "WorkLifeBalance", "WorkLifeBalanceLabel", "EngagementScore",
            "TrainingTimesLastYear", "YearsAtCompany", "TenureBand",
            "YearsInCurrentRole", "YearsSinceLastPromotion", "PromotionGapBand",
            "YearsWithCurrManager", "EstReplacementCost", "RiskScore_RuleBased",
            "RiskTier", "TopRiskDrivers", "RecommendedAction",
        ]
    ].copy()
    p = BI_DIR / "fact_attrition.csv"
    fact.to_csv(p, index=False)
    paths["fact_attrition"] = str(p)

    # Pre-aggregated Survival Curve table for Tableau/Power BI line charts
    km_frames = []
    for dim_col in ["OverTime", "Department"]:
        for val in sorted(df[dim_col].unique()):
            sub = df[df[dim_col] == val]
            km = kaplan_meier_curve(sub["YearsAtCompany"].to_numpy(), sub["AttritionFlag"].to_numpy())
            km["Dimension"] = dim_col
            km["Group"] = str(val)
            km["GroupSize"] = len(sub)
            km_frames.append(km)
    km_all = pd.concat(km_frames, ignore_index=True)
    p = BI_DIR / "agg_survival_curves.csv"
    km_all.to_csv(p, index=False)
    paths["agg_survival_curves"] = str(p)

    # Power BI DAX Measures
    dax = """// =====================================================================
// Power BI DAX Measures — Employee Attrition Analytics (Star Schema)
// Relationships:
//   fact_attrition[EmployeeNumber] 1:* (1:1) dim_employees[EmployeeNumber]
//   fact_attrition[RoleKey]        *:1       dim_department_role[RoleKey]
// =====================================================================

Total Headcount =
COUNTROWS ( fact_attrition )

Active Employees =
CALCULATE ( [Total Headcount], fact_attrition[Attrition] = "No" )

Total Leavers =
SUM ( fact_attrition[AttritionFlag] )

Attrition Rate =
DIVIDE ( [Total Leavers], [Total Headcount], 0 )

Retention Rate =
1 - [Attrition Rate]

Avg Monthly Income =
AVERAGE ( fact_attrition[MonthlyIncome] )

Avg Tenure (Years) =
AVERAGE ( fact_attrition[YearsAtCompany] )

Avg Engagement Score =
AVERAGE ( fact_attrition[EngagementScore] )

OverTime Share % =
DIVIDE (
    CALCULATE ( [Total Headcount], fact_attrition[OverTime] = "Yes" ),
    [Total Headcount],
    0
)

OverTime Attrition Rate =
CALCULATE ( [Attrition Rate], fact_attrition[OverTime] = "Yes" )

No OverTime Attrition Rate =
CALCULATE ( [Attrition Rate], fact_attrition[OverTime] = "No" )

OverTime Risk Lift =
DIVIDE ( [OverTime Attrition Rate], [No OverTime Attrition Rate], 0 )

Historical Replacement Cost =
CALCULATE (
    SUM ( fact_attrition[EstReplacementCost] ),
    fact_attrition[Attrition] = "Yes"
)

Active High & Critical Risk Count =
CALCULATE (
    [Total Headcount],
    fact_attrition[Attrition] = "No",
    fact_attrition[RiskTier] IN { "High", "Critical" }
)

Active High-Risk Cost Exposure =
CALCULATE (
    SUM ( fact_attrition[EstReplacementCost] ),
    fact_attrition[Attrition] = "No",
    fact_attrition[RiskTier] IN { "High", "Critical" }
)

Avg Pay Gap vs Role Median % =
AVERAGE ( fact_attrition[PayGapVsRoleMedianPct] ) / 100
"""
    p = BI_DIR / "powerbi_dax_measures.dax"
    p.write_text(dax, encoding="utf-8")
    paths["powerbi_dax_measures"] = str(p)

    # Tableau Calculated Fields & Dashboard Blueprint
    tableau = """# Tableau & Power BI Dashboard Blueprint

## 1. Data Model (Star Schema)

Connect the three CSV files in `bi/` using the following relationships:

| Fact Table | Join Key | Dimension Table | Cardinality |
|---|---|---|---|
| `fact_attrition` | `EmployeeNumber` | `dim_employees` | Many-to-One (1:1) |
| `fact_attrition` | `RoleKey` | `dim_department_role` | Many-to-One (*:1) |

Optional standalone table: `agg_survival_curves.csv` (for Kaplan-Meier step-line retention curves).

---

## 2. Tableau Calculated Fields (Copy & Paste)

- **Total Headcount:** `COUNT([EmployeeNumber])`
- **Active Employees:** `SUM(IF [Attrition] = "No" THEN 1 ELSE 0 END)`
- **Total Leavers:** `SUM([AttritionFlag])`
- **Attrition Rate:** `SUM([AttritionFlag]) / COUNT([EmployeeNumber])` *(Format: Percentage 0.0%)*
- **Retention Rate:** `1 - [Attrition Rate]`
- **OverTime Attrition Rate:** `SUM(IF [OverTime] = "Yes" THEN [AttritionFlag] ELSE 0 END) / SUM(IF [OverTime] = "Yes" THEN 1 ELSE 0 END)`
- **Historical Replacement Cost:** `SUM(IF [Attrition] = "Yes" THEN [EstReplacementCost] ELSE 0 END)` *(Format: Currency $#,##0)*
- **Active High/Critical Risk:** `SUM(IF [Attrition] = "No" AND ([RiskTier] = "High" OR [RiskTier] = "Critical") THEN 1 ELSE 0 END)`
- **Attrition Color Flag:** `IF [Attrition Rate] > {FIXED : [Attrition Rate]} THEN "Above Avg" ELSE "Below Avg" END`

---

## 3. Recommended 3-Page Dashboard Layout

### Page 1 — Executive Overview
- **Top KPI Banner (5 cards):** Total Headcount | Active | Leavers | Attrition Rate % | Historical Replacement Cost ($)
- **Middle Left:** Horizontal Bar — Attrition Rate by `JobRole` (color by Above/Below Company Avg reference line)
- **Middle Right:** Highlight Heatmap — `BusinessTravel` × `OverTime` (label = Attrition Rate %)
- **Bottom Left:** Histogram/Density — `MonthlyIncome` split by `Attrition`
- **Bottom Right:** Bar — Attrition Rate by `TenureBand`
- **Global Filters (Sidebar/Top):** `Department`, `JobRole`, `OverTime`, `Gender`, `AgeGroup`

### Page 2 — Workforce Drivers & Retention Curves
- **Top Left:** Step-line chart from `agg_survival_curves.csv` (`time` on X, `survival` on Y, color by `Group`, filter by `Dimension`)
- **Top Right:** Matrix Heatmap — `JobSatisfactionLabel` × `WorkLifeBalanceLabel` (color = Attrition Rate %)
- **Bottom Left:** Box-and-Whisker — `MonthlyIncome` by `JobRole` split by `Attrition`
- **Bottom Right:** Gender Parity Audit Table (`Department` × `Gender`: Avg Income, JobLevel, Attrition Rate)

### Page 3 — Active Retention Action Queue (Rule-Based Scorecard)
- **Top KPIs:** Active Low / Moderate / High / Critical Counts + Total Active Exposure ($)
- **Visual:** Stacked Bar — Active Headcount by `Department` × `RiskTier`
- **Detail Table:** `EmployeeNumber`, `JobRole`, `MonthlyIncome`, `OverTime`, `RiskScore_RuleBased`, `RiskTier`, `EstReplacementCost`, `TopRiskDrivers`, `RecommendedAction`

---

## 4. Recommended Color Palette (Hex)

| Purpose | Color | Hex |
|---|---|---|
| Primary / Navy | Deep Navy | `#1E3A5F` |
| Secondary | Steel Blue | `#2E86AB` |
| Retained / Positive | Teal | `#2A9D8F` |
| Attrition / Risk | Coral Red | `#E63946` |
| Warning / Moderate | Amber | `#F4A261` |
| Critical Tier | Crimson | `#DC2626` |
| Low Tier | Green | `#16A34A` |
"""
    p = BI_DIR / "tableau_blueprint.md"
    p.write_text(tableau, encoding="utf-8")
    paths["tableau_blueprint"] = str(p)

    return paths
