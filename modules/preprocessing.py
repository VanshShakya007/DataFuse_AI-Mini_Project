"""
preprocessing.py  (Data cleaning and preprocessing)
---------------------------------------------------
Every function takes a DataFrame and returns a NEW DataFrame plus a short
message describing what was done. The original dataset is never touched.
"""
import pandas as pd
from sklearn.preprocessing import MinMaxScaler, StandardScaler

from modules.profiling import split_columns


def remove_duplicates(df):
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    return df, f"Removed {before - len(df)} duplicate rows."


def fill_missing(df, numeric_strategy="none", categorical_strategy="none"):
    """Fill missing values. numeric: mean/median/mode, categorical: mode."""
    df = df.copy()
    numeric, categorical, _ = split_columns(df)
    messages = []

    if numeric_strategy in ("mean", "median", "mode"):
        filled = 0
        for column in numeric:
            count = int(df[column].isna().sum())
            if count == 0:
                continue
            if numeric_strategy == "mean":
                value = df[column].mean()
            elif numeric_strategy == "median":
                value = df[column].median()
            else:
                modes = df[column].mode()
                value = modes.iloc[0] if len(modes) else None
            if value is None or pd.isna(value):
                continue  # column is completely empty
            df[column] = df[column].fillna(value)
            filled += count
        messages.append(f"Filled {filled} missing numerical values using {numeric_strategy}.")

    if categorical_strategy == "mode":
        filled = 0
        for column in categorical:
            count = int(df[column].isna().sum())
            if count == 0:
                continue
            modes = df[column].mode()
            if len(modes) == 0:
                continue
            df[column] = df[column].fillna(modes.iloc[0])
            filled += count
        messages.append(f"Filled {filled} missing categorical values using mode.")
    return df, messages


def detect_outliers(df):
    """IQR method: a value is an outlier if it is below Q1-1.5*IQR or above Q3+1.5*IQR."""
    numeric, _, _ = split_columns(df)
    result = []
    for column in numeric:
        series = df[column].dropna()
        if series.nunique() <= 2:        # skip binary / constant columns (e.g. 0/1 encoded)
            continue
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        count = int(((df[column] < lower) | (df[column] > upper)).sum())
        result.append({"column": column, "lower": float(lower), "upper": float(upper),
                       "outliers": count,
                       "percent": round(count / len(df) * 100, 2) if len(df) else 0})
    return result


def handle_outliers(df, mode):
    """mode='remove' drops rows with outliers, mode='cap' clips values to the IQR limits."""
    df = df.copy()
    info = detect_outliers(df)
    if mode == "remove":
        mask = pd.Series(False, index=df.index)
        for item in info:
            mask |= (df[item["column"]] < item["lower"]) | (df[item["column"]] > item["upper"])
        removed = int(mask.sum())
        df = df[~mask].reset_index(drop=True)
        return df, f"Removed {removed} rows that contained outliers (IQR method)."
    capped = 0
    for item in info:
        column = item["column"]
        capped += int(((df[column] < item["lower"]) | (df[column] > item["upper"])).sum())
        df[column] = df[column].clip(item["lower"], item["upper"])
    return df, f"Capped {capped} outlier values to the IQR limits."


def one_hot_encode(df, columns, drop_first=False):
    columns = [c for c in columns if c in df.columns]
    if not columns:
        return df, None
    new_columns = sum(int(df[c].nunique(dropna=True)) for c in columns)
    if new_columns > 300:
        raise ValueError(f"One-hot encoding would create about {new_columns} new columns. "
                         "Please choose columns with fewer unique values.")
    before = df.shape[1]
    df = pd.get_dummies(df, columns=columns, drop_first=drop_first, dtype=int)
    return df, (f"One-hot encoded {len(columns)} column(s): {df.shape[1] - before + len(columns)} "
                f"new columns created.")


def scale_columns(df, method, columns):
    numeric, _, _ = split_columns(df)
    columns = [c for c in columns if c in numeric]
    if not columns:
        return df, None
    df = df.copy()
    scaler = StandardScaler() if method == "standard" else MinMaxScaler()
    df[columns] = scaler.fit_transform(df[columns])
    name = "StandardScaler" if method == "standard" else "MinMaxScaler"
    return df, f"Scaled {len(columns)} numerical column(s) using {name}."


def apply_preprocessing(df, options):
    """
    Run all chosen operations in a fixed, sensible order:
    duplicates -> missing values -> outliers -> encoding -> scaling.
    """
    messages = []

    if options.get("remove_duplicates"):
        df, message = remove_duplicates(df)
        messages.append(message)

    if options.get("numeric_missing", "none") != "none" or options.get("categorical_missing", "none") != "none":
        df, msgs = fill_missing(df, options.get("numeric_missing", "none"),
                                options.get("categorical_missing", "none"))
        messages += msgs

    if options.get("outlier_mode") in ("remove", "cap"):
        df, message = handle_outliers(df, options["outlier_mode"])
        messages.append(message)

    if options.get("encode_columns"):
        df, message = one_hot_encode(df, options["encode_columns"], bool(options.get("drop_first")))
        if message:
            messages.append(message)

    if options.get("scaling") in ("standard", "minmax"):
        df, message = scale_columns(df, options["scaling"], options.get("scale_columns", []))
        if message:
            messages.append(message)

    if not messages:
        raise ValueError("Please select at least one operation (and the columns it should use).")
    return df, messages
