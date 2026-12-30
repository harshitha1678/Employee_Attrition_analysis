"""Central configuration, paths, and domain constants (Pure Data Analytics & BI)."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"
EXCEL_DIR = PROJECT_ROOT / "excel"
BI_DIR = PROJECT_ROOT / "bi"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
SQL_RESULTS_DIR = OUTPUTS_DIR / "sql_results"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

RAW_DATA_PATH = DATA_RAW_DIR / "WA_Fn-UseC_-HR-Employee-Attrition.csv"
PROCESSED_DATA_PATH = DATA_PROCESSED_DIR / "hr_attrition_clean.csv"
DB_PATH = DATA_PROCESSED_DIR / "hr_attrition.db"
SQL_SCRIPT_PATH = SQL_DIR / "attrition_analytics.sql"
EXCEL_WORKBOOK_PATH = EXCEL_DIR / "Employee_Attrition_Executive_Workbook.xlsx"
STATS_RESULTS_PATH = OUTPUTS_DIR / "statistical_tests.json"
ANALYTICS_SUMMARY_PATH = OUTPUTS_DIR / "analytics_summary.json"
RISK_SCORECARD_PATH = OUTPUTS_DIR / "active_risk_scorecard.csv"
REPORT_PATH = REPORTS_DIR / "analysis_report.md"

KAGGLE_DATASET_SLUG = "pavansubhasht/ibm-hr-analytics-attrition-dataset"
KAGGLE_CSV_FILENAME = "WA_Fn-UseC_-HR-Employee-Attrition.csv"
MIRROR_URLS = [
    "https://raw.githubusercontent.com/yuvijen/Datasets/main/WA_Fn-UseC_-HR-Employee-Attrition.csv",
    "https://raw.githubusercontent.com/nelson-wu/employee-attrition-ml/master/WA_Fn-UseC_-HR-Employee-Attrition.csv",
]

TARGET_COL = "Attrition"
ID_COL = "EmployeeNumber"
CONSTANT_COLS = ["EmployeeCount", "Over18", "StandardHours"]

ORDINAL_COLS = [
    "Education",
    "EnvironmentSatisfaction",
    "JobInvolvement",
    "JobLevel",
    "JobSatisfaction",
    "PerformanceRating",
    "RelationshipSatisfaction",
    "StockOptionLevel",
    "WorkLifeBalance",
]

CATEGORICAL_COLS = [
    "BusinessTravel",
    "Department",
    "EducationField",
    "Gender",
    "JobRole",
    "MaritalStatus",
    "OverTime",
]

NUMERIC_BASE_COLS = [
    "Age",
    "DailyRate",
    "DistanceFromHome",
    "HourlyRate",
    "MonthlyIncome",
    "MonthlyRate",
    "NumCompaniesWorked",
    "PercentSalaryHike",
    "TotalWorkingYears",
    "TrainingTimesLastYear",
    "YearsAtCompany",
    "YearsInCurrentRole",
    "YearsSinceLastPromotion",
    "YearsWithCurrManager",
]

# Business analytics defaults (SHRM replacement cost benchmark)
DEFAULT_REPLACEMENT_COST_MULT = 1.5
DEFAULT_INTERVENTION_COST = 3500.0
DEFAULT_SAVE_PROBABILITY = 0.45

# Cohesive executive color palette
PALETTE = {
    "primary": "#1E3A5F",
    "secondary": "#2E86AB",
    "accent": "#E05A47",
    "stay": "#2A9D8F",
    "leave": "#E63946",
    "warning": "#F4A261",
    "neutral": "#6C757D",
    "bg_light": "#F8FAFC",
    "grid": "#E2E8F0",
    "dark": "#0F172A",
}

RISK_TIERS = [
    ("Critical", 70, 101, "#DC2626"),
    ("High", 50, 70, "#EA580C"),
    ("Moderate", 30, 50, "#D97706"),
    ("Low", 0, 30, "#16A34A"),
]

EDUCATION_MAP = {1: "Below College", 2: "College", 3: "Bachelor", 4: "Master", 5: "Doctor"}
SATISFACTION_MAP = {1: "1 - Low", 2: "2 - Medium", 3: "3 - High", 4: "4 - Very High"}
WLB_MAP = {1: "1 - Bad", 2: "2 - Good", 3: "3 - Better", 4: "4 - Best"}
PERF_MAP = {1: "Low", 2: "Good", 3: "Excellent", 4: "Outstanding"}
STOCK_MAP = {0: "None (0)", 1: "Tier 1", 2: "Tier 2", 3: "Tier 3"}


def ensure_directories() -> None:
    for directory in (
        DATA_RAW_DIR,
        DATA_PROCESSED_DIR,
        SQL_DIR,
        EXCEL_DIR,
        BI_DIR,
        OUTPUTS_DIR,
        SQL_RESULTS_DIR,
        REPORTS_DIR,
        FIGURES_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
