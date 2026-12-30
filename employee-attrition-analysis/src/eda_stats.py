"""Statistical EDA, hypothesis testing, Kaplan-Meier retention curves, and executive PNG visuals."""

from __future__ import annotations

import json
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

from .config import (
    CATEGORICAL_COLS,
    FIGURES_DIR,
    NUMERIC_BASE_COLS,
    ORDINAL_COLS,
    PALETTE,
    RISK_SCORECARD_PATH,
    STATS_RESULTS_PATH,
    ensure_directories,
)


def _benjamini_hochberg(p_values: list[float]) -> list[float]:
    n = len(p_values)
    if n == 0:
        return []
    order = np.argsort(p_values)
    ranked_p = np.array(p_values, dtype=float)[order]
    q_values = np.empty(n, dtype=float)
    running_min = 1.0
    for i in range(n - 1, -1, -1):
        running_min = min(running_min, ranked_p[i] * n / (i + 1))
        q_values[i] = running_min
    result = np.empty(n, dtype=float)
    result[order] = np.clip(q_values, 0.0, 1.0)
    return result.tolist()


def run_numeric_hypothesis_tests(df: pd.DataFrame) -> pd.DataFrame:
    cols = NUMERIC_BASE_COLS + ORDINAL_COLS + ["EngagementScore", "PayGapVsRoleMedianPct"]
    cols = [c for c in cols if c in df.columns]
    rows = []
    leave = df[df["AttritionFlag"] == 1]
    stay = df[df["AttritionFlag"] == 0]

    for col in cols:
        x_leave = leave[col].dropna().to_numpy(dtype=float)
        x_stay = stay[col].dropna().to_numpy(dtype=float)
        u_stat, p_mwu = stats.mannwhitneyu(x_leave, x_stay, alternative="two-sided")
        n1, n2 = len(x_leave), len(x_stay)
        rank_biserial = (2.0 * u_stat) / (n1 * n2) - 1.0
        _, p_welch = stats.ttest_ind(x_leave, x_stay, equal_var=False)
        pooled_sd = np.sqrt((np.var(x_leave, ddof=1) + np.var(x_stay, ddof=1)) / 2.0)
        cohens_d = (np.mean(x_leave) - np.mean(x_stay)) / pooled_sd if pooled_sd > 0 else 0.0
        r_pb, p_pb = stats.pointbiserialr(df["AttritionFlag"], df[col])

        rows.append(
            {
                "Feature": col,
                "Mean_Stay": round(float(np.mean(x_stay)), 3),
                "Mean_Leave": round(float(np.mean(x_leave)), 3),
                "Median_Stay": round(float(np.median(x_stay)), 3),
                "Median_Leave": round(float(np.median(x_leave)), 3),
                "Cohens_d": round(float(cohens_d), 4),
                "Rank_Biserial_r": round(float(rank_biserial), 4),
                "Point_Biserial_r": round(float(r_pb), 4),
                "MWU_p_value": float(p_mwu),
                "Welch_p_value": float(p_welch),
                "PB_p_value": float(p_pb),
            }
        )

    res = pd.DataFrame(rows)
    res["MWU_q_value_FDR"] = _benjamini_hochberg(res["MWU_p_value"].tolist())
    res["Significant_FDR_05"] = res["MWU_q_value_FDR"] < 0.05
    res = res.assign(_abs_es=res["Rank_Biserial_r"].abs()).sort_values(
        ["Significant_FDR_05", "_abs_es"], ascending=[False, False]
    ).drop(columns=["_abs_es"]).reset_index(drop=True)
    return res


def run_categorical_hypothesis_tests(df: pd.DataFrame) -> pd.DataFrame:
    test_cols = CATEGORICAL_COLS + ["AgeGroup", "TenureBand", "IncomeBand", "CommuteBand", "PromotionGapBand"]
    test_cols = [c for c in test_cols if c in df.columns]
    rows = []

    for col in test_cols:
        ct = pd.crosstab(df[col], df["AttritionFlag"])
        chi2, p_val, dof, _ = stats.chi2_contingency(ct)
        n = ct.to_numpy().sum()
        min_dim = min(ct.shape) - 1
        cramers_v = np.sqrt(chi2 / (n * min_dim)) if min_dim > 0 and n > 0 else 0.0
        rates = df.groupby(col)["AttritionFlag"].mean()
        rows.append(
            {
                "Feature": col,
                "Chi2": round(float(chi2), 3),
                "DOF": int(dof),
                "Cramers_V": round(float(cramers_v), 4),
                "p_value": float(p_val),
                "Highest_Risk_Category": str(rates.idxmax()),
                "Highest_Risk_Rate": round(float(rates.max()), 4),
                "Lowest_Risk_Category": str(rates.idxmin()),
                "Lowest_Risk_Rate": round(float(rates.min()), 4),
                "Risk_Spread": round(float(rates.max() - rates.min()), 4),
            }
        )

    res = pd.DataFrame(rows)
    res["q_value_FDR"] = _benjamini_hochberg(res["p_value"].tolist())
    res["Significant_FDR_05"] = res["q_value_FDR"] < 0.05
    return res.sort_values("Cramers_V", ascending=False).reset_index(drop=True)


def compute_vif(df: pd.DataFrame) -> pd.DataFrame:
    cols = NUMERIC_BASE_COLS + ORDINAL_COLS
    X = df[cols].dropna().to_numpy(dtype=float)
    std = np.where(X.std(axis=0) == 0, 1.0, X.std(axis=0))
    X_std = (X - X.mean(axis=0)) / std

    vifs = []
    for i, col in enumerate(cols):
        y_col = X_std[:, i]
        others = np.delete(X_std, i, axis=1)
        coef, *_ = np.linalg.lstsq(others, y_col, rcond=None)
        ss_res = float(np.sum((y_col - others @ coef) ** 2))
        ss_tot = float(np.sum((y_col - y_col.mean()) ** 2))
        r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
        vif = 1.0 / (1.0 - r2) if r2 < 0.9999 else 999.0
        vifs.append({"Feature": col, "VIF": round(float(vif), 2), "R2_with_others": round(float(r2), 3)})
    return pd.DataFrame(vifs).sort_values("VIF", ascending=False).reset_index(drop=True)


def kaplan_meier_curve(durations: np.ndarray, events: np.ndarray) -> pd.DataFrame:
    order = np.argsort(durations)
    t = np.asarray(durations, dtype=float)[order]
    e = np.asarray(events, dtype=int)[order]
    unique_times = np.unique(t)
    survival = 1.0
    n_at_risk = len(t)
    records = [{"time": 0.0, "survival": 1.0, "n_at_risk": n_at_risk, "events": 0, "ci_low": 1.0, "ci_high": 1.0}]
    greenwood_sum = 0.0

    for ut in unique_times:
        mask = t == ut
        d_i = int(e[mask].sum())
        c_i = int(mask.sum()) - d_i
        if n_at_risk > 0 and d_i > 0:
            survival *= 1.0 - d_i / n_at_risk
            if n_at_risk > d_i:
                greenwood_sum += d_i / (n_at_risk * (n_at_risk - d_i))
        se = survival * np.sqrt(greenwood_sum)
        records.append(
            {
                "time": float(ut),
                "survival": float(survival),
                "n_at_risk": int(n_at_risk),
                "events": d_i,
                "ci_low": float(np.clip(survival - 1.96 * se, 0.0, 1.0)),
                "ci_high": float(np.clip(survival + 1.96 * se, 0.0, 1.0)),
            }
        )
        n_at_risk -= (d_i + c_i)

    return pd.DataFrame(records)


def discover_high_risk_segments(df: pd.DataFrame, min_group_size: int = 25) -> pd.DataFrame:
    segment_defs = [
        ["OverTime", "Department"],
        ["OverTime", "MaritalStatus"],
        ["OverTime", "IncomeBand"],
        ["OverTime", "JobSatisfaction"],
        ["OverTime", "WorkLifeBalance"],
        ["JobRole", "OverTime"],
        ["Department", "TenureBand"],
        ["BusinessTravel", "OverTime"],
        ["StockOptionLevel", "OverTime"],
    ]
    baseline = float(df["AttritionFlag"].mean())
    rows = []
    for cols in segment_defs:
        grouped = (
            df.groupby(cols, observed=True)["AttritionFlag"]
            .agg(Headcount="count", AttritionCount="sum", AttritionRate="mean")
            .reset_index()
        )
        grouped = grouped[grouped["Headcount"] >= min_group_size]
        for _, r in grouped.iterrows():
            desc = " & ".join(f"{c}={r[c]}" for c in cols)
            rows.append(
                {
                    "Segment": desc,
                    "Dimensions": " x ".join(cols),
                    "Headcount": int(r["Headcount"]),
                    "AttritionCount": int(r["AttritionCount"]),
                    "AttritionRate": round(float(r["AttritionRate"]), 4),
                    "LiftVsBaseline": round(float(r["AttritionRate"] / baseline), 2),
                }
            )
    return pd.DataFrame(rows).sort_values(
        ["AttritionRate", "Headcount"], ascending=[False, False]
    ).reset_index(drop=True)


def _style_axes(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)


def generate_analytics_figures(
    df: pd.DataFrame,
    num_tests: pd.DataFrame,
    cat_tests: pd.DataFrame,
    segments: pd.DataFrame,
) -> list[str]:
    """Generate 6 publication-quality Data Analytics charts."""
    ensure_directories()
    sns.set_theme(style="white", font_scale=1.0)
    saved: list[str] = []
    overall_rate = float(df["AttritionFlag"].mean()) * 100

    # 1. Executive Overview Panel
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("IBM HR Attrition Analysis — Key Structural Drivers", fontsize=16, fontweight="bold", y=0.98)

    counts = df["Attrition"].value_counts()
    bars = axes[0, 0].bar(counts.index, counts.values, color=[PALETTE["stay"], PALETTE["leave"]], width=0.55)
    for bar, val in zip(bars, counts.values):
        axes[0, 0].text(bar.get_x() + bar.get_width() / 2, val + 22, f"{val:,}\n({val/len(df)*100:.1f}%)",
                        ha="center", va="bottom", fontweight="bold", fontsize=10)
    axes[0, 0].set_title("Overall Attrition Distribution", fontweight="bold")
    axes[0, 0].set_ylabel("Employees")
    axes[0, 0].set_ylim(0, counts.max() * 1.18)
    _style_axes(axes[0, 0])

    role_stats = df.groupby("JobRole")["AttritionFlag"].agg(["mean", "count"]).sort_values("mean")
    role_colors = [PALETTE["leave"] if m * 100 > overall_rate else PALETTE["secondary"] for m in role_stats["mean"]]
    axes[0, 1].barh(role_stats.index, role_stats["mean"] * 100, color=role_colors)
    axes[0, 1].axvline(overall_rate, color=PALETTE["dark"], linestyle="--", linewidth=1.2, label=f"Avg: {overall_rate:.1f}%")
    for i, (m, c) in enumerate(zip(role_stats["mean"] * 100, role_stats["count"])):
        axes[0, 1].text(m + 0.7, i, f"{m:.1f}% (n={c})", va="center", fontsize=8.5)
    axes[0, 1].set_title("Attrition Rate by Job Role", fontweight="bold")
    axes[0, 1].set_xlabel("Attrition Rate (%)")
    axes[0, 1].set_xlim(0, 52)
    axes[0, 1].legend(loc="lower right", frameon=True)
    axes[0, 1].spines["top"].set_visible(False)
    axes[0, 1].spines["right"].set_visible(False)
    axes[0, 1].grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.7)

    sns.kdeplot(data=df, x="MonthlyIncome", hue="Attrition", fill=True, common_norm=False,
                palette={"No": PALETTE["stay"], "Yes": PALETTE["leave"]}, alpha=0.35, ax=axes[1, 0])
    axes[1, 0].set_title("Monthly Income Distribution by Attrition", fontweight="bold")
    axes[1, 0].set_xlabel("Monthly Income ($)")
    _style_axes(axes[1, 0])

    piv = df.pivot_table(index="BusinessTravel", columns="OverTime", values="AttritionFlag", aggfunc="mean") * 100
    sns.heatmap(piv, annot=True, fmt=".1f", cmap="YlOrRd", cbar_kws={"label": "Attrition Rate (%)"},
                linewidths=1.0, ax=axes[1, 1])
    axes[1, 1].set_title("Attrition (%) — Business Travel × OverTime", fontweight="bold")

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out = FIGURES_DIR / "01_eda_overview.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    saved.append(str(out))

    # 2. Kaplan-Meier Retention Curves
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    fig.suptitle("Empirical Retention Curves (Kaplan-Meier Survival Analysis)", fontsize=15, fontweight="bold")

    for val, color, label in [("No", PALETTE["stay"], "No OverTime"), ("Yes", PALETTE["leave"], "OverTime = Yes")]:
        sub = df[df["OverTime"] == val]
        km = kaplan_meier_curve(sub["YearsAtCompany"].to_numpy(), sub["AttritionFlag"].to_numpy())
        axes[0].step(km["time"], km["survival"] * 100, where="post", color=color, linewidth=2.2, label=f"{label} (n={len(sub)})")
        axes[0].fill_between(km["time"], km["ci_low"] * 100, km["ci_high"] * 100, step="post", color=color, alpha=0.14)
    axes[0].set_title("Retention by OverTime Status", fontweight="bold")
    axes[0].set_xlabel("Years at Company")
    axes[0].set_ylabel("Retention Probability (%)")
    axes[0].set_xlim(0, 25)
    axes[0].set_ylim(20, 102)
    axes[0].legend(frameon=True)
    _style_axes(axes[0])

    for dept, color in zip(sorted(df["Department"].unique()), [PALETTE["primary"], PALETTE["secondary"], PALETTE["accent"]]):
        sub = df[df["Department"] == dept]
        km = kaplan_meier_curve(sub["YearsAtCompany"].to_numpy(), sub["AttritionFlag"].to_numpy())
        axes[1].step(km["time"], km["survival"] * 100, where="post", color=color, linewidth=2.2, label=f"{dept} (n={len(sub)})")
    axes[1].set_title("Retention by Department", fontweight="bold")
    axes[1].set_xlabel("Years at Company")
    axes[1].set_ylabel("Retention Probability (%)")
    axes[1].set_xlim(0, 25)
    axes[1].set_ylim(20, 102)
    axes[1].legend(frameon=True)
    _style_axes(axes[1])

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    out = FIGURES_DIR / "02_survival_curves.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    saved.append(str(out))

    # 3. Statistical Effect Sizes + High-Risk Segments (fixed legend placement!)
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.4))
    fig.suptitle("Statistical Significance & Top High-Risk Segments", fontsize=15, fontweight="bold")

    top_num = num_tests.head(12).copy().sort_values("Rank_Biserial_r")
    axes[0].barh(top_num["Feature"], top_num["Rank_Biserial_r"],
                 color=[PALETTE["leave"] if v > 0 else PALETTE["stay"] for v in top_num["Rank_Biserial_r"]])
    axes[0].axvline(0, color=PALETTE["dark"], linewidth=1.0)
    axes[0].set_title("Top Numeric Drivers (Rank-Biserial r)\nRed = Higher in Leavers | Teal = Lower in Leavers", fontweight="bold", fontsize=11)
    axes[0].set_xlabel("Effect Size (Rank-Biserial Correlation)")
    axes[0].spines["top"].set_visible(False)
    axes[0].spines["right"].set_visible(False)
    axes[0].grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.7)

    top_seg = segments.head(10).copy().sort_values("AttritionRate")
    axes[1].barh(top_seg["Segment"], top_seg["AttritionRate"] * 100, color=PALETTE["accent"])
    axes[1].axvline(overall_rate, color=PALETTE["dark"], linestyle="--", linewidth=1.2, label=f"Baseline: {overall_rate:.1f}%")
    for i, (r_pct, lift) in enumerate(zip(top_seg["AttritionRate"] * 100, top_seg["LiftVsBaseline"])):
        axes[1].text(r_pct + 0.8, i, f"{r_pct:.1f}% ({lift:.1f}×)", va="center", fontsize=8.5)
    axes[1].set_title("Top 10 High-Risk Employee Segments (n ≥ 25)", fontweight="bold", fontsize=11)
    axes[1].set_xlabel("Attrition Rate (%)")
    axes[1].set_xlim(0, max(top_seg["AttritionRate"].max() * 130, 72))
    axes[1].legend(loc="upper center", bbox_to_anchor=(0.5, -0.11), ncol=1, frameon=True)
    axes[1].spines["top"].set_visible(False)
    axes[1].spines["right"].set_visible(False)
    axes[1].grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.7)

    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    out = FIGURES_DIR / "03_statistical_drivers.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    saved.append(str(out))

    # 4. Correlation Matrix
    corr_cols = [
        "AttritionFlag", "Age", "MonthlyIncome", "TotalWorkingYears",
        "YearsAtCompany", "YearsInCurrentRole", "YearsWithCurrManager",
        "JobLevel", "JobSatisfaction", "EnvironmentSatisfaction",
        "WorkLifeBalance", "StockOptionLevel", "DistanceFromHome",
    ]
    corr = df[corr_cols].corr()
    mask = np.triu(np.ones_like(corr, dtype=bool))
    fig, ax = plt.subplots(figsize=(11, 9))
    sns.heatmap(corr, mask=mask, annot=True, fmt=".2f", cmap="RdBu_r", center=0,
                vmin=-1, vmax=1, square=True, linewidths=0.5, cbar_kws={"shrink": 0.8}, ax=ax)
    ax.set_title("Correlation Matrix — Core HR Metrics & Attrition", fontsize=14, fontweight="bold", pad=12)
    plt.tight_layout()
    out = FIGURES_DIR / "04_correlation_heatmap.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    saved.append(str(out))

    # 5. Compensation Equity & Pay Gap Analysis
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    fig.suptitle("Compensation Equity & Attrition Cost Analysis", fontsize=15, fontweight="bold")

    role_order = df.groupby("JobRole")["MonthlyIncome"].median().sort_values().index
    sns.boxplot(data=df, y="JobRole", x="MonthlyIncome", hue="Attrition", order=role_order,
                palette={"No": PALETTE["stay"], "Yes": PALETTE["leave"]}, fliersize=2.5, ax=axes[0])
    axes[0].set_title("Monthly Income by Job Role (Retained vs. Left)", fontweight="bold")
    axes[0].set_xlabel("Monthly Income ($)")
    axes[0].set_ylabel("")
    axes[0].spines["top"].set_visible(False)
    axes[0].spines["right"].set_visible(False)
    axes[0].grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.7)

    role_cost = (
        df[df["Attrition"] == "Yes"].groupby("JobRole")["EstReplacementCost"].sum().sort_values(ascending=True)
    ) / 1_000_000.0
    axes[1].barh(role_cost.index, role_cost.values, color=PALETTE["primary"])
    for i, val in enumerate(role_cost.values):
        axes[1].text(val + 0.08, i, f"${val:.2f}M", va="center", fontsize=9, fontweight="bold")
    axes[1].set_title("Historical Replacement Cost by Job Role (1.5× Salary)", fontweight="bold")
    axes[1].set_xlabel("Total Estimated Cost ($ Millions)")
    axes[1].set_xlim(0, role_cost.max() * 1.22)
    axes[1].spines["top"].set_visible(False)
    axes[1].spines["right"].set_visible(False)
    axes[1].grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.7)

    plt.tight_layout(rect=[0, 0, 1, 0.92])
    out = FIGURES_DIR / "05_compensation_equity.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    saved.append(str(out))

    # 6. Tenure Band & Rule-Based Risk Scorecard Validation
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.5))
    fig.suptitle("Tenure Vulnerability & Rule-Based Risk Scorecard Validation", fontsize=15, fontweight="bold")

    tb_order = ["0-1 yrs", "2-3 yrs", "4-6 yrs", "7-10 yrs", "11+ yrs"]
    tb_agg = df.groupby("TenureBand").agg(Rate=("AttritionFlag", "mean"), Count=("EmployeeNumber", "count")).reindex(tb_order)
    bars = axes[0].bar(tb_agg.index, tb_agg["Rate"] * 100, color=PALETTE["secondary"], width=0.58)
    axes[0].axhline(overall_rate, color=PALETTE["dark"], linestyle="--", linewidth=1.2, label=f"Avg: {overall_rate:.1f}%")
    for bar, r, c in zip(bars, tb_agg["Rate"] * 100, tb_agg["Count"]):
        axes[0].text(
            bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.8,
            f"{r:.1f}%\n(n={int(c)})", ha="center", va="bottom", fontweight="bold", fontsize=9,
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.88),
        )
    axes[0].set_title("Attrition Rate by Tenure Band", fontweight="bold")
    axes[0].set_ylabel("Attrition Rate (%)")
    axes[0].set_ylim(0, tb_agg["Rate"].max() * 125)
    axes[0].legend()
    _style_axes(axes[0])

    tier_order = ["Low", "Moderate", "High", "Critical"]
    tier_colors = ["#16A34A", "#D97706", "#EA580C", "#DC2626"]
    t_agg = df.groupby("RiskTier").agg(Rate=("AttritionFlag", "mean"), Count=("EmployeeNumber", "count")).reindex(tier_order).fillna(0)
    bars = axes[1].bar(t_agg.index, t_agg["Rate"] * 100, color=tier_colors, width=0.58)
    for bar, r, c in zip(bars, t_agg["Rate"] * 100, t_agg["Count"]):
        axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.0,
                     f"{r:.1f}%\n(n={int(c)})", ha="center", va="bottom", fontweight="bold", fontsize=9)
    axes[1].set_title("Observed Attrition by Rule-Based Risk Tier\n(Zero ML — Transparent Points Scorecard)", fontweight="bold")
    axes[1].set_ylabel("Observed Attrition Rate (%)")
    axes[1].set_ylim(0, max(t_agg["Rate"].max() * 128, 60))
    _style_axes(axes[1])

    plt.tight_layout(rect=[0, 0, 1, 0.92])
    out = FIGURES_DIR / "06_tenure_and_risk_scorecard.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    saved.append(str(out))

    return saved


def export_active_risk_scorecard(df: pd.DataFrame) -> pd.DataFrame:
    active = df[df["Attrition"] == "No"].copy()
    cols = [
        "EmployeeNumber", "Department", "JobRole", "Age", "Gender", "JobLevel",
        "MonthlyIncome", "AnnualSalary", "PayGapVsRoleMedianPct", "OverTime",
        "YearsAtCompany", "YearsSinceLastPromotion", "JobSatisfaction",
        "WorkLifeBalance", "EnvironmentSatisfaction", "StockOptionLevel",
        "EngagementScore", "EstReplacementCost", "RiskScore_RuleBased",
        "RiskTier", "TopRiskDrivers", "RecommendedAction",
    ]
    sc = active[cols].sort_values(
        ["RiskScore_RuleBased", "EstReplacementCost"], ascending=[False, False]
    ).reset_index(drop=True)
    sc.to_csv(RISK_SCORECARD_PATH, index=False)
    return sc


def run_statistical_eda(df: pd.DataFrame) -> dict[str, Any]:
    ensure_directories()
    num_tests = run_numeric_hypothesis_tests(df)
    cat_tests = run_categorical_hypothesis_tests(df)
    vif_df = compute_vif(df)
    segments = discover_high_risk_segments(df)
    figures = generate_analytics_figures(df, num_tests, cat_tests, segments)
    scorecard = export_active_risk_scorecard(df)

    tier_order = ["Low", "Moderate", "High", "Critical"]
    tier_val = (
        df.groupby("RiskTier")
        .agg(
            Total_Headcount=("EmployeeNumber", "count"),
            Leavers=("AttritionFlag", "sum"),
            Observed_Attrition_Rate=("AttritionFlag", "mean"),
        )
        .reindex(tier_order)
        .fillna(0)
        .reset_index()
    )
    active_tiers = (
        scorecard.groupby("RiskTier")["EmployeeNumber"].count().reindex(tier_order).fillna(0).astype(int).to_dict()
    )

    summary = {
        "numeric_tests": num_tests.to_dict(orient="records"),
        "categorical_tests": cat_tests.to_dict(orient="records"),
        "vif": vif_df.to_dict(orient="records"),
        "high_risk_segments": segments.head(20).to_dict(orient="records"),
        "risk_tier_validation": tier_val.to_dict(orient="records"),
        "active_risk_tier_counts": active_tiers,
        "figures": figures,
    }
    STATS_RESULTS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
