"""
profiling.py  (Data profiling)
------------------------------
Calculates real statistics from the DataFrame: missing values, duplicates,
data types, unique values, mean/median/min/max/std, constant columns, and
highly correlated columns. Also contains small helper functions that other
modules reuse.
"""
import json
import math
from datetime import datetime

import numpy as np
import pandas as pd


def make_json_safe(obj):
    """Convert numpy numbers and NaN into normal Python values so Flask can send them as JSON."""
    if isinstance(obj, dict):
        return {str(k): make_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [make_json_safe(v) for v in obj]
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        value = float(obj)
        return None if (math.isnan(value) or math.isinf(value)) else value
    if isinstance(obj, pd.Timestamp):
        return str(obj)
    return obj


def split_columns(df):
    """Return three lists: numeric columns, categorical columns, datetime columns."""
    numeric, categorical, dates = [], [], []
    for column in df.columns:
        series = df[column]
        if pd.api.types.is_bool_dtype(series):
            categorical.append(column)
        elif pd.api.types.is_numeric_dtype(series):
            numeric.append(column)
        elif pd.api.types.is_datetime64_any_dtype(series):
            dates.append(column)
        else:
            categorical.append(column)
    return numeric, categorical, dates


def find_constant_columns(df):
    """Columns that have at most one unique value (they give no information)."""
    return [c for c in df.columns if df[c].nunique(dropna=True) <= 1]


def find_correlated_pairs(df, threshold=0.9):
    """Pairs of numeric columns whose absolute correlation is >= threshold."""
    numeric, _, _ = split_columns(df)
    numeric = [c for c in numeric if df[c].nunique(dropna=True) > 1]
    if len(numeric) < 2:
        return []
    corr = df[numeric].corr().abs()
    pairs = []
    for i in range(len(numeric)):
        for j in range(i + 1, len(numeric)):
            value = corr.iloc[i, j]
            if pd.notna(value) and value >= threshold:
                pairs.append({"column_a": numeric[i], "column_b": numeric[j],
                              "correlation": round(float(value), 4)})
    pairs.sort(key=lambda p: -p["correlation"])
    return pairs


def preview_data(df, rows=10):
    """First `rows` rows as {'columns': [...], 'rows': [[...], ...]} (NaN becomes null)."""
    part = json.loads(df.head(rows).to_json(orient="split", date_format="iso", index=False))
    return {"columns": part["columns"], "rows": part["data"]}


def profile_dataframe(df):
    """Main profiling function. Returns a dictionary with all profiling results."""
    numeric, categorical, dates = split_columns(df)
    n_rows, n_cols = df.shape
    missing = df.isna().sum()

    columns_info = []
    for column in df.columns:
        series = df[column]
        unique = int(series.nunique(dropna=True))
        if column in numeric:
            kind = "Numerical"
        elif column in dates:
            kind = "Date"
        else:
            kind = "Categorical"
        columns_info.append({
            "column": column,
            "kind": kind,
            "dtype": str(series.dtype),
            "missing": int(missing[column]),
            "missing_pct": round(float(missing[column]) / n_rows * 100, 2) if n_rows else 0,
            "unique": unique,
            "constant": unique <= 1,
        })

    numeric_stats = []
    for column in numeric:
        series = df[column]
        numeric_stats.append({
            "column": column,
            "mean": series.mean(), "median": series.median(),
            "min": series.min(), "max": series.max(), "std": series.std(),
        })

    categorical_stats = []
    for column in categorical:
        counts = df[column].value_counts()
        categorical_stats.append({
            "column": column,
            "unique": int(df[column].nunique(dropna=True)),
            "top": str(counts.index[0]) if len(counts) else None,
            "top_count": int(counts.iloc[0]) if len(counts) else 0,
        })

    total_missing = int(missing.sum())
    result = {
        "rows": n_rows,
        "columns": n_cols,
        "numeric_count": len(numeric),
        "categorical_count": len(categorical),
        "date_count": len(dates),
        "missing_cells": total_missing,
        "missing_cells_pct": round(total_missing / (n_rows * n_cols) * 100, 2) if n_rows and n_cols else 0,
        "duplicate_rows": int(df.duplicated().sum()),
        "constant_columns": find_constant_columns(df),
        "columns_info": columns_info,
        "numeric_stats": numeric_stats,
        "categorical_stats": categorical_stats,
    }
    return make_json_safe(result)


def generate_report(filename, original, processed, history):
    """Build the plain-text analysis report that the user can download."""
    def summary(df):
        return {
            "rows": df.shape[0], "cols": df.shape[1],
            "missing": int(df.isna().sum().sum()),
            "dups": int(df.duplicated().sum()),
            "const": len(find_constant_columns(df)),
        }

    before, after = summary(original), summary(processed)
    line = "=" * 70
    out = [line, "DATAFUSE AI - ANALYSIS REPORT", line,
           f"Generated on : {datetime.now().strftime('%Y-%m-%d %H:%M')}",
           f"Dataset file : {filename}", "",
           "1. DATASET OVERVIEW (original vs processed)", "-" * 70,
           f"{'':24}{'Original':>14}{'Processed':>14}",
           f"{'Rows':24}{before['rows']:>14}{after['rows']:>14}",
           f"{'Columns':24}{before['cols']:>14}{after['cols']:>14}",
           f"{'Missing cells':24}{before['missing']:>14}{after['missing']:>14}",
           f"{'Duplicate rows':24}{before['dups']:>14}{after['dups']:>14}",
           f"{'Constant columns':24}{before['const']:>14}{after['const']:>14}", "",
           "2. OPERATIONS APPLIED", "-" * 70]
    out += [f"  - {m}" for m in history] if history else ["  No operations applied yet."]

    out += ["", "3. COLUMN SUMMARY (processed dataset)", "-" * 70,
            f"{'Column':28}{'Type':12}{'Missing':>9}{'Unique':>9}"]
    for info in profile_dataframe(processed)["columns_info"]:
        out.append(f"{info['column'][:27]:28}{info['kind']:12}{info['missing']:>9}{info['unique']:>9}")

    stats = profile_dataframe(processed)["numeric_stats"]
    out += ["", "4. NUMERICAL STATISTICS (processed dataset)", "-" * 70,
            f"{'Column':20}{'Mean':>10}{'Median':>10}{'Min':>10}{'Max':>10}{'Std':>10}"]

    def num(v):
        return "-" if v is None else f"{v:.3f}"

    for s in stats:
        out.append(f"{s['column'][:19]:20}{num(s['mean']):>10}{num(s['median']):>10}"
                   f"{num(s['min']):>10}{num(s['max']):>10}{num(s['std']):>10}")
    if not stats:
        out.append("  No numerical columns.")

    out += ["", "5. HIGHLY CORRELATED COLUMNS (|r| >= 0.9, processed dataset)", "-" * 70]
    pairs = find_correlated_pairs(processed, 0.9)
    out += [f"  {p['column_a']}  <->  {p['column_b']}  (r = {p['correlation']})" for p in pairs] \
        if pairs else ["  None found."]
    out += ["", line, "End of report", line]
    return "\n".join(out)
