"""Shared scatter plots for report summaries and detailed results."""

import math

from reportlab.graphics.shapes import Circle, Drawing, Line, String
from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth

INK = colors.HexColor("#58658B")
PURPLE = colors.HexColor("#6735EF")
LIME = colors.HexColor("#869E05")


def plot_specs(payload):
    """Use saved observed values and saved pairwise fits, never refit in a PDF."""
    specs = []
    for index, predictor in enumerate(payload["predictors"]):
        trend = next((item for item in payload.get("predictor_correlations", []) if item["predictor"] == predictor), None)
        pairs = [(row[index], y) for row, y in zip(payload.get("observed_x", []), payload.get("observed_y", []))
                 if len(row) > index and math.isfinite(row[index]) and math.isfinite(y)]
        specs.append({"kind": "Correlation", "x_label": predictor, "y_label": payload["outcome"],
                      "pairs": pairs if trend else [], "trend": trend, "n": payload["n"]})
    pairs = [(x, y) for x, y in zip(payload.get("fitted_y", []), payload.get("residuals", []))
             if math.isfinite(x) and math.isfinite(y)]
    specs.append({"kind": "Residual", "x_label": "Fitted outcome", "y_label": "Residual (actual - predicted)",
                  "pairs": pairs, "trend": None, "n": payload["n"]})
    return specs


def _fit(label, width, size):
    label = str(label)
    if stringWidth(label, "Helvetica", size) <= width:
        return label
    while label and stringWidth(label + "...", "Helvetica", size) > width:
        label = label[:-1]
    return label + "..."


def scatter_drawing(spec, width=500, height=250, compact=False):
    chart = Drawing(width, height)
    size = 6 if compact else 8
    left, right, bottom, top = (30, width - 12, 24, height - 21)
    pairs = spec["pairs"]
    if not pairs:
        chart.add(String(8, height / 2, "Rerun to include correlation plotting data.", fontName="Helvetica", fontSize=size, fillColor=INK))
        return chart
    x_min, x_max = min(x for x, _ in pairs), max(x for x, _ in pairs)
    y_min, y_max = min(y for _, y in pairs), max(y for _, y in pairs)
    trend = spec["trend"]
    if trend:
        start, end = trend["intercept"] + trend["slope"] * x_min, trend["intercept"] + trend["slope"] * x_max
        y_min, y_max = min(y_min, start, end), max(y_max, start, end)
    else:
        y_min, y_max = min(y_min, 0), max(y_max, 0)
    pad_x, pad_y = (x_max - x_min or 1) * .06, (y_max - y_min or 1) * .08
    px = lambda x: left + (x - x_min + pad_x) / (x_max - x_min + 2 * pad_x) * (right - left)
    py = lambda y: bottom + (y - y_min + pad_y) / (y_max - y_min + 2 * pad_y) * (top - bottom)
    for portion in (0, .5, 1):
        val = y_min + portion * (y_max - y_min)
        chart.add(Line(left, py(val), right, py(val), strokeColor=colors.HexColor("#E4E5F1"), strokeWidth=.4))
        chart.add(String(left - 4, py(val) - 2, f"{val:.3g}", textAnchor="end", fontName="Helvetica", fontSize=size, fillColor=INK))
    chart.add(Line(left, bottom, left, top, strokeColor=INK, strokeWidth=.6))
    chart.add(Line(left, bottom, right, bottom, strokeColor=INK, strokeWidth=.6))
    chart.add(Line(px(x_min) if trend else left, py(start) if trend else py(0),
                   px(x_max) if trend else right, py(end) if trend else py(0), strokeColor=LIME, strokeWidth=1.2))
    for x, y in pairs:
        chart.add(Circle(px(x), py(y), 1.5 if compact else 2.2, fillColor=PURPLE, strokeColor=None))
    for value in (x_min, x_max):
        chart.add(String(px(value), bottom - 10, f"{value:.3g}", textAnchor="middle", fontName="Helvetica", fontSize=size, fillColor=INK))
    chart.add(String((left + right) / 2, 1, _fit(spec["x_label"], width - 25, size), textAnchor="middle", fontName="Helvetica", fontSize=size, fillColor=INK))
    chart.add(String(left, height - 9, _fit(spec["y_label"], width - left - 10, size), fontName="Helvetica", fontSize=size, fillColor=INK))
    return chart
