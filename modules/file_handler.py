"""
file_handler.py  (Reading uploaded files)
-----------------------------------------
Reads CSV, Excel, JSON, TSV and TXT files and converts them into a
Pandas DataFrame. After this step the rest of the project does not care
which file format the user uploaded.
"""
import json
import pandas as pd

ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls", "json", "tsv", "txt"}


def get_extension(filename):
    """Return the file extension in lowercase, e.g. 'csv'."""
    if "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()


def is_allowed(filename):
    return get_extension(filename) in ALLOWED_EXTENSIONS


def get_excel_sheets(path):
    """Return the list of worksheet names of an Excel file."""
    try:
        return pd.ExcelFile(path).sheet_names
    except ImportError:
        raise ValueError("Reading Excel files needs 'openpyxl' (.xlsx) or 'xlrd' (.xls). "
                         "Run: pip install -r requirements.txt")
    except Exception:
        raise ValueError("Could not open this Excel file. It may be corrupted or password protected.")


def _read_text_table(path, separator=None):
    """
    Read a text based table. separator=None means 'detect it automatically'
    (comma, semicolon, tab, pipe ...). We try UTF-8 first and then Latin-1.
    """
    last_error = None
    for encoding in ("utf-8", "latin-1"):
        try:
            if separator is None:
                return pd.read_csv(path, sep=None, engine="python", encoding=encoding)
            return pd.read_csv(path, sep=separator, encoding=encoding)
        except UnicodeDecodeError as error:
            last_error = error
    raise last_error


def _read_json(path):
    """Read a JSON file. Works for a list of records or {"key": [records]}."""
    try:
        return pd.read_json(path)
    except ValueError:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        if isinstance(data, dict):
            for value in data.values():
                if isinstance(value, list):
                    data = value
                    break
            else:
                data = [data]
        return pd.json_normalize(data)


def _make_column_names_clean(df):
    """Make every column name a unique, non-empty string."""
    seen = {}
    names = []
    for name in df.columns:
        name = str(name).strip() or "column"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 0
        names.append(name)
    df.columns = names
    return df


def _stringify_nested_values(df):
    """JSON can contain lists/dicts inside cells. Convert them to text."""
    for column in df.columns:
        if df[column].dtype == object:
            has_nested = df[column].map(lambda v: isinstance(v, (list, dict))).any()
            if has_nested:
                df[column] = df[column].map(
                    lambda v: json.dumps(v) if isinstance(v, (list, dict)) else v)
    return df


def load_dataframe(path, extension, sheet_name=None):
    """Read the file at `path` and return a DataFrame. Raises ValueError with a clear message."""
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file format.")
    try:
        if extension == "csv":
            df = _read_text_table(path, ",")
            if df.shape[1] == 1:  # maybe it uses ; or | instead of commas
                df = _read_text_table(path, None)
        elif extension == "tsv":
            df = _read_text_table(path, "\t")
        elif extension == "txt":
            df = _read_text_table(path, None)
        elif extension in ("xlsx", "xls"):
            df = pd.read_excel(path, sheet_name=sheet_name or 0)
        else:
            df = _read_json(path)
    except pd.errors.EmptyDataError:
        raise ValueError("The file is empty.")
    except ImportError:
        raise ValueError("A required package is missing for this file type. "
                         "Run: pip install -r requirements.txt")
    except Exception:
        raise ValueError(f"Could not read this file as a valid .{extension} table. "
                         "Please check that it contains tabular data.")

    df = _make_column_names_clean(df)
    df = _stringify_nested_values(df)
    if df.shape[0] == 0 or df.shape[1] == 0:
        raise ValueError("The file has no rows or no columns to analyse.")
    return df
