"""Dataset loading, validation, cleaning, and rule-based analytics enrichment (no ML)."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

from .config import (
    CONSTANT_COLS,
    DATA_RAW_DIR,
    DEFAULT_REPLACEMENT_COST_MULT,
    EDUCATION_MAP,
    ID_COL,
    KAGGLE_CSV_FILENAME,
    KAGGLE_DATASET_SLUG,
    MIRROR_URLS,
    PERF_MAP,
    PROCESSED_DATA_PATH,
    RAW_DATA_PATH,
    SATISFACTION_MAP,
    STOCK_MAP,
    TARGET_COL,
    WLB_MAP,
    ensure_directories,
)

EXPECTED_COLUMNS = {
    "Age", "Attrition", "BusinessTravel", "DailyRate", "Department",
    "DistanceFromHome", "Education", "EducationField", "EmployeeCount",
    "EmployeeNumber", "EnvironmentSatisfaction", "Gender", "HourlyRate",
    "JobInvolvement", "JobLevel", "JobRole", "JobSatisfaction",
    "MaritalStatus", "MonthlyIncome", "MonthlyRate", "NumCompaniesWorked",
    "Over18", "OverTime", "PercentSalaryHike", "PerformanceRating",
    "RelationshipSatisfaction", "StandardHours", "StockOptionLevel",
    "TotalWorkingYears", "TrainingTimesLastYear", "WorkLifeBalance",
    "YearsAtCompany", "YearsInCurrentRole", "YearsSinceLastPromotion",
    "YearsWithCurrManager",
}


def _download_via_kaggle_cli(target_path: Path) -> bool:
    kaggle_bin = shutil.which("kaggle")
    kaggle_json = Path.home() / ".kaggle" / "kaggle.json"
    if not kaggle_bin or not kaggle_json.exists():
        return False
    cmd = [
        kaggle_bin, "datasets", "download", "-d", KAGGLE_DATASET_SLUG,
        "-p", str(DATA_RAW_DIR), "--unzip",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return result.returncode == 0 and target_path.exists()


def _download_via_mirror(target_path: Path) -> bool:
    for url in MIRROR_URLS:
        try:
            urllib.request.urlretrieve(url, target_path)
            if target_path.exists() and target_path.stat().st_size > 100_000:
                return True
        except Exception:
            continue
    return False


def ensure_dataset(force_download: bool = False) -> Path:
    ensure_directories()
    if RAW_DATA_PATH.exists() and not force_download:
        return RAW_DATA_PATH
    if _download_via_kaggle_cli(RAW_DATA_PATH):
        return RAW_DATA_PATH
    if _download_via_mirror(RAW_DATA_PATH):
        return RAW_DATA_PATH
    raise FileNotFoundError(
        f"Could not locate {KAGGLE_CSV_FILENAME}. Download from "
        f"https://www.kaggle.com/datasets/{KAGGLE_DATASET_SLUG} to {RAW_DATA_PATH}."
    )


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_raw_data(path: Path | None = None) -> pd.DataFrame:
    csv_path = path or ensure_dataset()
    df = pd.read_csv(csv_path)
    missing_cols = EXPECTED_COLUMNS - set(df.columns)
    if missing_cols:
        raise ValueError(f"Dataset missing expected columns: {sorted(missing_cols)}")
    return df


def validate_data_quality(df: pd.DataFrame) -> dict[str, Any]:
    constant_found = [c for c in df.columns if df[c].nunique(dropna=False) <= 1]
    numeric_cols = df.select_dtypes(include="number").columns.tolist()

    outlier_counts: dict[str, int] = {}
    for col in numeric_cols:
        if col in constant_found or col == ID_COL:
            continue
        q1, q3 = df[col].quantile([0.25, 0.75])
        iqr = q3 - q1
        if iqr == 0:
            continue
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        cnt = int(((df[col] < lower) | (df[col] > upper)).sum())
        if cnt > 0:
            outlier_counts[col] = cnt

    inconsistency_checks = {
        "years_at_company_gt_total_working": int((df["YearsAtCompany"] > df["TotalWorkingYears"]).sum()),
        "years_in_role_gt_years_at_company": int((df["YearsInCurrentRole"] > df["YearsAtCompany"]).sum()),
        "years_with_mgr_gt_years_at_company": int((df["YearsWithCurrManager"] > df["YearsAtCompany"]).sum()),
        "years_since_promo_gt_years_at_company": int((df["YearsSinceLastPromotion"] > df["YearsAtCompany"]).sum()),
    }

    target_counts = df[TARGET_COL].value_counts().to_dict()
    return {
        "n_rows": int(len(df)),
        "n_columns": int(df.shape[1]),
        "missing_values_total": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "duplicate_employee_ids": int(df[ID_COL].duplicated().sum()),
        "constant_columns": constant_found,
        "target_distribution": {k: int(v) for k, v in target_counts.items()},
        "attrition_rate": round(float((df[TARGET_COL] == "Yes").mean()), 4),
        "iqr_outlier_counts": outlier_counts,
        "logical_inconsistencies": inconsistency_checks,
        "sha256": compute_sha256(RAW_DATA_PATH) if RAW_DATA_PATH.exists() else None,
    }


def _compute_rule_based_risk_score(row: pd.Series) -> tuple[int, str, str]:
    """Transparent, non-ML rule-based HR Attrition Risk Scorecard (0-100 points)."""
    score = 0
    drivers: list[str] = []
    actions: list[str] = []

    if row["OverTime"] == "Yes":
        score += 22
        drivers.append("Overtime strain")
        actions.append("Rebalance workload / cap overtime")
    if row["JobLevel"] == 1 or row["MonthlyIncome"] < 3000:
        score += 14
        drivers.append("Entry/low pay band")
        actions.append("Market compensation review")
    elif row["PayGapVsRoleMedianPct"] < -15:
        score += 10
        drivers.append("Below role median pay")
        actions.append("Equity adjustment vs role peers")
    if row["YearsAtCompany"] <= 2:
        score += 12
        drivers.append("Early tenure (0-2 yrs)")
        actions.append("Onboarding mentor & 90-day check-in")
    if row["StockOptionLevel"] == 0:
        score += 10
        drivers.append("No stock options")
        actions.append("Consider retention equity / spot bonus")
    if row["BusinessTravel"] == "Travel_Frequently":
        score += 10
        drivers.append("Frequent travel")
        actions.append("Reduce non-essential travel")
    if row["JobSatisfaction"] <= 2:
        score += 10
        drivers.append("Low job satisfaction")
        actions.append("Stay interview & role enrichment")
    if row["EnvironmentSatisfaction"] <= 2:
        score += 8
        drivers.append("Low environment sat.")
        actions.append("Team climate & manager coaching")
    if row["WorkLifeBalance"] <= 2:
        score += 8
        drivers.append("Poor work-life balance")
        actions.append("Offer hybrid/flexible schedule")
    if row["DistanceFromHome"] >= 15:
        score += 6
        drivers.append("Long commute (15+ mi)")
        actions.append("Remote days or commuter stipend")
    if row["YearsSinceLastPromotion"] >= 4:
        score += 6
        drivers.append("Promotion gap (4+ yrs)")
        actions.append("Career roadmap & milestone plan")

    capped = min(score, 100)
    if not drivers:
        drivers.append("Low structural risk")
        actions.append("Routine career development check-in")
    return capped, "; ".join(drivers[:3]), " | ".join(actions[:3])


def _assign_tier(score: int) -> str:
    if score >= 70:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 30:
        return "Moderate"
    return "Low"


def clean_data(df: pd.DataFrame, save_processed: bool = True) -> pd.DataFrame:
    ensure_directories()
    cleaned = df.copy().drop_duplicates().reset_index(drop=True)
    cleaned = cleaned.drop(columns=[c for c in CONSTANT_COLS if c in cleaned.columns])

    cleaned["AttritionFlag"] = (cleaned[TARGET_COL] == "Yes").astype(int)
    cleaned["AnnualSalary"] = cleaned["MonthlyIncome"] * 12
    cleaned["EstReplacementCost"] = (cleaned["AnnualSalary"] * DEFAULT_REPLACEMENT_COST_MULT).round(2)

    role_median = cleaned.groupby("JobRole")["MonthlyIncome"].transform("median")
    cleaned["RoleMedianIncome"] = role_median.round(2)
    cleaned["PayGapVsRoleMedianPct"] = (
        (cleaned["MonthlyIncome"] - role_median) / role_median * 100.0
    ).round(1)

    cleaned["AgeGroup"] = pd.cut(
        cleaned["Age"], bins=[17, 29, 39, 49, 65],
        labels=["18-29", "30-39", "40-49", "50-60"],
    ).astype(str)
    cleaned["TenureBand"] = pd.cut(
        cleaned["YearsAtCompany"], bins=[-1, 1, 3, 6, 10, 50],
        labels=["0-1 yrs", "2-3 yrs", "4-6 yrs", "7-10 yrs", "11+ yrs"],
    ).astype(str)
    cleaned["IncomeBand"] = pd.cut(
        cleaned["MonthlyIncome"], bins=[0, 3000, 6000, 10000, 25000],
        labels=["<$3k", "$3k-$6k", "$6k-$10k", "$10k+"],
    ).astype(str)
    cleaned["CommuteBand"] = pd.cut(
        cleaned["DistanceFromHome"], bins=[0, 5, 10, 20, 40],
        labels=["Near (1-5 mi)", "Medium (6-10 mi)", "Far (11-20 mi)", "Very Far (21+ mi)"],
    ).astype(str)
    cleaned["PromotionGapBand"] = pd.cut(
        cleaned["YearsSinceLastPromotion"], bins=[-1, 0, 2, 5, 20],
        labels=["0 yrs (Recent)", "1-2 yrs", "3-5 yrs", "6+ yrs"],
    ).astype(str)

    cleaned["EducationLabel"] = cleaned["Education"].map(EDUCATION_MAP)
    cleaned["JobSatisfactionLabel"] = cleaned["JobSatisfaction"].map(SATISFACTION_MAP)
    cleaned["EnvironmentSatisfactionLabel"] = cleaned["EnvironmentSatisfaction"].map(SATISFACTION_MAP)
    cleaned["WorkLifeBalanceLabel"] = cleaned["WorkLifeBalance"].map(WLB_MAP)
    cleaned["PerformanceRatingLabel"] = cleaned["PerformanceRating"].map(PERF_MAP)
    cleaned["StockOptionLabel"] = cleaned["StockOptionLevel"].map(STOCK_MAP)

    cleaned["EngagementScore"] = (
        (
            cleaned["JobInvolvement"]
            + cleaned["JobSatisfaction"]
            + cleaned["EnvironmentSatisfaction"]
            + cleaned["WorkLifeBalance"]
        ) / 4.0
    ).round(2)

    scores, drivers, actions = [], [], []
    for _, row in cleaned.iterrows():
        s, d, a = _compute_rule_based_risk_score(row)
        scores.append(s)
        drivers.append(d)
        actions.append(a)
    cleaned["RiskScore_RuleBased"] = scores
    cleaned["RiskTier"] = [_assign_tier(s) for s in scores]
    cleaned["TopRiskDrivers"] = drivers
    cleaned["RecommendedAction"] = actions

    if save_processed:
        cleaned.to_csv(PROCESSED_DATA_PATH, index=False)

    return cleaned
