"""Branded first page for a StatiFy PDF report.

Only displays summary, descriptive, and saved analysis values supplied by the
report service. The complete values remain on the following detail pages.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.graphics import renderPDF
from app.reports.regression_plots import plot_specs, scatter_drawing


NAVY = colors.HexColor("#0B1646")
INK = colors.HexColor("#121A46")
MUTED = colors.HexColor("#58658B")
PURPLE = colors.HexColor("#6735EF")
BLUE = colors.HexColor("#2E8EF7")
LIME = colors.HexColor("#D7FB45")
HEADER_BG = colors.HexColor("#040509")
LINE = colors.HexColor("#DDE2F8")
LAVENDER = colors.HexColor("#F2EFFF")
PALE_BLUE = colors.HexColor("#EEF7FF")
PALE_LIME = colors.HexColor("#F4FBD9")
BRANDING_ARTWORK = Path(__file__).with_name("assets") / "Statify Branding.png"


def _fit(value: Any, width: float, font: str = "Helvetica", size: float = 8) -> str:
    """Shorten cover-page previews; complete values appear in detail pages."""
    label = str(value)
    if pdfmetrics.stringWidth(label, font, size) <= width:
        return label
    while label and pdfmetrics.stringWidth(label + "...", font, size) > width:
        label = label[:-1]
    return label + "..."


def _wrapped(canvas, value: Any, x: float, y: float, width: float, *,
             size: float = 8, leading: float = 11, max_lines: int = 3,
             color=MUTED, font: str = "Helvetica") -> None:
    canvas.setFont(font, size)
    canvas.setFillColor(color)
    lines = simpleSplit(str(value), font, size, width)
    for index, line in enumerate(lines[:max_lines]):
        if index == max_lines - 1 and len(lines) > max_lines:
            line = _fit(line + "...", width, font, size)
        canvas.drawString(x, y - index * leading, line)


def _panel(canvas, x: float, y: float, width: float, height: float, fill=colors.white) -> None:
    canvas.setFillColor(fill)
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.8)
    canvas.roundRect(x, y, width, height, 12, fill=1, stroke=1)


def _section_heading(canvas, title: str, x: float, y: float, width: float,
                     accent=PURPLE) -> None:
    canvas.setFillColor(accent)
    canvas.roundRect(x, y - 11, 4, 14, 2, stroke=0, fill=1)
    canvas.setFillColor(INK)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(x + 12, y - 8, title)
    canvas.setStrokeColor(accent)
    canvas.setLineWidth(0.8)
    canvas.line(x + width - 36, y - 7, x + width, y - 7)


def _draw_banner(canvas) -> None:
    canvas.setFillColor(HEADER_BG)
    canvas.rect(0, 700, LETTER[0], 92, fill=1, stroke=0)
    # The source artwork is a full composition. Clip it into the left side of
    # the banner so its wordmark and tagline fit without stretching the image.
    if BRANDING_ARTWORK.is_file():
        canvas.saveState()
        clip = canvas.beginPath()
        clip.rect(0, 703, 242, 89)
        canvas.clipPath(clip, stroke=0, fill=0)
        image_width = 290
        image_height = image_width * 1024 / 1536
        image_x = -5
        image_y = 700 + (92 - image_height) / 2 + 5
        canvas.drawImage(
            str(BRANDING_ARTWORK), image_x, image_y,
            width=image_width, height=image_height,
            preserveAspectRatio=False, mask="auto",
        )
        canvas.restoreState()
    canvas.setFillColor(colors.HexColor("#D5BBFF"))
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawRightString(569, 750, "STATISTICAL ANALYSIS REPORT")
    canvas.setStrokeColor(LIME)
    canvas.setLineWidth(1.5)
    canvas.line(423, 739, 567, 739)


def _draw_metrics(canvas, row_count: int, column_count: int,
                  quality_summary, analysis_results: list) -> None:
    missing = sum(column.missing_count for column in quality_summary.columns)
    metrics = [
        ("Rows", f"{row_count:,}", "Observations in dataset", LAVENDER, PURPLE),
        ("Columns", f"{column_count:,}", "Variables in dataset", PALE_BLUE, BLUE),
        ("Missing values", f"{missing:,}", "Across all variables", PALE_LIME, colors.HexColor("#869E05")),
        ("Analyses", f"{len(analysis_results):,}", "Saved statistical results", LAVENDER, PURPLE),
    ]
    for index, (label, value, caption, fill, accent) in enumerate(metrics):
        x = 36 + index * 137
        _panel(canvas, x, 522, 129, 78, fill)
        canvas.setFillColor(accent)
        canvas.roundRect(x + 11, 570, 19, 19, 5, fill=1, stroke=0)
        canvas.setStrokeColor(colors.white)
        canvas.setFillColor(colors.white)
        canvas.setLineWidth(1)
        if index == 0:  # rows: a small document
            canvas.rect(x + 16, 575, 9, 10, fill=0, stroke=1)
            canvas.line(x + 18, 582, x + 23, 582)
            canvas.line(x + 18, 579, x + 23, 579)
        elif index == 1:  # columns
            canvas.rect(x + 15, 575, 11, 10, fill=0, stroke=1)
            canvas.line(x + 20.5, 575, x + 20.5, 585)
        elif index == 2:  # missing values
            path = canvas.beginPath()
            path.moveTo(x + 20.5, 585)
            path.lineTo(x + 15, 575)
            path.lineTo(x + 26, 575)
            path.close()
            canvas.drawPath(path, fill=0, stroke=1)
            canvas.line(x + 20.5, 581.5, x + 20.5, 578)
            canvas.circle(x + 20.5, 576.5, 0.5, fill=1, stroke=0)
        else:  # analyses
            canvas.rect(x + 15, 575, 2, 4, fill=1, stroke=0)
            canvas.rect(x + 19, 575, 2, 7, fill=1, stroke=0)
            canvas.rect(x + 23, 575, 2, 10, fill=1, stroke=0)
        canvas.setFillColor(INK)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(x + 38, 575, label)
        canvas.setFont("Helvetica-Bold", 21)
        canvas.drawString(x + 12, 544, value)
        canvas.setFont("Helvetica", 7.2)
        canvas.setFillColor(MUTED)
        canvas.drawString(x + 12, 530, caption)


def _draw_preview_tables(canvas, quality_summary, descriptive_stats: list) -> None:
    _panel(canvas, 36, 337, 265, 173)
    _panel(canvas, 311, 337, 265, 173)
    _section_heading(canvas, "Variable Classification", 48, 494, 239)
    _section_heading(canvas, "Descriptive Statistics", 323, 494, 239, BLUE)

    canvas.setFillColor(LAVENDER)
    canvas.roundRect(47, 458, 243, 19, 4, fill=1, stroke=0)
    canvas.setFillColor(PALE_BLUE)
    canvas.roundRect(322, 458, 243, 19, 4, fill=1, stroke=0)
    canvas.setFillColor(INK)
    canvas.setFont("Helvetica-Bold", 7)
    for text, x in (("Variable", 53), ("Type", 180), ("Missing", 250),
                    ("Variable", 328), ("Mean", 428), ("SD", 467), ("Min / Max", 500)):
        canvas.drawString(x, 465, text)

    columns = quality_summary.columns[:6]
    for index, column in enumerate(columns):
        y = 443 - index * 16
        if index % 2:
            canvas.setFillColor(colors.HexColor("#FAFAFF"))
            canvas.rect(47, y - 5, 243, 16, fill=1, stroke=0)
        canvas.setFillColor(INK)
        canvas.setFont("Helvetica", 7.3)
        canvas.drawString(53, y, _fit(column.name, 119, size=7.3))
        canvas.drawString(180, y, _fit(column.variable_type or "Unclassified", 64, size=7.3))
        canvas.drawRightString(281, y, str(column.missing_count))
    if not columns:
        _wrapped(canvas, "No columns to summarize.", 53, 440, 220)
    elif len(quality_summary.columns) > len(columns):
        canvas.setFillColor(PURPLE)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(53, 346, f"+ {len(quality_summary.columns) - len(columns)} more in the detailed section")

    numeric = [item for item in descriptive_stats if item.variable_type == "numerical"][:6]
    for index, item in enumerate(numeric):
        y = 443 - index * 16
        if index % 2:
            canvas.setFillColor(colors.HexColor("#F8FBFF"))
            canvas.rect(322, y - 5, 243, 16, fill=1, stroke=0)
        canvas.setFillColor(INK)
        canvas.setFont("Helvetica", 7.2)
        canvas.drawString(328, y, _fit(item.column, 94, size=7.2))
        for value, x in ((item.mean, 428), (item.standard_deviation, 467)):
            canvas.drawString(x, y, "-" if value is None else _fit(f"{value:.2f}", 35, size=7.2))
        bounds = "-" if item.minimum is None or item.maximum is None else f"{item.minimum:g} / {item.maximum:g}"
        canvas.drawString(500, y, _fit(bounds, 60, size=7.2))
    if not numeric:
        _wrapped(canvas, "No numerical variables available for a descriptive preview.", 328, 440, 220)
    elif len([item for item in descriptive_stats if item.variable_type == "numerical"]) > len(numeric):
        canvas.setFillColor(BLUE)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(328, 346, "More numerical results on the following pages")


def _analysis_details(entry) -> tuple[str, list[tuple[str, Any]], str]:
    payload = entry.result_payload
    names = {
        "chi_square_test_of_independence": "Chi-Square Test",
        "one_sample_ttest": "One-Sample t-Test",
        "independent_ttest": "Independent t-Test",
        "paired_ttest": "Paired t-Test",
        "one_way_anova": "One-Way ANOVA",
        "simple_linear_regression": "Simple Linear Regression",
        "multiple_linear_regression": "Multiple Linear Regression",
    }
    title = names.get(entry.analysis_type, entry.analysis_type.replace("_", " ").title())
    values = payload.get("chi_square", payload)
    if entry.analysis_type == "chi_square_test_of_independence":
        metrics = [("Chi-square", values.get("statistic")), ("df", values.get("degrees_of_freedom")), ("p-value", values.get("p_value"))]
    elif entry.analysis_type == "one_way_anova":
        metrics = [("F-statistic", values.get("f_statistic")), ("p-value", values.get("p_value"))]
    elif entry.analysis_type in {"simple_linear_regression", "multiple_linear_regression"}:
        metrics = [("R-squared", values.get("r_squared")), ("p-value", values.get("f_p_value"))]
    elif "ttest" in entry.analysis_type:
        metrics = [("t-statistic", values.get("t_statistic")), ("p-value", values.get("p_value"))]
    else:
        metrics = []
    interpretation = str(values.get("interpretation", "See the complete saved result in the detailed section."))
    conditions = values.get("conditions", {})
    if isinstance(conditions, dict) and conditions.get("met") is False:
        interpretation = "Caution: validation conditions were not met. " + interpretation
    return title, metrics, interpretation


def _draw_analysis_and_chart(canvas, descriptive_stats: list, analysis_results: list) -> str:
    _panel(canvas, 36, 169, 265, 156)
    _panel(canvas, 311, 169, 265, 156)
    regression = next((entry for entry in analysis_results if entry.analysis_type == "multiple_linear_regression"), None)
    if regression:
        specs = plot_specs(regression.result_payload)
        for x, spec in ((36, specs[0]), (311, specs[-1])):
            _section_heading(canvas, spec["kind"], x + 12, 309, 239, PURPLE if spec["kind"] == "Correlation" else BLUE)
            renderPDF.draw(scatter_drawing(spec, 243, 104, compact=True), canvas, x + 11, 189)
            canvas.setFillColor(MUTED)
            canvas.setFont("Helvetica", 6.5)
            caption = f"{len(spec['pairs'])}/{spec['n']} observations"
            if spec["trend"]:
                caption += f"; pairwise r = {spec['trend']['pearson_r']:.3f}"
            canvas.drawString(x + 12, 178, caption)
        return _analysis_details(regression)[2]
    chart_stats = next((item for item in descriptive_stats if item.frequency and
                        item.variable_type in ("categorical", "ordinal")), None)
    if chart_stats is None:
        chart_stats = next((item for item in descriptive_stats if item.frequency), None)
    chart_title = "Frequency Distribution" if chart_stats is None else _fit(
        f"Frequency: {chart_stats.column}", 176, "Helvetica-Bold", 11
    )
    _section_heading(canvas, chart_title, 48, 309, 239)
    if chart_stats:
        items = sorted(chart_stats.frequency.items(), key=lambda pair: pair[1], reverse=True)[:5]
        maximum = max(value for _, value in items) if items else 0
        for index, (label, value) in enumerate(items):
            x = 65 + index * 45
            height = 0 if maximum == 0 else value / maximum * 74
            canvas.setFillColor(colors.HexColor("#D7D5FF"))
            canvas.roundRect(x, 203, 25, 74, 3, fill=1, stroke=0)
            canvas.setFillColor(PURPLE if index % 2 else BLUE)
            canvas.roundRect(x, 203, 25, height, 3, fill=1, stroke=0)
            canvas.setFillColor(INK)
            canvas.setFont("Helvetica-Bold", 7)
            canvas.drawCentredString(x + 12.5, 282, str(value))
            canvas.setFont("Helvetica", 6.6)
            canvas.drawCentredString(x + 12.5, 190, _fit(label, 42, size=6.6))
        if len(chart_stats.frequency) > len(items):
            canvas.setFillColor(MUTED)
            canvas.setFont("Helvetica", 7)
            canvas.drawString(53, 176, "Top 5 categories shown; see details for all values")
    else:
        _wrapped(canvas, "No frequency data available for a chart preview.", 53, 267, 225)

    if not analysis_results:
        _section_heading(canvas, "Analysis Results", 323, 309, 239, BLUE)
        _wrapped(canvas, "No saved statistical analysis is included in this report.", 327, 264, 225, size=9, leading=13)
        return "This report contains the available data quality and descriptive summaries. No saved inferential result is included."

    title, metrics, interpretation = _analysis_details(analysis_results[0])
    _section_heading(canvas, _fit(title, 174, "Helvetica-Bold", 11), 323, 309, 239, BLUE)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 7.4)
    canvas.drawString(327, 274, "Saved statistical result")
    for index, (label, value) in enumerate(metrics[:3]):
        y = 255 - index * 19
        canvas.setFillColor(INK)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(327, y, label)
        canvas.setFont("Helvetica-Bold", 8)
        rendered = f"{value:.4g}" if isinstance(value, float) else str(value) if value is not None else "-"
        canvas.drawRightString(559, y, rendered)
        canvas.setStrokeColor(LINE)
        canvas.line(327, y - 5, 559, y - 5)
    _wrapped(canvas, "Complete results and conditions follow on later pages.", 327, 188, 225, size=7, max_lines=1)
    return interpretation


def draw_report_cover(canvas, doc, *, dataset_name: str, generated_at: datetime,
                      row_count: int, column_count: int, quality_summary,
                      descriptive_stats: list, analysis_results: list) -> None:
    """Draw a one-page visual summary. The Platypus story holds full details."""
    canvas.saveState()
    _draw_banner(canvas)
    canvas.setFillColor(INK)
    canvas.setFont("Helvetica-Bold", 23)
    canvas.drawString(36, 663, "Statistical Analysis Report")
    canvas.setFont("Helvetica", 11)
    canvas.drawString(36, 644, "Dataset:")
    canvas.setFillColor(PURPLE)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(82, 644, _fit(dataset_name, 485, "Helvetica-Bold", 11))
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 8.5)
    canvas.drawString(36, 628, "Generated on " + generated_at.strftime("%B %d, %Y at %H:%M UTC"))
    _draw_metrics(canvas, row_count, column_count, quality_summary, analysis_results)
    _draw_preview_tables(canvas, quality_summary, descriptive_stats)
    interpretation = _draw_analysis_and_chart(canvas, descriptive_stats, analysis_results)
    _panel(canvas, 36, 61, 540, 96, LAVENDER)
    canvas.setFillColor(PURPLE)
    canvas.circle(56, 137, 11, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawCentredString(56, 133, "i")
    canvas.setFillColor(INK)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(75, 133, "Key Insight & Interpretation")
    _wrapped(canvas, interpretation, 50, 113, 508, size=8.5, leading=12, max_lines=4, color=INK)
    canvas.setFillColor(INK)
    canvas.setFont("Helvetica-Bold", 12)
    canvas.drawString(36, 31, "StatiFy")
    canvas.setStrokeColor(PURPLE)
    canvas.line(91, 34, 535, 34)
    canvas.setFont("Helvetica", 7)
    canvas.drawRightString(576, 30, "Page 1")
    canvas.restoreState()


def draw_analysis_cover(canvas, doc, *, dataset_name: str, generated_at: datetime,
                        entry: Any, historical: bool = False) -> None:
    """Use the report cover's visual language for one saved analysis result."""
    title, metrics, interpretation = _analysis_details(entry)
    canvas.saveState()
    _draw_banner(canvas)
    canvas.setFillColor(INK)
    canvas.setFont("Helvetica-Bold", 23)
    canvas.drawString(36, 663, "Statistical Analysis Report")
    canvas.setFont("Helvetica", 11)
    canvas.drawString(36, 644, "Dataset:")
    canvas.setFillColor(PURPLE)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(82, 644, _fit(dataset_name, 485, "Helvetica-Bold", 11))
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 8.5)
    canvas.drawString(36, 628, "Generated on " + generated_at.strftime("%B %d, %Y at %H:%M UTC"))

    if entry.analysis_type == "multiple_linear_regression":
        _panel(canvas, 36, 522, 540, 78)
        _section_heading(canvas, "Selected Analysis", 52, 583, 507)
        _wrapped(canvas, title, 53, 553, 490, size=13, leading=15, max_lines=1, color=INK, font="Helvetica-Bold")
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(53, 536, "Saved " + entry.created_at.strftime("%B %d, %Y at %H:%M UTC"))
        _panel(canvas, 36, 337, 540, 173)
        _section_heading(canvas, "Key Statistics", 52, 492, 507, BLUE)
        for index, (label, value) in enumerate(metrics[:3]):
            x = 52 + index * 172
            _panel(canvas, x, 366, 160, 100, (LAVENDER, PALE_BLUE, PALE_LIME)[index])
            _wrapped(canvas, label, x + 11, 443, 138, size=8)
            canvas.setFillColor(INK)
            canvas.setFont("Helvetica-Bold", 17)
            rendered = f"{value:.4g}" if isinstance(value, float) else str(value) if value is not None else "Unavailable"
            canvas.drawString(x + 11, 405, _fit(rendered, 138, "Helvetica-Bold", 17))
        _draw_analysis_and_chart(canvas, [], [entry])
        _panel(canvas, 36, 61, 540, 96, LAVENDER)
        _section_heading(canvas, "Key Insight & Interpretation", 52, 139, 507)
        _wrapped(canvas, interpretation, 53, 112, 500, size=8.5, leading=11, max_lines=4, color=INK)
        if historical:
            canvas.setFillColor(colors.HexColor("#B54708"))
            canvas.setFont("Helvetica-Bold", 7)
            canvas.drawString(53, 68, "Historical result - data version has changed or is unverified.")
        canvas.setFillColor(INK)
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawString(36, 31, "StatiFy")
        canvas.setStrokeColor(PURPLE)
        canvas.line(91, 34, 535, 34)
        canvas.setFont("Helvetica", 7)
        canvas.drawRightString(576, 30, "Page 1")
        canvas.restoreState()
        return

    _panel(canvas, 36, 440, 540, 165)
    _section_heading(canvas, "Selected Analysis", 52, 585, 507)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(53, 546, "Analysis method")
    _wrapped(canvas, title, 53, 527, 490, size=15, leading=18, max_lines=2,
             color=INK, font="Helvetica-Bold")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(53, 482, "Saved " + entry.created_at.strftime("%B %d, %Y at %H:%M UTC"))
    canvas.drawString(53, 465, "The complete result and conditions follow on the next pages.")

    _panel(canvas, 36, 279, 540, 146)
    _section_heading(canvas, "Key Statistics", 52, 406, 507, BLUE)
    if metrics:
        for index, (label, value) in enumerate(metrics[:3]):
            x = 52 + index * 172
            _panel(canvas, x, 299, 160, 88, (LAVENDER, PALE_BLUE, PALE_LIME)[index])
            _wrapped(canvas, label, x + 11, 365, 138, size=8, leading=10,
                     max_lines=2, color=MUTED)
            rendered = f"{value:.4g}" if isinstance(value, float) else str(value) if value is not None else "Unavailable"
            canvas.setFillColor(INK)
            canvas.setFont("Helvetica-Bold", 17)
            canvas.drawString(x + 11, 325, _fit(rendered, 138, "Helvetica-Bold", 17))
    else:
        _wrapped(canvas, "See the detailed result for statistics and conditions.",
                 53, 351, 495)

    _panel(canvas, 36, 109, 540, 155, LAVENDER)
    _section_heading(canvas, "Key Insight & Interpretation", 52, 246, 507)
    _wrapped(canvas, interpretation, 53, 213, 500, size=9, leading=13,
             max_lines=5, color=INK)
    if historical:
        canvas.setFillColor(colors.HexColor("#B54708"))
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawString(53, 130, "Historical result - dataset version has changed or is unverified.")

    canvas.setFillColor(INK)
    canvas.setFont("Helvetica-Bold", 12)
    canvas.drawString(36, 31, "StatiFy")
    canvas.setStrokeColor(PURPLE)
    canvas.line(91, 34, 535, 34)
    canvas.setFont("Helvetica", 7)
    canvas.drawRightString(576, 30, "Page 1")
    canvas.restoreState()


def draw_detail_page(canvas, doc) -> None:
    """Small running header and footer on detailed result pages."""
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, 751, LETTER[0], 41, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 13)
    canvas.drawString(43, 765, "StatiFy")
    canvas.setFillColor(colors.HexColor("#D5BBFF"))
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(569, 767, "STATISTICAL ANALYSIS REPORT")
    canvas.setStrokeColor(LINE)
    canvas.line(43, 38, 569, 38)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(43, 25, "Analyze  /  Understand  /  Advance")
    canvas.drawRightString(569, 25, f"Page {doc.page}")
    canvas.restoreState()
