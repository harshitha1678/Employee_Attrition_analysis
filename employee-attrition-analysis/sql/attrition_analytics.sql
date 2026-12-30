-- =====================================================================
-- Employee Attrition Analytics — SQLite Star Schema & Showcase Queries
-- Dataset: Kaggle IBM HR Analytics Employee Attrition & Performance
-- Tables:  dim_employees, dim_department_role, fact_attrition
-- View:    vw_hr_analytics (joined flat analytical view)
-- =====================================================================

-- @query: 01_executive_kpis
-- Executive workforce KPI summary
SELECT
    COUNT(*) AS total_employees,
    SUM(CASE WHEN attrition_flag = 0 THEN 1 ELSE 0 END) AS active_employees,
    SUM(attrition_flag) AS total_leavers,
    ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct,
    ROUND(AVG(monthly_income), 2) AS avg_monthly_income,
    ROUND(AVG(years_at_company), 2) AS avg_tenure_years,
    ROUND(AVG(engagement_score), 2) AS avg_engagement_score,
    ROUND(SUM(CASE WHEN attrition_flag = 1 THEN est_replacement_cost ELSE 0 END), 0) AS historical_replacement_cost_usd
FROM vw_hr_analytics;

-- @query: 02_department_summary
-- Department-level attrition, overtime, engagement, and replacement cost
SELECT
    department,
    COUNT(*) AS headcount,
    SUM(attrition_flag) AS leavers,
    ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct,
    ROUND(100.0 * AVG(CASE WHEN overtime = 'Yes' THEN 1.0 ELSE 0.0 END), 1) AS overtime_share_pct,
    ROUND(AVG(monthly_income), 0) AS avg_monthly_income,
    ROUND(AVG(engagement_score), 2) AS avg_engagement,
    ROUND(SUM(CASE WHEN attrition_flag = 1 THEN est_replacement_cost ELSE 0 END), 0) AS total_replacement_cost_usd
FROM vw_hr_analytics
GROUP BY department
ORDER BY attrition_rate_pct DESC;

-- @query: 03_job_role_ranking
-- Job role ranking with window functions (RANK and % share of company attrition)
WITH role_stats AS (
    SELECT
        department,
        job_role,
        COUNT(*) AS headcount,
        SUM(attrition_flag) AS leavers,
        ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct,
        ROUND(AVG(monthly_income), 0) AS avg_monthly_income,
        ROUND(SUM(CASE WHEN attrition_flag = 1 THEN est_replacement_cost ELSE 0 END), 0) AS replacement_cost_usd
    FROM vw_hr_analytics
    GROUP BY department, job_role
)
SELECT
    RANK() OVER (ORDER BY attrition_rate_pct DESC) AS risk_rank,
    department,
    job_role,
    headcount,
    leavers,
    attrition_rate_pct,
    ROUND(100.0 * leavers / SUM(leavers) OVER (), 2) AS share_of_all_leavers_pct,
    avg_monthly_income,
    replacement_cost_usd
FROM role_stats
ORDER BY risk_rank;

-- @query: 04_overtime_travel_matrix
-- OverTime x BusinessTravel attrition risk matrix
SELECT
    business_travel,
    overtime,
    COUNT(*) AS headcount,
    SUM(attrition_flag) AS leavers,
    ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct,
    ROUND(AVG(work_life_balance), 2) AS avg_wlb,
    ROUND(AVG(job_satisfaction), 2) AS avg_job_sat
FROM vw_hr_analytics
GROUP BY business_travel, overtime
ORDER BY attrition_rate_pct DESC;

-- @query: 05_income_quartile_analysis
-- Income quartile segmentation using NTILE(4) window function
WITH income_quartiles AS (
    SELECT
        *,
        NTILE(4) OVER (ORDER BY monthly_income) AS income_quartile
    FROM vw_hr_analytics
)
SELECT
    income_quartile,
    CASE income_quartile
        WHEN 1 THEN 'Q1 - Lowest 25%'
        WHEN 2 THEN 'Q2 - Lower-Mid 25%'
        WHEN 3 THEN 'Q3 - Upper-Mid 25%'
        WHEN 4 THEN 'Q4 - Highest 25%'
    END AS quartile_label,
    COUNT(*) AS headcount,
    MIN(monthly_income) AS min_income,
    MAX(monthly_income) AS max_income,
    SUM(attrition_flag) AS leavers,
    ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct
FROM income_quartiles
GROUP BY income_quartile
ORDER BY income_quartile;

-- @query: 06_tenure_cohort_retention
-- Attrition and retention profile by tenure band
SELECT
    tenure_band,
    COUNT(*) AS headcount,
    SUM(attrition_flag) AS leavers,
    ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct,
    ROUND(100.0 * (1.0 - AVG(attrition_flag)), 2) AS retention_rate_pct,
    ROUND(AVG(years_since_last_promotion), 2) AS avg_yrs_since_promo,
    ROUND(AVG(monthly_income), 0) AS avg_monthly_income
FROM vw_hr_analytics
GROUP BY tenure_band
ORDER BY
    CASE tenure_band
        WHEN '0-1 yrs' THEN 1
        WHEN '2-3 yrs' THEN 2
        WHEN '4-6 yrs' THEN 3
        WHEN '7-10 yrs' THEN 4
        ELSE 5
    END;

-- @query: 07_pay_equity_vs_role_median
-- Employees paid below vs above their JobRole median income
SELECT
    CASE
        WHEN pay_gap_vs_role_median_pct < -20 THEN '1. Severely Below (<-20%)'
        WHEN pay_gap_vs_role_median_pct < -5  THEN '2. Moderately Below (-20% to -5%)'
        WHEN pay_gap_vs_role_median_pct <= 5  THEN '3. Near Median (-5% to +5%)'
        WHEN pay_gap_vs_role_median_pct <= 20 THEN '4. Moderately Above (+5% to +20%)'
        ELSE '5. Well Above (>+20%)'
    END AS pay_position,
    COUNT(*) AS headcount,
    SUM(attrition_flag) AS leavers,
    ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct,
    ROUND(AVG(monthly_income), 0) AS avg_monthly_income
FROM vw_hr_analytics
GROUP BY pay_position
ORDER BY pay_position;

-- @query: 08_satisfaction_wlb_impact
-- Impact of JobSatisfaction and WorkLifeBalance on attrition
SELECT
    job_satisfaction_label,
    work_life_balance_label,
    COUNT(*) AS headcount,
    SUM(attrition_flag) AS leavers,
    ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct
FROM vw_hr_analytics
GROUP BY job_satisfaction_label, work_life_balance_label
ORDER BY attrition_rate_pct DESC;

-- @query: 09_gender_parity_audit
-- Gender compensation and attrition parity by department
SELECT
    department,
    gender,
    COUNT(*) AS headcount,
    ROUND(AVG(monthly_income), 0) AS avg_monthly_income,
    ROUND(AVG(job_level), 2) AS avg_job_level,
    ROUND(AVG(percent_salary_hike), 2) AS avg_salary_hike_pct,
    ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct
FROM vw_hr_analytics
GROUP BY department, gender
ORDER BY department, gender;

-- @query: 10_high_risk_segments
-- Multi-factor high-risk pockets (minimum 25 employees)
WITH baseline AS (
    SELECT AVG(attrition_flag) AS base_rate FROM vw_hr_analytics
)
SELECT
    overtime,
    marital_status,
    income_band,
    COUNT(*) AS headcount,
    SUM(attrition_flag) AS leavers,
    ROUND(100.0 * AVG(attrition_flag), 2) AS attrition_rate_pct,
    ROUND(AVG(attrition_flag) / (SELECT base_rate FROM baseline), 2) AS lift_vs_baseline
FROM vw_hr_analytics
GROUP BY overtime, marital_status, income_band
HAVING COUNT(*) >= 25
ORDER BY attrition_rate_pct DESC
LIMIT 12;

-- @query: 11_active_high_risk_priority
-- Top 30 active employees ranked by transparent rule-based Risk Score
SELECT
    employee_number,
    department,
    job_role,
    age,
    monthly_income,
    overtime,
    years_at_company,
    stock_option_level,
    risk_score_rule_based,
    risk_tier,
    ROUND(est_replacement_cost, 0) AS est_replacement_cost_usd,
    top_risk_drivers,
    recommended_action
FROM vw_hr_analytics
WHERE attrition_flag = 0
ORDER BY risk_score_rule_based DESC, est_replacement_cost DESC
LIMIT 30;

-- @query: 12_cost_pareto_by_role
-- Pareto cumulative share of historical replacement cost by job role
WITH role_costs AS (
    SELECT
        job_role,
        SUM(attrition_flag) AS leavers,
        ROUND(SUM(CASE WHEN attrition_flag = 1 THEN est_replacement_cost ELSE 0 END), 0) AS replacement_cost_usd
    FROM vw_hr_analytics
    GROUP BY job_role
)
SELECT
    job_role,
    leavers,
    replacement_cost_usd,
    ROUND(100.0 * replacement_cost_usd / SUM(replacement_cost_usd) OVER (), 2) AS pct_of_total_cost,
    ROUND(
        100.0 * SUM(replacement_cost_usd) OVER (
            ORDER BY replacement_cost_usd DESC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) / SUM(replacement_cost_usd) OVER (),
        2
    ) AS cumulative_cost_pct
FROM role_costs
ORDER BY replacement_cost_usd DESC;
