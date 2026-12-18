"""Safe CSV and Excel parsing, profiling, quality checks, and Recharts visualization data."""

import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 4)
    except (TypeError, ValueError):
        return None


def _safe_cell(val: Any) -> Any:
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return None
    if pd.isna(val):
        return None
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating,)):
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else round(f, 6)
    if isinstance(val, (np.bool_,)):
        return bool(val)
    if hasattr(val, "isoformat"):
        return val.isoformat()
    text = str(val)
    return text


def sanitize_csv_cell_for_export(val: Any) -> Any:
    """Neutralize spreadsheet formula injection prefixes on CSV export."""
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + val
    return val


def validate_uploaded_file(filename: str, content: bytes, max_bytes: int) -> str:
    """Validate extension, size, and binary header of uploaded CSV/Excel file."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file format. Please upload a .csv, .xlsx, or .xls file.")
    if len(content) == 0:
        raise ValueError("Uploaded file is empty.")
    if len(content) > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.")

    if ext == ".xlsx":
        if not content.startswith(b"PK\x03\x04"):
            raise ValueError("Invalid .xlsx file signature.")
    elif ext == ".xls":
        if not content.startswith(b"\xd0\xcf\x11\xe0"):
            raise ValueError("Invalid .xls file signature.")
    elif ext == ".csv":
        if b"\x00" in content[:4096]:
            raise ValueError("Invalid CSV file: binary null bytes detected.")

    return ext.lstrip(".")


def load_dataframe(file_path: str, file_type: str) -> pd.DataFrame:
    """Safely parse a CSV or Excel dataset into a Pandas DataFrame."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError("Dataset file not found on server.")

    if file_type == "csv":
        try:
            df = pd.read_csv(path, encoding="utf-8", low_memory=False)
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="latin-1", low_memory=False)
    elif file_type == "xlsx":
        df = pd.read_excel(path, engine="openpyxl")
    elif file_type == "xls":
        df = pd.read_excel(path, engine="xlrd")
    else:
        raise ValueError(f"Unsupported dataset type: {file_type}")

    # Normalize column names safely as stripped strings
    df.columns = [str(c).strip() if str(c).strip() else f"column_{i}" for i, c in enumerate(df.columns)]
    return df


def extract_preview_and_schema(df: pd.DataFrame, max_preview: int = 25) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Return column schema metadata and JSON-safe preview rows."""
    schema: List[Dict[str, Any]] = []
    for col in df.columns:
        series = df[col]
        if pd.api.types.is_bool_dtype(series):
            role = "boolean"
        elif pd.api.types.is_numeric_dtype(series):
            role = "numeric"
        elif pd.api.types.is_datetime64_any_dtype(series):
            role = "datetime"
        else:
            role = "categorical"

        schema.append(
            {
                "name": str(col),
                "dtype": str(series.dtype),
                "role": role,
                "non_null": int(series.notna().sum()),
                "missing": int(series.isna().sum()),
                "unique": int(series.nunique(dropna=True)),
            }
        )

    preview: List[Dict[str, Any]] = []
    for _, row in df.head(max_preview).iterrows():
        preview.append({str(col): _safe_cell(row[col]) for col in df.columns})

    return schema, preview


def analyze_dataframe(df: pd.DataFrame, filename: str = "dataset") -> Dict[str, Any]:
    """Perform comprehensive exploratory data analysis and build Recharts visualization data."""
    row_count = int(len(df))
    col_count = int(len(df.columns))
    duplicate_count = int(df.duplicated().sum()) if row_count > 0 else 0

    column_info: List[Dict[str, Any]] = []
    missing_by_column: Dict[str, Any] = {}
    missingness_chart: List[Dict[str, Any]] = []
    descriptive_stats: Dict[str, Any] = {"numeric": {}, "categorical": {}}
    quality_issues: List[str] = []
    observations: List[str] = []

    if row_count == 0 or col_count == 0:
        quality_issues.append("Dataset contains zero rows or columns; statistical profiling skipped.")
        return {
            "summary": f"Dataset '{filename}' has {row_count} rows and {col_count} columns.",
            "column_info": [],
            "missing_value_report": {"total_missing_cells": 0, "missing_percentage": 0.0, "by_column": {}},
            "duplicate_count": 0,
            "descriptive_stats": descriptive_stats,
            "correlation_matrix": {},
            "data_quality_issues": quality_issues,
            "chart_data": {"missingness_chart": [], "distributions": [], "categorical_breakdowns": [], "scatter_pairs": [], "correlation_bars": []},
            "observations": ["Upload a non-empty dataset to generate quantitative metrics."],
        }

    total_cells = row_count * col_count
    total_missing = int(df.isna().sum().sum())
    total_missing_pct = round((total_missing / total_cells) * 100, 2) if total_cells else 0.0

    numeric_cols: List[str] = []
    categorical_cols: List[str] = []

    for col in df.columns:
        series = df[col]
        missing_cnt = int(series.isna().sum())
        non_null_cnt = row_count - missing_cnt
        missing_pct = round((missing_cnt / row_count) * 100, 2)
        unique_cnt = int(series.nunique(dropna=True))
        samples = [_safe_cell(v) for v in series.dropna().head(3).tolist()]

        is_bool = pd.api.types.is_bool_dtype(series)
        is_num = pd.api.types.is_numeric_dtype(series) and not is_bool
        role = "boolean" if is_bool else ("numeric" if is_num else "categorical")

        column_info.append(
            {
                "name": col,
                "dtype": str(series.dtype),
                "role": role,
                "non_null_count": non_null_cnt,
                "missing_count": missing_cnt,
                "missing_pct": missing_pct,
                "unique_count": unique_cnt,
                "sample_values": samples,
            }
        )
        missing_by_column[col] = {"missing_count": missing_cnt, "missing_pct": missing_pct}
        missingness_chart.append(
            {
                "column": col[:22],
                "missing": missing_cnt,
                "complete": non_null_cnt,
                "missing_pct": missing_pct,
            }
        )

        if missing_pct >= 20.0:
            quality_issues.append(f"Column '{col}' has high missingness ({missing_pct}% missing values).")
        elif missing_cnt > 0:
            quality_issues.append(f"Column '{col}' contains {missing_cnt} missing value(s) ({missing_pct}%).")

        if unique_cnt <= 1 and non_null_cnt > 0:
            quality_issues.append(f"Column '{col}' is constant (only {unique_cnt} unique value), offering no variance.")

        if is_num:
            clean = series.dropna().astype(float)
            if len(clean) > 0:
                numeric_cols.append(col)
                q25 = float(clean.quantile(0.25))
                q75 = float(clean.quantile(0.75))
                iqr = q75 - q25
                lower_fence = q25 - 1.5 * iqr
                upper_fence = q75 + 1.5 * iqr
                outliers = int(((clean < lower_fence) | (clean > upper_fence)).sum()) if iqr > 0 else 0
                skew_val = _safe_float(clean.skew()) if len(clean) >= 3 else None

                descriptive_stats["numeric"][col] = {
                    "count": int(len(clean)),
                    "mean": _safe_float(clean.mean()),
                    "median": _safe_float(clean.median()),
                    "std": _safe_float(clean.std(ddof=1)) if len(clean) > 1 else 0.0,
                    "min": _safe_float(clean.min()),
                    "q25": _safe_float(q25),
                    "q75": _safe_float(q75),
                    "max": _safe_float(clean.max()),
                    "iqr": _safe_float(iqr),
                    "skewness": skew_val,
                    "outlier_count": outliers,
                }
                if outliers > 0 and (outliers / len(clean)) > 0.05:
                    quality_issues.append(
                        f"Numeric variable '{col}' has {outliers} potential IQR outlier(s) ({round(outliers / len(clean) * 100, 1)}%)."
                    )
                if skew_val is not None and abs(skew_val) > 1.5:
                    observations.append(
                        f"'{col}' exhibits notable skewness ({skew_val}); non-parametric tests or log-transformation should be considered."
                    )
        else:
            categorical_cols.append(col)
            vc = series.dropna().astype(str).value_counts()
            top_5 = [{"value": str(k), "count": int(v)} for k, v in vc.head(5).items()]
            descriptive_stats["categorical"][col] = {
                "count": non_null_cnt,
                "unique": unique_cnt,
                "top_value": top_5[0]["value"] if top_5 else None,
                "top_freq": top_5[0]["count"] if top_5 else 0,
                "top_5": top_5,
            }

    if duplicate_count > 0:
        quality_issues.append(
            f"Detected {duplicate_count} exact duplicate row(s) ({round(duplicate_count / row_count * 100, 2)}% of records)."
        )
    if row_count < 30:
        quality_issues.append(
            f"Small sample size (n={row_count}): statistical power may be limited for parametric inference."
        )

    # Correlation matrix for numeric columns
    correlation_matrix: Dict[str, Dict[str, float | None]] = {}
    correlation_bars: List[Dict[str, Any]] = []
    scatter_pairs: List[Dict[str, Any]] = []

    if len(numeric_cols) >= 2:
        num_df = df[numeric_cols[:12]].apply(pd.to_numeric, errors="coerce")
        corr_df = num_df.corr(method="pearson")
        for c1 in corr_df.columns:
            correlation_matrix[c1] = {c2: _safe_float(corr_df.loc[c1, c2]) for c2 in corr_df.columns}

        pair_candidates: List[Tuple[str, str, float]] = []
        cols_list = list(corr_df.columns)
        for i in range(len(cols_list)):
            for j in range(i + 1, len(cols_list)):
                r_val = _safe_float(corr_df.iloc[i, j])
                if r_val is not None:
                    pair_candidates.append((cols_list[i], cols_list[j], r_val))

        pair_candidates.sort(key=lambda t: abs(t[2]), reverse=True)
        for x_col, y_col, r_val in pair_candidates[:8]:
            correlation_bars.append({"pair": f"{x_col} vs {y_col}", "r": r_val, "abs_r": round(abs(r_val), 4)})

        for x_col, y_col, r_val in pair_candidates[:2]:
            pair_df = df[[x_col, y_col]].dropna().head(150)
            pts = [{"x": _safe_float(r[x_col]), "y": _safe_float(r[y_col])} for _, r in pair_df.iterrows()]
            pts = [p for p in pts if p["x"] is not None and p["y"] is not None]
            if pts:
                scatter_pairs.append({"x_col": x_col, "y_col": y_col, "correlation": r_val, "points": pts})

        if pair_candidates:
            top_x, top_y, top_r = pair_candidates[0]
            strength = "strong" if abs(top_r) >= 0.7 else ("moderate" if abs(top_r) >= 0.4 else "weak")
            observations.append(
                f"Strongest linear relationship observed between '{top_x}' and '{top_y}' (Pearson r = {top_r}, {strength})."
            )

    # Distributions (histograms) for up to 6 numeric columns
    distributions: List[Dict[str, Any]] = []
    for col in numeric_cols[:6]:
        clean = df[col].dropna().astype(float)
        if len(clean) >= 2 and clean.nunique() > 1:
            counts, edges = np.histogram(clean, bins=min(10, max(3, int(clean.nunique()))))
            bins = []
            for idx, cnt in enumerate(counts):
                bins.append({"bin": f"{edges[idx]:.2f}-{edges[idx + 1]:.2f}", "count": int(cnt)})
            distributions.append({"column": col, "bins": bins})

    # Categorical breakdowns for up to 4 categorical columns
    categorical_breakdowns: List[Dict[str, Any]] = []
    for col in categorical_cols[:4]:
        vc = df[col].dropna().astype(str).value_counts().head(8)
        if len(vc) > 0:
            categorical_breakdowns.append(
                {
                    "column": col,
                    "categories": [{"name": str(k)[:24], "count": int(v)} for k, v in vc.items()],
                }
            )

    if not observations:
        observations.append(
            f"Profiled {row_count} observations across {len(numeric_cols)} numeric and {len(categorical_cols)} categorical variables."
        )
    if total_missing == 0 and duplicate_count == 0:
        observations.append("Dataset has complete cases with zero missing cells and zero duplicate rows.")

    summary = (
        f"Dataset '{filename}' contains {row_count} records and {col_count} columns "
        f"({len(numeric_cols)} numeric, {len(categorical_cols)} categorical/other). "
        f"Overall missingness is {total_missing_pct}% ({total_missing} cells) with {duplicate_count} duplicate row(s)."
    )

    return {
        "summary": summary,
        "column_info": column_info,
        "missing_value_report": {
            "total_missing_cells": total_missing,
            "missing_percentage": total_missing_pct,
            "by_column": missing_by_column,
        },
        "duplicate_count": duplicate_count,
        "descriptive_stats": descriptive_stats,
        "correlation_matrix": correlation_matrix,
        "data_quality_issues": quality_issues,
        "chart_data": {
            "missingness_chart": missingness_chart,
            "distributions": distributions,
            "categorical_breakdowns": categorical_breakdowns,
            "scatter_pairs": scatter_pairs,
            "correlation_bars": correlation_bars,
        },
        "observations": observations,
    }
