"""
app.py  (Flask backend - the "controller" of DataFuse AI)
---------------------------------------------------------
Each @app.route function below is one URL that the browser (script.js) calls.
The heavy work is done by the modules in the /modules folder.

The uploaded dataset is kept in the global dictionary STATE:
    STATE["original"]  -> the dataset exactly as uploaded (never changed)
    STATE["processed"] -> a copy on which all cleaning operations are applied
This is fine for a local, single-user college project (no database needed).
"""
import os

import pandas as pd
from flask import Flask, Response, jsonify, redirect, render_template, request, send_file
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge
from werkzeug.utils import secure_filename

from modules import (eda, feature_engineering, file_handler, ml_recommendation,
                     preprocessing, profiling)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
OUTPUT_FOLDER = os.path.join(BASE_DIR, "outputs")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024   # 50 MB upload limit

STATE = {"filename": None, "extension": None, "sheet": None,
         "original": None, "processed": None, "history": []}


# ------------------------------------------------------------------ helpers
def get_dataframe(version="processed"):
    """Return the original or processed DataFrame, or raise a friendly error."""
    if STATE["original"] is None:
        raise ValueError("Please upload a dataset first.")
    return STATE["original"] if version == "original" else STATE["processed"]


def json_response(data):
    return jsonify(profiling.make_json_safe(data))


def download_base_name():
    name = secure_filename(os.path.splitext(STATE["filename"] or "")[0])
    return name or "dataset"


# ---------------------------------------------------------- error handlers
@app.errorhandler(ValueError)
def handle_value_error(error):
    return jsonify({"error": str(error)}), 400


@app.errorhandler(RequestEntityTooLarge)
def handle_too_large(error):
    return jsonify({"error": "The file is too large. The maximum size is 50 MB."}), 413


@app.errorhandler(Exception)
def handle_any_error(error):
    if isinstance(error, HTTPException):
        return jsonify({"error": error.description}), error.code
    app.logger.exception(error)
    return jsonify({"error": "Something went wrong while processing the data: " + str(error)}), 500


# ------------------------------------------------------------------- pages
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/plotly.js")
def plotly_js():
    """Serve plotly.js from the installed plotly package, so charts also work offline."""
    try:
        from plotly.offline import get_plotlyjs
    except ImportError:
        return redirect("https://cdn.plot.ly/plotly-2.35.2.min.js")
    return Response(get_plotlyjs(), mimetype="application/javascript")


# ------------------------------------------------------------ upload/status
@app.route("/api/upload", methods=["POST"])
def upload():
    file = request.files.get("file")
    if file is None or file.filename == "":
        raise ValueError("Please choose a file to upload.")

    extension = file_handler.get_extension(file.filename)
    if extension not in file_handler.ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file type. Please upload a .csv, .xlsx, .xls, .json, .tsv or .txt file.")

    safe_name = secure_filename(file.filename)
    if "." not in safe_name:                      # e.g. file names with non-English letters
        safe_name = "dataset." + extension
    path = os.path.join(UPLOAD_FOLDER, safe_name)
    file.save(path)

    sheet = request.form.get("sheet") or None
    if extension in ("xlsx", "xls"):
        sheets = file_handler.get_excel_sheets(path)
        if sheet is None and len(sheets) > 1:
            return jsonify({"needs_sheet": True, "sheets": sheets})
        if sheet is not None and sheet not in sheets:
            raise ValueError("The selected worksheet was not found in this file.")
        sheet = sheet or sheets[0]

    df = file_handler.load_dataframe(path, extension, sheet)
    STATE.update({"filename": file.filename, "extension": extension, "sheet": sheet,
                  "original": df, "processed": df.copy(), "history": []})
    return json_response({"filename": file.filename, "rows": df.shape[0], "cols": df.shape[1]})


@app.route("/api/status")
def status():
    if STATE["original"] is None:
        return jsonify({"loaded": False})
    return json_response({
        "loaded": True, "filename": STATE["filename"], "extension": STATE["extension"],
        "sheet": STATE["sheet"],
        "original_rows": STATE["original"].shape[0], "original_cols": STATE["original"].shape[1],
        "processed_rows": STATE["processed"].shape[0], "processed_cols": STATE["processed"].shape[1],
        "history": STATE["history"]})


@app.route("/api/preview")
def preview():
    df = get_dataframe(request.args.get("version", "processed"))
    rows = min(max(request.args.get("rows", 10, type=int), 1), 100)
    return json_response(profiling.preview_data(df, rows))


@app.route("/api/columns")
def columns():
    df = get_dataframe(request.args.get("version", "processed"))
    numeric, categorical, dates = profiling.split_columns(df)
    return json_response({"all": list(df.columns), "numeric": numeric,
                          "categorical": categorical, "datetime": dates})


# --------------------------------------------------------------- profiling
@app.route("/api/profile")
def profile():
    df = get_dataframe(request.args.get("version", "processed"))
    return json_response(profiling.profile_dataframe(df))


# --------------------------------------------------------------------- EDA
@app.route("/api/chart", methods=["POST"])
def chart():
    body = request.get_json(silent=True) or {}
    df = get_dataframe(body.get("version", "processed"))
    figure = eda.build_chart(df, body.get("chart_type"), body.get("x"), body.get("y"),
                             body.get("color"), body.get("bins", 20))
    return json_response(figure)


# ----------------------------------------------------------- preprocessing
@app.route("/api/outliers")
def outliers():
    df = get_dataframe(request.args.get("version", "processed"))
    return json_response({"outliers": preprocessing.detect_outliers(df)})


@app.route("/api/preprocess", methods=["POST"])
def preprocess():
    df = get_dataframe("processed")
    options = request.get_json(silent=True) or {}
    new_df, messages = preprocessing.apply_preprocessing(df, options)
    STATE["processed"] = new_df
    STATE["history"].extend(messages)
    return json_response({"messages": messages, "rows": new_df.shape[0], "cols": new_df.shape[1]})


@app.route("/api/reset", methods=["POST"])
def reset():
    get_dataframe("original")
    STATE["processed"] = STATE["original"].copy()
    STATE["history"] = []
    return json_response({"message": "The processed copy was reset to the original dataset."})


# ------------------------------------------------------ feature engineering
@app.route("/api/feature-info")
def feature_info():
    df = get_dataframe(request.args.get("version", "processed"))
    try:
        threshold = float(request.args.get("threshold", 0.9))
    except ValueError:
        raise ValueError("The correlation threshold must be a number between 0 and 1.")
    if not 0 < threshold <= 1:
        raise ValueError("The correlation threshold must be between 0 and 1.")
    return json_response(feature_engineering.feature_info(df, threshold))


@app.route("/api/features", methods=["POST"])
def features():
    df = get_dataframe("processed")
    body = request.get_json(silent=True) or {}
    action = body.get("action")

    if action == "dates":
        new_df, message = feature_engineering.extract_date_parts(
            df, body.get("columns", []), body.get("parts", []))
    elif action == "new_feature":
        new_df, message = feature_engineering.create_feature(
            df, body.get("column_a"), body.get("operation"), body.get("column_b"), body.get("new_name"))
    elif action == "drop_constant":
        new_df, message = feature_engineering.drop_constant_columns(df)
    elif action == "drop_correlated":
        try:
            threshold = float(body.get("threshold", 0.9))
        except (TypeError, ValueError):
            raise ValueError("The correlation threshold must be a number between 0 and 1.")
        new_df, message = feature_engineering.drop_correlated_columns(df, threshold)
    else:
        raise ValueError("Unknown feature engineering action.")

    STATE["processed"] = new_df
    STATE["history"].append(message)
    return json_response({"message": message, "rows": new_df.shape[0], "cols": new_df.shape[1]})


# --------------------------------------------------------- ML recommendation
@app.route("/api/ml", methods=["POST"])
def ml():
    body = request.get_json(silent=True) or {}
    df = get_dataframe(body.get("version", "processed"))
    target = body.get("target")
    result = ml_recommendation.recommend(df, target)
    if body.get("run_test"):
        result["quick_test"] = ml_recommendation.quick_test(df, target, result["problem_type"])
    return json_response(result)


# ---------------------------------------------------------------- downloads
@app.route("/download/csv")
def download_csv():
    df = get_dataframe("processed")
    path = os.path.join(OUTPUT_FOLDER, f"cleaned_{download_base_name()}.csv")
    df.to_csv(path, index=False)
    return send_file(path, as_attachment=True)


@app.route("/download/excel")
def download_excel():
    df = get_dataframe("processed")
    path = os.path.join(OUTPUT_FOLDER, f"cleaned_{download_base_name()}.xlsx")
    df.to_excel(path, index=False, engine="openpyxl")
    return send_file(path, as_attachment=True)


@app.route("/download/report")
def download_report():
    get_dataframe("processed")
    text = profiling.generate_report(STATE["filename"], STATE["original"],
                                     STATE["processed"], STATE["history"])
    path = os.path.join(OUTPUT_FOLDER, f"report_{download_base_name()}.txt")
    with open(path, "w", encoding="utf-8") as file:
        file.write(text)
    return send_file(path, as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
