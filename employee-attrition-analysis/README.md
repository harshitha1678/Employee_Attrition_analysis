# Advanced Employee Attrition Analysis (Data Analytics & BI — Zero ML)

An end-to-end **Data Analytics & Business Intelligence** portfolio project analyzing the **Kaggle IBM HR Analytics Employee Attrition & Performance** dataset (`1,470` employees × `35` columns) using **only Python, SQL (SQLite), Excel, and Power BI / Tableau** — with **zero Machine Learning**.

---

## Project Architecture

```text
employee-attrition-analysis/
├── data/
│   ├── raw/WA_Fn-UseC_-HR-Employee-Attrition.csv      # Raw Kaggle dataset
│   └── processed/
│       ├── hr_attrition_clean.csv                     # Cleaned & enriched analytics table
│       └── hr_attrition.db                            # SQLite star-schema warehouse
├── sql/
│   └── attrition_analytics.sql                        # 12 showcase SQL queries (CTEs, windows, Pareto)
├── excel/
│   └── Employee_Attrition_Executive_Workbook.xlsx     # 6-sheet Excel workbook (live formulas & charts)
├── bi/
│   ├── dim_employees.csv                              # Star-schema dimension (Employee)
│   ├── dim_department_role.csv                        # Star-schema dimension (Department/Role)
│   ├── fact_attrition.csv                             # Star-schema fact table
│   ├── agg_survival_curves.csv                        # Kaplan-Meier retention curves for BI
│   ├── powerbi_dax_measures.dax                       # Copy-paste DAX measure library
│   └── tableau_blueprint.md                           # Tableau calculated fields & 3-page layout guide
├── outputs/
│   ├── sql_results/                                   # CSV exports for all 12 SQL queries
│   ├── active_risk_scorecard.csv                      # Active employees scored 0-100 (rule-based)
│   ├── statistical_tests.json                         # FDR-adjusted hypothesis tests, VIF & segments
│   └── analytics_summary.json                         # Consolidated KPI metadata
├── reports/
│   ├── analysis_report.md                             # Executive Markdown report
│   └── figures/                                       # 6 publication-quality PNG charts
├── src/
│   ├── config.py                                      # Paths, palette & label mappings
│   ├── data_loader.py                                 # Kaggle download, validation & rule-based scoring
│   ├── eda_stats.py                                   # Hypothesis tests, survival curves & PNG charts
│   ├── sql_analytics.py                               # SQLite warehouse builder & query runner
│   ├── excel_builder.py                               # openpyxl workbook builder (live formulas + charts)
│   └── bi_export.py                                   # Power BI / Tableau star-schema exporter
├── app.py                                             # Interactive Streamlit BI dashboard + live SQL Explorer
├── run_pipeline.py                                    # One-command pipeline runner
└── requirements.txt
```

---

## Key Findings (Kaggle IBM HR Dataset)

| Metric | Value |
|---|---|
| Total Employees / Active / Leavers | **1,470** / **1,233** / **237** |
| Overall Attrition Rate | **16.12%** |
| Historical Replacement Cost (1.5× salary) | **$20,421,738** |
| OverTime Attrition Lift | **30.5%** (Yes) vs. **10.4%** (No) — **2.9× higher** |
| Highest-Risk Role | **Sales Representative** (**39.8%**) vs. Research Director (**2.5%**) |
| Highest-Cost Role | **Sales Executive** (**$7.68M**, ~38% of total loss) |
| Highest-Risk Segment (n ≥ 25) | **OverTime=Yes & Income <$3k** — **56.1%** (**3.48×** baseline) |
| Early-Tenure Vulnerability | **0–1 yrs: 34.9%** vs. **11+ yrs: 8.1%** |

### Rule-Based Attrition Risk Scorecard Validation (No ML)

| Risk Tier | Total Staff | Leavers | Observed Attrition % | Active Employees |
|---|---:|---:|---:|---:|
| **Low (0–29 pts)** | 594 | 33 | **5.6%** | 561 |
| **Moderate (30–49 pts)** | 608 | 72 | **11.8%** | 536 |
| **High (50–69 pts)** | 230 | 103 | **44.8%** | 127 |
| **Critical (70–100 pts)** | 38 | 29 | **76.3%** | 9 |

---

## How to Run

```bash
# 1. Install dependencies (pure analytics stack — no ML libraries required)
pip install -r requirements.txt

# 2. Run the full end-to-end analytics pipeline
#    (cleans data, runs stats, generates 6 PNG charts, builds SQLite DB + 12 SQL outputs,
#     creates live-formula Excel workbook, and exports Power BI / Tableau assets)
python run_pipeline.py

# 3. Launch the interactive Streamlit BI dashboard (includes a live SQL Explorer!)
streamlit run app.py
```

### Re-downloading Directly from Kaggle (Optional)
If you have a Kaggle account and `kaggle.json` API token configured:
```bash
kaggle datasets download -d pavansubhasht/ibm-hr-analytics-attrition-dataset -p data/raw --unzip
```
Otherwise, `src/data_loader.py` automatically falls back to a public mirror of the exact CSV.

---

## How to Use the Multi-Tool Deliverables

- **SQL:** Open `data/processed/hr_attrition.db` in DB Browser for SQLite, DBeaver, or VS Code SQLite Viewer, and run queries from `sql/attrition_analytics.sql` (or use the built-in **SQL Explorer** tab inside `app.py`).
- **Excel:** Open `excel/Employee_Attrition_Executive_Workbook.xlsx`. Every KPI card and summary table uses live formulas (`COUNTIF`, `COUNTIFS`, `AVERAGEIF`, `SUMIFS`) connected to the PivotTable-ready `Clean_Data` table.
- **Power BI:** Import `bi/dim_employees.csv`, `bi/dim_department_role.csv`, and `bi/fact_attrition.csv`, relate on `EmployeeNumber` and `RoleKey`, then paste measures from `bi/powerbi_dax_measures.dax`.
- **Tableau:** Follow `bi/tableau_blueprint.md` for copy-paste calculated fields, star-schema joins, and the 3-page executive dashboard layout.
