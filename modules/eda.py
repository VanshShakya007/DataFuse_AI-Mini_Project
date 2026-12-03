"""
eda.py  (Exploratory Data Analysis charts)
------------------------------------------
Builds Plotly charts from the uploaded data. Each chart is returned as a
dictionary {"data": [...], "layout": {...}} which is exactly the JSON that
Plotly.js (in the browser) needs: Plotly.newPlot(div, fig.data, fig.layout).
"""
import pandas as pd

from modules.profiling import split_columns

COLOR = "#0f766e"          # main chart colour (teal)
MAX_GROUPS = 15            # max bars / box groups shown
MAX_POINTS = 5000          # max points in a scatter plot


def _layout(title, x_title=None, y_title=None, **extra):
    layout = {
        "title": {"text": title, "font": {"size": 15}},
        "template": "plotly_white",
        "margin": {"l": 60, "r": 20, "t": 50, "b": 60},
        "xaxis": {"title": {"text": x_title or ""}},
        "yaxis": {"title": {"text": y_title or ""}},
        "height": 460,
    }
    layout.update(extra)
    return layout


def _check_column(df, name, label, must_be_numeric=False):
    if not name or name not in df.columns:
        raise ValueError(f"Please select a column for: {label}.")
    if must_be_numeric:
        numeric, _, _ = split_columns(df)
        if name not in numeric:
            raise ValueError(f"'{name}' is not a numerical column. Please choose a numerical column for: {label}.")


def histogram(df, x, bins):
    _check_column(df, x, "Numeric column", True)
    values = df[x].dropna()
    if values.empty:
        raise ValueError(f"Column '{x}' has no values to plot.")
    data = [{"type": "histogram", "x": values.tolist(), "nbinsx": bins,
             "marker": {"color": COLOR}}]
    return {"data": data, "layout": _layout(f"Histogram of {x}", x, "Count", bargap=0.05)}


def bar_chart(df, x, y=None):
    _check_column(df, x, "Category column")
    if y:
        _check_column(df, y, "Value column", True)
        grouped = df.groupby(x)[y].mean().sort_values(ascending=False).head(MAX_GROUPS)
        title, y_title = f"Average {y} by {x}", f"Average {y}"
    else:
        grouped = df[x].value_counts().head(MAX_GROUPS)
        title, y_title = f"Count of each value in {x}", "Count"
    if grouped.empty:
        raise ValueError("Nothing to plot for the selected columns.")
    data = [{"type": "bar", "x": [str(i) for i in grouped.index], "y": grouped.tolist(),
             "marker": {"color": COLOR}}]
    return {"data": data, "layout": _layout(title, x, y_title)}


def box_plot(df, y, x=None):
    _check_column(df, y, "Numeric column", True)
    data = []
    if x:
        _check_column(df, x, "Group by")
        top_groups = df[x].value_counts().head(MAX_GROUPS).index
        for group in top_groups:
            values = df.loc[df[x] == group, y].dropna()
            data.append({"type": "box", "y": values.tolist(), "name": str(group)})
        title = f"Box plot of {y} by {x}"
    else:
        data.append({"type": "box", "y": df[y].dropna().tolist(), "name": y,
                     "marker": {"color": COLOR}})
        title = f"Box plot of {y}"
    return {"data": data, "layout": _layout(title, x or "", y, showlegend=False)}


def scatter_plot(df, x, y, color=None):
    _check_column(df, x, "X axis", True)
    _check_column(df, y, "Y axis", True)
    columns = [x, y] + ([color] if color and color not in (x, y) else [])
    subset = df[columns].dropna()
    if len(subset) > MAX_POINTS:
        subset = subset.sample(MAX_POINTS, random_state=42)
    if subset.empty:
        raise ValueError("No rows have values in all the selected columns.")

    data = []
    if color:
        _check_column(df, color, "Color by")
        numeric, _, _ = split_columns(df)
        if color in numeric and df[color].nunique() > 10:
            data.append({"type": "scatter", "mode": "markers", "x": subset[x].tolist(),
                         "y": subset[y].tolist(),
                         "marker": {"color": subset[color].tolist(), "colorscale": "Viridis",
                                    "showscale": True, "colorbar": {"title": {"text": color}},
                                    "size": 7, "opacity": 0.8}})
        else:
            for group, part in subset.groupby(color):
                data.append({"type": "scatter", "mode": "markers", "name": str(group),
                             "x": part[x].tolist(), "y": part[y].tolist(),
                             "marker": {"size": 7, "opacity": 0.8}})
    else:
        data.append({"type": "scatter", "mode": "markers", "x": subset[x].tolist(),
                     "y": subset[y].tolist(),
                     "marker": {"color": COLOR, "size": 7, "opacity": 0.7}})
    return {"data": data, "layout": _layout(f"{y} vs {x}", x, y, showlegend=bool(color))}


def correlation_heatmap(df):
    numeric, _, _ = split_columns(df)
    numeric = [c for c in numeric if df[c].nunique(dropna=True) > 1]
    if len(numeric) < 2:
        raise ValueError("A correlation heatmap needs at least two numerical columns (with varying values).")
    corr = df[numeric].corr().round(2)
    z = [[None if pd.isna(v) else float(v) for v in row] for row in corr.values.tolist()]
    trace = {"type": "heatmap", "z": z, "x": numeric, "y": numeric, "zmin": -1, "zmax": 1,
             "zmid": 0, "colorscale": "RdBu", "reversescale": True,
             "colorbar": {"title": {"text": "r"}}}
    if len(numeric) <= 12:
        trace["texttemplate"] = "%{z}"
    layout = _layout("Correlation heatmap", yaxis={"autorange": "reversed"},
                     margin={"l": 120, "r": 20, "t": 50, "b": 120}, height=max(460, 40 * len(numeric)))
    return {"data": [trace], "layout": layout}


def build_chart(df, chart_type, x=None, y=None, color=None, bins=20):
    """Choose the right chart function. Raises ValueError for bad input."""
    x, y, color = x or None, y or None, color or None
    try:
        bins = max(2, min(200, int(bins)))
    except (TypeError, ValueError):
        bins = 20
    if chart_type == "histogram":
        return histogram(df, x, bins)
    if chart_type == "bar":
        return bar_chart(df, x, y)
    if chart_type == "box":
        return box_plot(df, y, x)
    if chart_type == "scatter":
        return scatter_plot(df, x, y, color)
    if chart_type == "heatmap":
        return correlation_heatmap(df)
    raise ValueError("Unknown chart type.")
