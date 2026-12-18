"""Statistical computation engine powered by SciPy and Statsmodels."""

import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def _clean_num(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 6)
    except (TypeError, ValueError):
        return None


def _pick_columns(df: pd.DataFrame) -> Dict[str, List[str]]:
    numeric = [
        c for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c])
        and not pd.api.types.is_bool_dtype(df[c])
        and df[c].nunique(dropna=True) > 1
    ]
    categorical = [
        c for c in df.columns
        if c not in numeric and 2 <= df[c].nunique(dropna=True) <= 10
    ]
    return {"numeric": numeric, "categorical": categorical}


def run_automated_statistical_suite(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Execute suitable SciPy and Statsmodels statistical tests based on the dataset schema.
    Clearly reports every test performed, sample sizes, statistics, p-values, and assumptions.
    """
    cols = _pick_columns(df)
    numeric_cols = cols["numeric"]
    cat_cols = cols["categorical"]

    tests_executed: List[Dict[str, Any]] = []
    normality_checks: List[Dict[str, Any]] = []
    recommended_tests: List[Dict[str, Any]] = []

    # 1. Shapiro-Wilk normality check on up to 4 numeric columns
    for col in numeric_cols[:4]:
        clean = df[col].dropna().astype(float)
        if 3 <= len(clean) <= 5000 and clean.nunique() > 2:
            stat, p_val = stats.shapiro(clean)
            p_clean = _clean_num(p_val)
            normality_checks.append(
                {
                    "variable": col,
                    "test": "Shapiro-Wilk",
                    "n": int(len(clean)),
                    "statistic": _clean_num(stat),
                    "p_value": p_clean,
                    "normal_at_0_05": bool(p_clean is not None and p_clean >= 0.05),
                }
            )

    # 2. Correlation tests (Pearson & Spearman) if >= 2 numeric columns
    if len(numeric_cols) >= 2:
        recommended_tests.append(
            {
                "name": "Pearson & Spearman Correlation",
                "rationale": "Evaluates linear and monotonic associations among continuous variables.",
            }
        )
        c1, c2 = numeric_cols[0], numeric_cols[1]
        # Prefer pair with strongest absolute Pearson r if more than 2 numeric cols
        if len(numeric_cols) > 2:
            best_abs = -1.0
            corr_df = df[numeric_cols[:8]].corr()
            for i in range(len(corr_df.columns)):
                for j in range(i + 1, len(corr_df.columns)):
                    val = corr_df.iloc[i, j]
                    if pd.notna(val) and abs(float(val)) > best_abs:
                        best_abs = abs(float(val))
                        c1, c2 = corr_df.columns[i], corr_df.columns[j]

        pair = df[[c1, c2]].dropna().astype(float)
        if len(pair) >= 3 and pair[c1].nunique() > 1 and pair[c2].nunique() > 1:
            pr, pp = stats.pearsonr(pair[c1], pair[c2])
            sr, sp = stats.spearmanr(pair[c1], pair[c2])
            tests_executed.append(
                {
                    "test_name": "Pearson Correlation",
                    "variables": [c1, c2],
                    "n": int(len(pair)),
                    "statistic": _clean_num(pr),
                    "statistic_label": "r",
                    "p_value": _clean_num(pp),
                    "significant_at_0_05": bool(pp < 0.05) if pd.notna(pp) else False,
                    "summary": f"Pearson r = {_clean_num(pr)}, p = {_clean_num(pp)} (n={len(pair)}) between '{c1}' and '{c2}'.",
                }
            )
            tests_executed.append(
                {
                    "test_name": "Spearman Rank Correlation",
                    "variables": [c1, c2],
                    "n": int(len(pair)),
                    "statistic": _clean_num(sr),
                    "statistic_label": "rho",
                    "p_value": _clean_num(sp),
                    "significant_at_0_05": bool(sp < 0.05) if pd.notna(sp) else False,
                    "summary": f"Spearman rho = {_clean_num(sr)}, p = {_clean_num(sp)} (n={len(pair)}) between '{c1}' and '{c2}'.",
                }
            )

        # 3. OLS Regression via Statsmodels
        recommended_tests.append(
            {
                "name": "OLS Linear Regression (Statsmodels)",
                "rationale": "Estimates effect sizes and explained variance (R-squared) for numeric predictors.",
            }
        )
        predictors = [c for c in numeric_cols if c != c2][:4]
        target = c2
        reg_df = df[predictors + [target]].dropna().astype(float)
        if len(reg_df) >= len(predictors) + 4:
            X = sm.add_constant(reg_df[predictors], has_constant="add")
            y = reg_df[target]
            model = sm.OLS(y, X).fit()
            coef_table = []
            for name in model.params.index:
                coef_table.append(
                    {
                        "term": str(name),
                        "coefficient": _clean_num(model.params[name]),
                        "std_err": _clean_num(model.bse[name]),
                        "t_stat": _clean_num(model.tvalues[name]),
                        "p_value": _clean_num(model.pvalues[name]),
                    }
                )
            tests_executed.append(
                {
                    "test_name": "OLS Linear Regression (Statsmodels)",
                    "variables": predictors + [target],
                    "target": target,
                    "predictors": predictors,
                    "n": int(model.nobs),
                    "statistic": _clean_num(model.fvalue),
                    "statistic_label": "F-statistic",
                    "p_value": _clean_num(model.f_pvalue),
                    "r_squared": _clean_num(model.rsquared),
                    "adj_r_squared": _clean_num(model.rsquared_adj),
                    "aic": _clean_num(model.aic),
                    "coefficients": coef_table,
                    "significant_at_0_05": bool(model.f_pvalue < 0.05) if pd.notna(model.f_pvalue) else False,
                    "summary": (
                        f"OLS predicting '{target}' from {', '.join(predictors)}: "
                        f"R² = {_clean_num(model.rsquared)}, Adj R² = {_clean_num(model.rsquared_adj)}, "
                        f"F-test p = {_clean_num(model.f_pvalue)} (n={int(model.nobs)})."
                    ),
                }
            )

    # 4. Group comparison (t-test / Mann-Whitney U or One-way ANOVA)
    if cat_cols and numeric_cols:
        grp_col = cat_cols[0]
        outcome_col = numeric_cols[-1]
        sub = df[[grp_col, outcome_col]].dropna()
        groups = [g[outcome_col].astype(float).values for _, g in sub.groupby(grp_col) if len(g) >= 2]
        group_names = [str(k) for k, g in sub.groupby(grp_col) if len(g) >= 2]

        if len(groups) == 2:
            recommended_tests.append(
                {
                    "name": "Welch's Independent t-test & Mann-Whitney U",
                    "rationale": f"Compares '{outcome_col}' across the two levels of '{grp_col}'.",
                }
            )
            t_stat, t_p = stats.ttest_ind(groups[0], groups[1], equal_var=False)
            u_stat, u_p = stats.mannwhitneyu(groups[0], groups[1], alternative="two-sided")
            tests_executed.append(
                {
                    "test_name": "Welch's Independent Two-Sample t-test",
                    "variables": [grp_col, outcome_col],
                    "groups": group_names,
                    "n": int(len(sub)),
                    "statistic": _clean_num(t_stat),
                    "statistic_label": "t",
                    "p_value": _clean_num(t_p),
                    "significant_at_0_05": bool(t_p < 0.05) if pd.notna(t_p) else False,
                    "summary": f"Welch's t = {_clean_num(t_stat)}, p = {_clean_num(t_p)} comparing '{outcome_col}' across {group_names}.",
                }
            )
            tests_executed.append(
                {
                    "test_name": "Mann-Whitney U Test (Non-parametric)",
                    "variables": [grp_col, outcome_col],
                    "groups": group_names,
                    "n": int(len(sub)),
                    "statistic": _clean_num(u_stat),
                    "statistic_label": "U",
                    "p_value": _clean_num(u_p),
                    "significant_at_0_05": bool(u_p < 0.05) if pd.notna(u_p) else False,
                    "summary": f"Mann-Whitney U = {_clean_num(u_stat)}, p = {_clean_num(u_p)} comparing '{outcome_col}' across {group_names}.",
                }
            )
        elif 3 <= len(groups) <= 10:
            recommended_tests.append(
                {
                    "name": "One-way ANOVA",
                    "rationale": f"Tests mean differences in '{outcome_col}' across {len(groups)} groups of '{grp_col}'.",
                }
            )
            f_stat, f_p = stats.f_oneway(*groups)
            tests_executed.append(
                {
                    "test_name": "One-way ANOVA",
                    "variables": [grp_col, outcome_col],
                    "groups": group_names,
                    "n": int(len(sub)),
                    "statistic": _clean_num(f_stat),
                    "statistic_label": "F",
                    "p_value": _clean_num(f_p),
                    "significant_at_0_05": bool(f_p < 0.05) if pd.notna(f_p) else False,
                    "summary": f"One-way ANOVA F = {_clean_num(f_stat)}, p = {_clean_num(f_p)} across {len(groups)} groups of '{grp_col}'.",
                }
            )

    # 5. Chi-square test of independence if >= 2 categorical columns
    if len(cat_cols) >= 2:
        c_a, c_b = cat_cols[0], cat_cols[1]
        ct = pd.crosstab(df[c_a], df[c_b])
        if ct.shape[0] >= 2 and ct.shape[1] >= 2:
            recommended_tests.append(
                {
                    "name": "Chi-Square Test of Independence",
                    "rationale": f"Assesses association between categorical variables '{c_a}' and '{c_b}'.",
                }
            )
            chi2, chi_p, dof, _ = stats.chi2_contingency(ct)
            tests_executed.append(
                {
                    "test_name": "Chi-Square Test of Independence",
                    "variables": [c_a, c_b],
                    "n": int(ct.to_numpy().sum()),
                    "dof": int(dof),
                    "statistic": _clean_num(chi2),
                    "statistic_label": "chi2",
                    "p_value": _clean_num(chi_p),
                    "significant_at_0_05": bool(chi_p < 0.05) if pd.notna(chi_p) else False,
                    "summary": f"Chi-square = {_clean_num(chi2)} (df={dof}), p = {_clean_num(chi_p)} between '{c_a}' and '{c_b}'.",
                }
            )

    return {
        "has_computable_results": len(tests_executed) > 0,
        "numeric_variables": numeric_cols,
        "categorical_variables": cat_cols,
        "normality_checks": normality_checks,
        "recommended_tests": recommended_tests,
        "tests_executed": tests_executed,
    }


def run_targeted_statistical_test(
    df: pd.DataFrame,
    test_type: str,
    col_x: Optional[str] = None,
    col_y: Optional[str] = None,
) -> Dict[str, Any]:
    """Run a user-selected statistical test on specific columns."""
    if test_type == "auto":
        return run_automated_statistical_suite(df)

    if not col_x or not col_y or col_x not in df.columns or col_y not in df.columns:
        raise ValueError("Both col_x and col_y must be valid dataset columns for a targeted test.")
    if col_x == col_y:
        raise ValueError("Please choose two distinct columns.")

    if test_type == "pearson_correlation":
        pair = df[[col_x, col_y]].apply(pd.to_numeric, errors="coerce").dropna()
        if len(pair) < 3:
            raise ValueError("Need at least 3 paired numeric observations for Pearson correlation.")
        r, p = stats.pearsonr(pair[col_x], pair[col_y])
        return {
            "test_name": "Pearson Correlation",
            "variables": [col_x, col_y],
            "n": int(len(pair)),
            "statistic": _clean_num(r),
            "statistic_label": "r",
            "p_value": _clean_num(p),
            "significant_at_0_05": bool(p < 0.05),
            "summary": f"Pearson r = {_clean_num(r)}, p = {_clean_num(p)} (n={len(pair)}).",
        }

    if test_type == "spearman_correlation":
        pair = df[[col_x, col_y]].apply(pd.to_numeric, errors="coerce").dropna()
        if len(pair) < 3:
            raise ValueError("Need at least 3 paired numeric observations for Spearman correlation.")
        rho, p = stats.spearmanr(pair[col_x], pair[col_y])
        return {
            "test_name": "Spearman Rank Correlation",
            "variables": [col_x, col_y],
            "n": int(len(pair)),
            "statistic": _clean_num(rho),
            "statistic_label": "rho",
            "p_value": _clean_num(p),
            "significant_at_0_05": bool(p < 0.05),
            "summary": f"Spearman rho = {_clean_num(rho)}, p = {_clean_num(p)} (n={len(pair)}).",
        }

    if test_type == "ols_regression":
        pair = df[[col_x, col_y]].apply(pd.to_numeric, errors="coerce").dropna()
        if len(pair) < 5:
            raise ValueError("Need at least 5 numeric observations for OLS regression.")
        X = sm.add_constant(pair[[col_x]], has_constant="add")
        model = sm.OLS(pair[col_y], X).fit()
        return {
            "test_name": "OLS Linear Regression (Statsmodels)",
            "variables": [col_x, col_y],
            "n": int(model.nobs),
            "statistic": _clean_num(model.fvalue),
            "statistic_label": "F-statistic",
            "p_value": _clean_num(model.f_pvalue),
            "r_squared": _clean_num(model.rsquared),
            "adj_r_squared": _clean_num(model.rsquared_adj),
            "significant_at_0_05": bool(model.f_pvalue < 0.05),
            "summary": f"OLS predicting '{col_y}' from '{col_x}': R² = {_clean_num(model.rsquared)}, p = {_clean_num(model.f_pvalue)}.",
        }

    if test_type in ("independent_ttest", "anova"):
        sub = df[[col_x, col_y]].dropna()
        sub[col_y] = pd.to_numeric(sub[col_y], errors="coerce")
        sub = sub.dropna()
        groups = [g[col_y].values for _, g in sub.groupby(col_x) if len(g) >= 2]
        if test_type == "independent_ttest":
            if len(groups) != 2:
                raise ValueError(f"Independent t-test requires exactly 2 groups in '{col_x}' (found {len(groups)}).")
            t_stat, p = stats.ttest_ind(groups[0], groups[1], equal_var=False)
            return {
                "test_name": "Welch's Independent t-test",
                "variables": [col_x, col_y],
                "n": int(len(sub)),
                "statistic": _clean_num(t_stat),
                "statistic_label": "t",
                "p_value": _clean_num(p),
                "significant_at_0_05": bool(p < 0.05),
                "summary": f"Welch's t = {_clean_num(t_stat)}, p = {_clean_num(p)} (n={len(sub)}).",
            }
        else:
            if len(groups) < 2:
                raise ValueError(f"One-way ANOVA requires at least 2 groups in '{col_x}'.")
            f_stat, p = stats.f_oneway(*groups)
            return {
                "test_name": "One-way ANOVA",
                "variables": [col_x, col_y],
                "n": int(len(sub)),
                "statistic": _clean_num(f_stat),
                "statistic_label": "F",
                "p_value": _clean_num(p),
                "significant_at_0_05": bool(p < 0.05),
                "summary": f"One-way ANOVA F = {_clean_num(f_stat)}, p = {_clean_num(p)} (n={len(sub)}).",
            }

    if test_type == "chi_square":
        ct = pd.crosstab(df[col_x], df[col_y])
        if ct.shape[0] < 2 or ct.shape[1] < 2:
            raise ValueError("Chi-square requires at least 2 categories in both columns.")
        chi2, p, dof, _ = stats.chi2_contingency(ct)
        return {
            "test_name": "Chi-Square Test of Independence",
            "variables": [col_x, col_y],
            "n": int(ct.to_numpy().sum()),
            "dof": int(dof),
            "statistic": _clean_num(chi2),
            "statistic_label": "chi2",
            "p_value": _clean_num(p),
            "significant_at_0_05": bool(p < 0.05),
            "summary": f"Chi-square = {_clean_num(chi2)} (df={dof}), p = {_clean_num(p)}.",
        }

    raise ValueError(f"Unknown test type: {test_type}")
