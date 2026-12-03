"""
ml_recommendation.py  (Machine learning recommendations)
--------------------------------------------------------
1. Decide if the target column means classification or regression.
2. Recommend simple algorithms and explain why they may suit the data.
3. (Optional) Run a quick train/test experiment so the user sees real scores.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from modules.profiling import find_correlated_pairs, split_columns


def detect_problem_type(df, target):
    """Return (problem_type, explanation)."""
    series = df[target].dropna()
    if series.empty:
        raise ValueError("The target column has no values.")
    unique = int(series.nunique())
    if unique < 2:
        raise ValueError("The target column has only one unique value, so nothing can be predicted.")
    if pd.api.types.is_datetime64_any_dtype(series):
        raise ValueError("A date column cannot be used as target. Extract day/month/year first.")

    numeric = pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)
    if not numeric:
        return "classification", f"The target is categorical with {unique} different classes."
    whole_numbers = bool((series == series.round()).all())
    if whole_numbers and unique <= 10:
        return "classification", (f"The target is numeric but has only {unique} whole-number values, "
                                  "so it behaves like class labels.")
    return "regression", f"The target is numeric with {unique} different values, so a continuous value is predicted."


def recommend(df, target):
    if target not in df.columns:
        raise ValueError("Please select a valid target column.")
    problem_type, reason = detect_problem_type(df, target)

    features = df.drop(columns=[target])
    rows = int(df[target].notna().sum())
    n_features = features.shape[1]
    numeric, categorical, dates = split_columns(features)
    correlated = find_correlated_pairs(features, 0.9)

    # ---- data readiness warnings ----
    warnings = []
    if df[target].isna().any():
        warnings.append(f"{int(df[target].isna().sum())} rows have a missing target and will be ignored.")
    if int(features.isna().sum().sum()) > 0:
        warnings.append("Some feature columns still have missing values. Fill them in the Preprocessing section.")
    if categorical:
        warnings.append(f"{len(categorical)} categorical feature column(s) should be one-hot encoded before training.")
    if dates:
        warnings.append("Date columns should be converted to day/month/year features.")
    if rows < 100:
        warnings.append("The dataset is very small; results will be unreliable.")
    if problem_type == "classification":
        shares = df[target].value_counts(normalize=True)
        if len(shares) > 20:
            warnings.append(f"The target has {len(shares)} classes; check that this is really the column you want to predict.")
        elif shares.min() < 0.2:
            warnings.append("The classes are imbalanced (one class has less than 20% of the rows). "
                            "Accuracy alone may be misleading.")

    # ---- recommendations ----
    if problem_type == "classification":
        recs = [
            {"algorithm": "Logistic Regression",
             "fit": "Recommended" if rows < 50000 else "Good option",
             "why": "A fast and simple baseline that works well when classes can be separated by a straight boundary. "
                    "It also gives class probabilities and is easy to explain.",
             "note": "Scale the features first."},
            {"algorithm": "Decision Tree",
             "fit": "Use with caution" if rows < 100 else "Good option",
             "why": "Easy to read as if-else rules, handles non-linear patterns and does not need scaling.",
             "note": "Can overfit; limit the tree depth."},
            {"algorithm": "Random Forest",
             "fit": "Recommended" if rows >= 100 else "Good option",
             "why": "Many trees voting together give high accuracy on most tabular datasets and reduce overfitting.",
             "note": "Slower on very large data and harder to explain."},
            {"algorithm": "KNN",
             "fit": "Good option" if rows <= 10000 and n_features <= 30 else "Use with caution",
             "why": "Classifies a row by looking at its closest neighbours; no training step and very intuitive.",
             "note": "Needs scaled features and becomes slow with many rows or columns."},
        ]
    else:
        linear_fit = "Good option" if correlated else "Recommended"
        linear_note = ("Some features are highly correlated; drop one of each pair."
                       if correlated else "Sensitive to outliers; scale the features.")
        recs = [
            {"algorithm": "Linear Regression", "fit": linear_fit,
             "why": "A simple baseline that works well when the target changes roughly in a straight line with the features. "
                    "Coefficients show each feature's effect.",
             "note": linear_note},
            {"algorithm": "Decision Tree Regressor",
             "fit": "Use with caution" if rows < 100 else "Good option",
             "why": "Captures non-linear relationships and needs no scaling.",
             "note": "Can overfit; limit the tree depth."},
            {"algorithm": "Random Forest Regressor",
             "fit": "Recommended" if rows >= 100 else "Good option",
             "why": "Averages many trees, which gives stable predictions and handles non-linear patterns and outliers well.",
             "note": "Slower on very large data and harder to explain."},
        ]

    return {"problem_type": problem_type, "reason": reason, "rows_used": rows,
            "features": n_features, "warnings": warnings, "recommendations": recs}


def _prepare_features(df, target):
    """Turn the data into a purely numerical table so scikit-learn can use it."""
    data = df.dropna(subset=[target])
    if len(data) > 5000:
        data = data.sample(5000, random_state=42)
    y = data[target]
    X = data.drop(columns=[target])
    X = X.drop(columns=[c for c in X.columns if pd.api.types.is_datetime64_any_dtype(X[c])])
    _, categorical, _ = split_columns(X)
    X = X.drop(columns=[c for c in categorical if X[c].nunique() > 30])   # skip free-text columns
    X = pd.get_dummies(X, dtype=float).astype(float)
    X = X.dropna(axis=1, how="all")
    X = X.fillna(X.median())
    if X.shape[1] == 0:
        raise ValueError("There are no usable feature columns for a quick test.")
    return X, y


def quick_test(df, target, problem_type):
    """Train the recommended models on 80% of the data and score them on the other 20%."""
    X, y = _prepare_features(df, target)
    if len(X) < 20:
        raise ValueError("At least 20 rows with a target value are needed for a quick test.")

    if problem_type == "classification":
        y = y.astype(str)
        stratify = y if y.value_counts().min() >= 2 else None
        models = {
            "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
            "Decision Tree": DecisionTreeClassifier(random_state=42),
            "Random Forest": RandomForestClassifier(n_estimators=100, random_state=42),
            "KNN": make_pipeline(StandardScaler(), KNeighborsClassifier()),
        }
    else:
        stratify = None
        models = {
            "Linear Regression": LinearRegression(),
            "Decision Tree Regressor": DecisionTreeRegressor(random_state=42),
            "Random Forest Regressor": RandomForestRegressor(n_estimators=100, random_state=42),
        }

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=stratify)

    results = []
    for name, model in models.items():
        try:
            model.fit(X_train, y_train)
            predicted = model.predict(X_test)
            if problem_type == "classification":
                metrics = {"Accuracy": round(float(accuracy_score(y_test, predicted)), 4),
                           "F1 (weighted)": round(float(f1_score(y_test, predicted, average="weighted")), 4)}
            else:
                metrics = {"R2": round(float(r2_score(y_test, predicted)), 4),
                           "RMSE": round(float(np.sqrt(mean_squared_error(y_test, predicted))), 4)}
            results.append({"algorithm": name, "metrics": metrics})
        except Exception as error:
            results.append({"algorithm": name, "error": str(error)})
    return {"train_rows": len(X_train), "test_rows": len(X_test), "features_used": X.shape[1],
            "results": results}
