"""Build SQLite star-schema warehouse and execute showcase SQL analytics queries."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

import pandas as pd

from .config import (
    DB_PATH,
    SQL_RESULTS_DIR,
    SQL_SCRIPT_PATH,
    ensure_directories,
)


def _snake_case(col: str) -> str:
    s1 = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", col)
    s2 = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s1).lower()
    return re.sub(r"_+", "_", s2)


def build_sqlite_warehouse(df: pd.DataFrame) -> None:
    """Populate SQLite star schema: dim_employees, dim_department_role, fact_attrition + view."""
    ensure_directories()
    if DB_PATH.exists():
        DB_PATH.unlink()

    work = df.copy()
    work.columns = [_snake_case(c) for c in work.columns]

    # Dimension: Department & JobRole
    dim_dept_role = (
        work[["department", "job_role"]]
        .drop_duplicates()
        .sort_values(["department", "job_role"])
        .reset_index(drop=True)
    )
    dim_dept_role.insert(0, "role_key", range(1, len(dim_dept_role) + 1))

    work = work.merge(dim_dept_role, on=["department", "job_role"], how="left")

    # Dimension: Employee attributes
    dim_emp_cols = [
        "employee_number", "age", "age_group", "gender", "marital_status",
        "education", "education_label", "education_field", "distance_from_home",
        "commute_band", "num_companies_worked", "total_working_years",
    ]
    dim_employees = work[dim_emp_cols].copy()

    # Fact table: HR status, compensation, survey ratings, tenure, attrition & risk score
    fact_cols = [
        "employee_number", "role_key", "attrition", "attrition_flag",
        "business_travel", "over_time", "job_level", "monthly_income",
        "annual_salary", "daily_rate", "hourly_rate", "monthly_rate",
        "percent_salary_hike", "stock_option_level", "stock_option_label",
        "role_median_income", "pay_gap_vs_role_median_pct", "income_band",
        "environment_satisfaction", "environment_satisfaction_label",
        "job_involvement", "job_satisfaction", "job_satisfaction_label",
        "performance_rating", "performance_rating_label",
        "relationship_satisfaction", "work_life_balance", "work_life_balance_label",
        "engagement_score", "training_times_last_year",
        "years_at_company", "tenure_band", "years_in_current_role",
        "years_since_last_promotion", "promotion_gap_band", "years_with_curr_manager",
        "est_replacement_cost", "risk_score_rule_based", "risk_tier",
        "top_risk_drivers", "recommended_action",
    ]
    fact_attrition = work[fact_cols].rename(columns={"over_time": "overtime"}).copy()

    with sqlite3.connect(DB_PATH) as conn:
        dim_employees.to_sql("dim_employees", conn, index=False, if_exists="replace")
        dim_dept_role.to_sql("dim_department_role", conn, index=False, if_exists="replace")
        fact_attrition.to_sql("fact_attrition", conn, index=False, if_exists="replace")

        conn.execute("CREATE INDEX idx_fact_emp ON fact_attrition(employee_number);")
        conn.execute("CREATE INDEX idx_fact_role ON fact_attrition(role_key);")
        conn.execute("CREATE INDEX idx_fact_attr ON fact_attrition(attrition_flag);")

        conn.execute(
            """
            CREATE VIEW vw_hr_analytics AS
            SELECT
                e.employee_number,
                e.age,
                e.age_group,
                e.gender,
                e.marital_status,
                e.education,
                e.education_label,
                e.education_field,
                e.distance_from_home,
                e.commute_band,
                e.num_companies_worked,
                e.total_working_years,
                r.department,
                r.job_role,
                f.attrition,
                f.attrition_flag,
                f.business_travel,
                f.overtime,
                f.job_level,
                f.monthly_income,
                f.annual_salary,
                f.percent_salary_hike,
                f.stock_option_level,
                f.stock_option_label,
                f.role_median_income,
                f.pay_gap_vs_role_median_pct,
                f.income_band,
                f.environment_satisfaction,
                f.job_involvement,
                f.job_satisfaction,
                f.job_satisfaction_label,
                f.performance_rating,
                f.relationship_satisfaction,
                f.work_life_balance,
                f.work_life_balance_label,
                f.engagement_score,
                f.training_times_last_year,
                f.years_at_company,
                f.tenure_band,
                f.years_in_current_role,
                f.years_since_last_promotion,
                f.promotion_gap_band,
                f.years_with_curr_manager,
                f.est_replacement_cost,
                f.risk_score_rule_based,
                f.risk_tier,
                f.top_risk_drivers,
                f.recommended_action
            FROM fact_attrition f
            JOIN dim_employees e ON f.employee_number = e.employee_number
            JOIN dim_department_role r ON f.role_key = r.role_key;
            """
        )
        conn.commit()


def parse_named_queries(sql_text: str) -> dict[str, str]:
    """Parse ``-- @query: <name>`` blocks from a SQL file."""
    blocks = re.split(r"--\s*@query:\s*", sql_text)
    queries: dict[str, str] = {}
    for block in blocks[1:]:
        lines = block.strip().splitlines()
        name = lines[0].strip()
        sql_body = "\n".join(lines[1:]).strip()
        queries[name] = sql_body
    return queries


def run_all_sql_queries() -> dict[str, pd.DataFrame]:
    """Execute all showcase SQL queries against SQLite and export CSV outputs."""
    ensure_directories()
    sql_text = SQL_SCRIPT_PATH.read_text(encoding="utf-8")
    queries = parse_named_queries(sql_text)
    results: dict[str, pd.DataFrame] = {}

    with sqlite3.connect(DB_PATH) as conn:
        for name, query in queries.items():
            res_df = pd.read_sql_query(query, conn)
            results[name] = res_df
            res_df.to_csv(SQL_RESULTS_DIR / f"{name}.csv", index=False)

    return results


def execute_custom_sql(query: str) -> pd.DataFrame:
    """Safely run a read-only SELECT/WITH query against the SQLite warehouse."""
    cleaned = query.strip().lstrip(";")
    first_word = cleaned.split()[0].upper() if cleaned.split() else ""
    if first_word not in {"SELECT", "WITH", "PRAGMA"}:
        raise ValueError("Only read-only SELECT / WITH queries are permitted in the SQL Explorer.")
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(cleaned, conn)
