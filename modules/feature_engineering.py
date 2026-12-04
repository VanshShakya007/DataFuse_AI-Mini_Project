"""
feature_engineering.py  (Simple feature engineering)
----------------------------------------------------
Date parts, new numerical features, constant columns, correlated columns.
Every function returns (new_dataframe, message).
"""
import warnings

import numpy as np
import pandas as pd

from modules.profiling import (find_constant_columns, find_correlated_pairs, split_columns)


def _to_datetime(series):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pd.to_datetime(series, errors="coerce")


def find_date_columns(df):
    """Real datetime columns + text columns where at least 80% of values look like dates."""
    found = []
    for column in df.columns:
        series = df[column]
        if pd.api.types.is_datetime64_any_dtype(series):
            found.append(column)
        elif not pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            sample = series.dropna().astype(str).head(200)
            if len(sample) and _to_datetime(sample).notna().mean() >= 0.8:
                found.append(column)
    return found


def extract_date_parts(df, columns, parts):
    columns = [c for c in columns if c in df.columns]
    parts = [p for p in parts if p in ("day", "month", "year")]
    if not columns or not parts:
        raise ValueError("Select at least one date column and one part (day, month, year).")
    df = df.copy()
    created = []
    for column in columns:
        dates = _to_datetime(df[column])
        for part in parts:
            values = getattr(dates.dt, part)
            if not values.isna().any():
                values = values.astype(int)
            name = f"{column}_{part}"
            while name in df.columns:
                name += "_new"
            df[name] = values
            created.append(name)
    return df, f"Created date features: {', '.join(created)}."


def create_feature(df, column_a, operation, column_b=None, new_name=None):
    numeric, _, _ = split_columns(df)
    if column_a not in numeric:
        raise ValueError("Please select a numerical column for 'Column A'.")
    a = df[column_a]
    two_column_ops = {"add": "+", "subtract": "-", "multiply": "*", "divide": "/"}
    if operation in two_column_ops:
        if column_b not in numeric:
            raise ValueError("Please select a numerical column for 'Column B'.")
        b = df[column_b]
        if operation == "add":
            result = a + b
        elif operation == "subtract":
            result = a - b
        elif operation == "multiply":
            result = a * b
        else:
            result = (a / b).replace([np.inf, -np.inf], np.nan)
        default_name = f"{column_a}_{operation}_{column_b}"
    elif operation == "square":
        result, default_name = a ** 2, f"{column_a}_squared"
    elif operation == "log1p":
        with np.errstate(invalid="ignore", divide="ignore"):
            result = np.log1p(a.where(a > -1))
        default_name = f"{column_a}_log"
    else:
        raise ValueError("Unknown operation.")

    name = (new_name or "").strip() or default_name
    if name in df.columns:
        raise ValueError(f"A column named '{name}' already exists. Please use a different name.")
    df = df.copy()
    df[name] = result
    return df, f"Created new feature '{name}'."


def drop_constant_columns(df):
    constants = find_constant_columns(df)
    if not constants:
        raise ValueError("There are no constant columns to drop.")
    return df.drop(columns=constants), f"Dropped constant columns: {', '.join(constants)}."


def drop_correlated_columns(df, threshold):
    pairs = find_correlated_pairs(df, threshold)
    if not pairs:
        raise ValueError("No highly correlated column pairs were found for this threshold.")
    to_drop = []
    for pair in pairs:                       # drop the second column of each pair
        if pair["column_a"] in to_drop or pair["column_b"] in to_drop:
            continue
        to_drop.append(pair["column_b"])
    return df.drop(columns=to_drop), f"Dropped correlated columns: {', '.join(to_drop)}."


def feature_info(df, threshold=0.9):
    return {"date_columns": find_date_columns(df),
            "constant_columns": find_constant_columns(df),
            "correlated_pairs": find_correlated_pairs(df, threshold)}
