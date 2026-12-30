"""Interactive Data Analytics & BI Dashboard — Employee Attrition (Zero ML)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import (
    ANALYTICS_SUMMARY_PATH,
    DB_PATH,
    DEFAULT_REPLACEMENT_COST_MULT,
    EXCEL_WORKBOOK_PATH,
    PALETTE,
    PROCESSED_DATA_PATH,
    RISK_SCORECARD_PATH,
    RISK_TIERS,
    SQL_RESULTS_DIR,
    SQL_SCRIPT_PATH,
    STATS_RESULTS_PATH,
)
from src.eda_stats import kaplan_meier_curve
from src.sql_analytics import execute_custom_sql, parse_named_queries

st.set_page_config(
    page_title="Employee Attrition Analytics & BI",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.3rem; padding-bottom: 2rem; }
    div[data-testid="stMetric"] {
        background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 12px 16px;
    }
    div[data-testid="stMetricLabel"] p { font-weight: 600; color: #334155; font-size: 0.82rem; }
    div[data-testid="stMetricValue"] { color: #0f172a; font-size: 1.5rem; }
    .subtitle { color: #475569; font-size: 0.92rem; margin-top: -0.45rem; margin-bottom: 0.8rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_data():
    df = pd.read_csv(PROCESSED_DATA_PATH)
    stats_data = json.loads(STATS_RESULTS_PATH.read_text(encoding="utf-8"))
    summary = json.loads(ANALYTICS_SUMMARY_PATH.read_text(encoding="utf-8"))
    scorecard = pd.read_csv(RISK_SCORECARD_PATH)
    queries = parse_named_queries(SQL_SCRIPT_PATH.read_text(encoding="utf-8"))
    return df, stats_data, summary, scorecard, queries


def main() -> None:
    if not PROCESSED_DATA_PATH.exists() or not DB_PATH.exists():
        st.error("Analytics artifacts are missing. Run `python run_pipeline.py` first.")
        st.code("python run_pipeline.py", language="bash")
        return

    df, stats_data, summary, scorecard, queries = load_data()

    # ---- Sidebar Filters ----
    with st.sidebar:
        st.title("📊 HR Attrition BI")
        st.caption("Python · SQL (SQLite) · Excel · Power BI / Tableau")
        st.divider()

        st.subheader("Workforce Filters")
        all_depts = sorted(df["Department"].unique())
        sel_depts = st.multiselect("Department", all_depts, default=all_depts)
        roles_avail = sorted(df[df["Department"].isin(sel_depts)]["JobRole"].unique()) if sel_depts else []
        sel_roles = st.multiselect("Job Role", roles_avail, default=roles_avail)
        sel_ot = st.multiselect("OverTime", ["Yes", "No"], default=["Yes", "No"])
        sel_gender = st.multiselect("Gender", sorted(df["Gender"].unique()), default=sorted(df["Gender"].unique()))
        age_min, age_max = int(df["Age"].min()), int(df["Age"].max())
        sel_age = st.slider("Age Range", age_min, age_max, (age_min, age_max))

        st.divider()
        repl_mult = st.slider("Replacement Cost (× Annual Salary)", 0.5, 3.0, float(DEFAULT_REPLACEMENT_COST_MULT), 0.1)

        if EXCEL_WORKBOOK_PATH.exists():
            st.divider()
            st.download_button(
                "📥 Download Excel Workbook (.xlsx)",
                data=EXCEL_WORKBOOK_PATH.read_bytes(),
                file_name=EXCEL_WORKBOOK_PATH.name,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

    mask = (
        df["Department"].isin(sel_depts)
        & df["JobRole"].isin(sel_roles)
        & df["OverTime"].isin(sel_ot)
        & df["Gender"].isin(sel_gender)
        & df["Age"].between(sel_age[0], sel_age[1])
    )
    df_f = df[mask].copy()
    df_f["DynamicReplCost"] = df_f["AnnualSalary"] * repl_mult

    st.title("Employee Attrition Analytics Dashboard")
    st.markdown(
        '<p class="subtitle">Pure Data Analytics & BI project (Zero ML) · Powered by Python, SQLite SQL, Excel formulas, and Power BI / Tableau star schema.</p>',
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "📈 Executive Overview",
            "🔬 Statistical Drivers & Survival",
            "💰 Compensation & Equity",
            "🗄️ SQL Explorer (Live SQLite)",
            "🚨 Rule-Based Risk Scorecard",
        ]
    )

    # ---- TAB 1: EXECUTIVE OVERVIEW ----
    with tab1:
        if df_f.empty:
            st.warning("No employees match the selected filters.")
        else:
            total = len(df_f)
            leavers = int(df_f["AttritionFlag"].sum())
            attr_pct = leavers / total * 100
            hist_cost = df_f[df_f["Attrition"] == "Yes"]["DynamicReplCost"].sum()
            avg_eng = df_f["EngagementScore"].mean()
            avg_ten = df_f["YearsAtCompany"].mean()

            c1, c2, c3, c4, c5, c6 = st.columns(6)
            c1.metric("Headcount", f"{total:,}")
            c2.metric("Active Staff", f"{total - leavers:,}")
            c3.metric("Attrition Rate", f"{attr_pct:.1f}%", f"{leavers} leavers", delta_color="inverse")
            c4.metric("Avg Tenure", f"{avg_ten:.1f} yrs")
            c5.metric("Avg Engagement", f"{avg_eng:.2f} / 4")
            c6.metric("Replacement Cost", f"${hist_cost/1e6:.2f}M")

            st.markdown("")
            a, b = st.columns(2)
            with a:
                role_agg = (
                    df_f.groupby("JobRole", as_index=False)
                    .agg(Rate=("AttritionFlag", "mean"), Count=("EmployeeNumber", "count"))
                    .sort_values("Rate", ascending=True)
                )
                role_agg["RatePct"] = role_agg["Rate"] * 100
                fig = px.bar(
                    role_agg, x="RatePct", y="JobRole", orientation="h",
                    text=role_agg.apply(lambda r: f"{r['RatePct']:.1f}% (n={int(r['Count'])})", axis=1),
                    color="RatePct", color_continuous_scale=["#2A9D8F", "#F4A261", "#E63946"],
                    title="Attrition Rate by Job Role",
                )
                fig.add_vline(x=attr_pct, line_dash="dash", line_color="#0F172A", annotation_text=f"Avg {attr_pct:.1f}%")
                fig.update_layout(coloraxis_showscale=False, xaxis_title="Attrition Rate (%)", yaxis_title="", height=410)
                st.plotly_chart(fig, use_container_width=True)

            with b:
                piv = df_f.pivot_table(index="BusinessTravel", columns="OverTime", values="AttritionFlag", aggfunc="mean") * 100
                fig = px.imshow(piv.round(1), text_auto=".1f", color_continuous_scale="YlOrRd", aspect="auto",
                                title="Attrition Rate (%) — Business Travel × OverTime", labels={"color": "Attrition %"})
                fig.update_layout(height=410)
                st.plotly_chart(fig, use_container_width=True)

            c, d = st.columns(2)
            with c:
                tb_order = ["0-1 yrs", "2-3 yrs", "4-6 yrs", "7-10 yrs", "11+ yrs"]
                tb = df_f.groupby("TenureBand", as_index=False).agg(Rate=("AttritionFlag", "mean"), Count=("EmployeeNumber", "count"))
                tb["TenureBand"] = pd.Categorical(tb["TenureBand"], categories=tb_order, ordered=True)
                tb = tb.sort_values("TenureBand")
                tb["RatePct"] = tb["Rate"] * 100
                fig = px.bar(
                    tb, x="TenureBand", y="RatePct",
                    text=tb.apply(lambda r: f"{r['RatePct']:.1f}%\n(n={int(r['Count'])})", axis=1),
                    color_discrete_sequence=[PALETTE["secondary"]],
                    title="Attrition Rate by Tenure Band",
                )
                fig.update_layout(xaxis_title="", yaxis_title="Attrition Rate (%)", height=340)
                st.plotly_chart(fig, use_container_width=True)

            with d:
                dim = st.selectbox(
                    "Explore Attrition by Factor",
                    ["JobSatisfactionLabel", "WorkLifeBalanceLabel", "EnvironmentSatisfactionLabel", "StockOptionLabel", "MaritalStatus", "CommuteBand"],
                )
                da = df_f.groupby(dim, as_index=False).agg(Rate=("AttritionFlag", "mean"), Count=("EmployeeNumber", "count"))
                da["RatePct"] = da["Rate"] * 100
                fig = px.bar(
                    da, x=dim, y="RatePct",
                    text=da.apply(lambda r: f"{r['RatePct']:.1f}%\n(n={int(r['Count'])})", axis=1),
                    color="RatePct", color_continuous_scale=["#2A9D8F", "#F4A261", "#E63946"],
                    title=f"Attrition Rate by {dim.replace('Label', '')}",
                )
                fig.update_layout(coloraxis_showscale=False, xaxis_title="", yaxis_title="Attrition Rate (%)", height=295)
                st.plotly_chart(fig, use_container_width=True)

    # ---- TAB 2: STATISTICAL DRIVERS & SURVIVAL ----
    with tab2:
        st.subheader("Kaplan-Meier Empirical Retention Curves")
        strat = st.selectbox("Stratify by:", ["OverTime", "Department", "MaritalStatus", "StockOptionLabel", "BusinessTravel", "JobLevel"])
        km_fig = go.Figure()
        colors = px.colors.qualitative.Set2
        for i, val in enumerate(sorted(df_f[strat].unique(), key=str)):
            sub = df_f[df_f[strat] == val]
            if len(sub) < 10:
                continue
            km = kaplan_meier_curve(sub["YearsAtCompany"].to_numpy(), sub["AttritionFlag"].to_numpy())
            km_fig.add_trace(
                go.Scatter(
                    x=km["time"], y=km["survival"] * 100, mode="lines",
                    line=dict(shape="hv", width=2.5, color=colors[i % len(colors)]),
                    name=f"{val} (n={len(sub)})",
                )
            )
        km_fig.update_layout(
            xaxis_title="Years at Company", yaxis_title="Retention Probability (%)",
            xaxis_range=[0, 25], yaxis_range=[20, 102], height=390, hovermode="x unified",
        )
        st.plotly_chart(km_fig, use_container_width=True)

        l, r = st.columns(2)
        with l:
            st.subheader("Numeric Hypothesis Tests (Mann-Whitney U, FDR)")
            num_df = pd.DataFrame(stats_data["numeric_tests"])
            top_n = num_df.head(12).sort_values("Rank_Biserial_r")
            fig = px.bar(
                top_n, x="Rank_Biserial_r", y="Feature", orientation="h",
                color=top_n["Rank_Biserial_r"].apply(lambda v: "Higher in Leavers" if v > 0 else "Lower in Leavers"),
                color_discrete_map={"Higher in Leavers": PALETTE["leave"], "Lower in Leavers": PALETTE["stay"]},
                title="Effect Sizes (Rank-Biserial r)",
            )
            fig.update_layout(height=380, legend_title="", yaxis_title="")
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(num_df[["Feature", "Mean_Stay", "Mean_Leave", "Cohens_d", "Rank_Biserial_r", "MWU_q_value_FDR", "Significant_FDR_05"]], use_container_width=True, hide_index=True)

        with r:
            st.subheader("Top High-Risk Segments (n ≥ 25)")
            seg_df = pd.DataFrame(stats_data["high_risk_segments"])
            t10 = seg_df.head(10).sort_values("AttritionRate")
            fig = px.bar(
                t10, x=t10["AttritionRate"] * 100, y="Segment", orientation="h",
                text=t10.apply(lambda row: f"{row['AttritionRate']*100:.1f}% ({row['LiftVsBaseline']:.1f}×)", axis=1),
                color_discrete_sequence=[PALETTE["accent"]],
                title="Segments with Highest Attrition Lift",
            )
            fig.update_layout(xaxis_title="Attrition Rate (%)", yaxis_title="", height=380)
            st.plotly_chart(fig, use_container_width=True)
            cat_df = pd.DataFrame(stats_data["categorical_tests"])
            st.markdown("**Categorical Chi-Square Tests (Cramér's V)**")
            st.dataframe(cat_df[["Feature", "Cramers_V", "Highest_Risk_Category", "Highest_Risk_Rate", "q_value_FDR", "Significant_FDR_05"]], use_container_width=True, hide_index=True)

    # ---- TAB 3: COMPENSATION & EQUITY ----
    with tab3:
        st.subheader("Compensation Distribution, Pay Gap & Gender Parity")
        role_order = df_f.groupby("JobRole")["MonthlyIncome"].median().sort_values().index.tolist()
        fig = px.box(
            df_f, y="JobRole", x="MonthlyIncome", color="Attrition",
            category_orders={"JobRole": role_order},
            color_discrete_map={"No": PALETTE["stay"], "Yes": PALETTE["leave"]},
            title="Monthly Income by Job Role (Retained vs. Left)",
        )
        fig.update_layout(xaxis_title="Monthly Income ($)", yaxis_title="", height=460)
        st.plotly_chart(fig, use_container_width=True)

        c1, c2 = st.columns(2)
        with c1:
            cost_role = (
                df_f[df_f["Attrition"] == "Yes"].groupby("JobRole", as_index=False)["DynamicReplCost"].sum().sort_values("DynamicReplCost", ascending=True)
            )
            fig = px.bar(
                cost_role, x="DynamicReplCost", y="JobRole", orientation="h",
                text=cost_role["DynamicReplCost"].apply(lambda v: f"${v/1e6:.2f}M"),
                color_discrete_sequence=[PALETTE["primary"]],
                title="Historical Replacement Cost by Job Role",
            )
            fig.update_layout(xaxis_title="Estimated Cost ($)", yaxis_title="", height=380)
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            st.markdown("**Gender Pay & Attrition Parity by Department**")
            parity = (
                df_f.groupby(["Department", "Gender"], as_index=False)
                .agg(
                    Headcount=("EmployeeNumber", "count"),
                    Avg_Monthly_Income=("MonthlyIncome", "mean"),
                    Avg_JobLevel=("JobLevel", "mean"),
                    Avg_Hike_Pct=("PercentSalaryHike", "mean"),
                    Attrition_Rate_Pct=("AttritionFlag", lambda s: s.mean() * 100),
                )
                .round(2)
            )
            st.dataframe(parity, use_container_width=True, hide_index=True)
            st.markdown("**Pay Position vs. JobRole Median**")
            pay_csv = SQL_RESULTS_DIR / "07_pay_equity_vs_role_median.csv"
            if pay_csv.exists():
                st.dataframe(pd.read_csv(pay_csv), use_container_width=True, hide_index=True)

    # ---- TAB 4: LIVE SQL EXPLORER ----
    with tab4:
        st.subheader("Live SQLite Star-Schema Explorer")
        st.caption("Tables: `dim_employees`, `dim_department_role`, `fact_attrition` | View: `vw_hr_analytics`")
        chosen_q = st.selectbox("Load a pre-built showcase SQL query:", list(queries.keys()))
        sql_text = st.text_area("SQL Query (read-only SELECT / WITH):", value=queries[chosen_q], height=210)
        if st.button("▶️ Run SQL Query", type="primary"):
            try:
                res = execute_custom_sql(sql_text)
                st.success(f"Returned {len(res):,} rows × {len(res.columns)} columns.")
                st.dataframe(res, use_container_width=True, hide_index=True)
                st.download_button(
                    "⬇️ Download Query Output (CSV)",
                    data=res.to_csv(index=False).encode("utf-8"),
                    file_name=f"{chosen_q}.csv",
                    mime="text/csv",
                )
            except Exception as exc:
                st.error(f"SQL Error: {exc}")

    # ---- TAB 5: RULE-BASED RISK SCORECARD ----
    with tab5:
        st.subheader("Transparent Rule-Based Attrition Risk Scorecard (Zero ML)")
        st.caption(
            "Points-based scorecard (0–100) weighted by observed statistical drivers: "
            "OverTime (+22), Entry/Low Pay (+14), Early Tenure (+12), No Stock (+10), Frequent Travel (+10), "
            "Low Job Satisfaction (+10), Low Env. Sat (+8), Poor WLB (+8), Long Commute (+6), Promotion Gap (+6)."
        )
        tv = pd.DataFrame(stats_data["risk_tier_validation"])
        col_v1, col_v2 = st.columns(2)
        with col_v1:
            fig = px.bar(
                tv, x="RiskTier", y=tv["Observed_Attrition_Rate"] * 100,
                text=tv.apply(lambda r: f"{r['Observed_Attrition_Rate']*100:.1f}%\n(n={int(r['Total_Headcount'])})", axis=1),
                color="RiskTier",
                color_discrete_map={n: c for n, _, _, c in RISK_TIERS},
                title="Historical Validation: Observed Attrition by Rule-Based Tier",
            )
            fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Observed Attrition %", height=350)
            st.plotly_chart(fig, use_container_width=True)

        sc_f = scorecard[
            scorecard["Department"].isin(sel_depts)
            & scorecard["JobRole"].isin(sel_roles)
            & scorecard["OverTime"].isin(sel_ot)
            & scorecard["Gender"].isin(sel_gender)
            & scorecard["Age"].between(sel_age[0], sel_age[1])
        ].copy()
        with col_v2:
            active_t = (
                sc_f.groupby("RiskTier", as_index=False)
                .agg(Active_Count=("EmployeeNumber", "count"), Exposure=("EstReplacementCost", "sum"))
            )
            active_t["RiskTier"] = pd.Categorical(active_t["RiskTier"], categories=["Low", "Moderate", "High", "Critical"], ordered=True)
            active_t = active_t.sort_values("RiskTier")
            fig = px.bar(
                active_t, x="RiskTier", y="Exposure",
                text=active_t.apply(lambda r: f"${r['Exposure']/1e6:.2f}M\n(n={int(r['Active_Count'])})", axis=1),
                color="RiskTier",
                color_discrete_map={n: c for n, _, _, c in RISK_TIERS},
                title="Active Workforce Replacement Cost Exposure by Tier",
            )
            fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Replacement Cost Exposure ($)", height=350)
            st.plotly_chart(fig, use_container_width=True)

        sel_tiers = st.multiselect("Filter Risk Tier", ["Critical", "High", "Moderate", "Low"], default=["Critical", "High"])
        view_sc = sc_f[sc_f["RiskTier"].isin(sel_tiers)].sort_values(["RiskScore_RuleBased", "EstReplacementCost"], ascending=[False, False])
        st.dataframe(view_sc, use_container_width=True, hide_index=True)
        st.download_button(
            "⬇️ Download Active Risk Scorecard (CSV)",
            data=view_sc.to_csv(index=False).encode("utf-8"),
            file_name="active_employee_risk_scorecard.csv",
            mime="text/csv",
        )


if __name__ == "__main__":
    main()
