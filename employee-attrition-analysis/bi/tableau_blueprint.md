# Tableau & Power BI Dashboard Blueprint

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
