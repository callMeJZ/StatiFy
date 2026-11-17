"""Worksheet formatting for the saved multiple-regression calculation trace.

No statistics are recomputed here: all operands and answers come from the fit.
"""

from html import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Flowable, KeepTogether, PageBreak, Paragraph, Spacer, Table, TableStyle
from app.reports.math_equations import Equation, text, row, sub, sup, frac, sqrt, bar, hat, summation


def _number(value):
    if value is None:
        return "Unavailable"
    if isinstance(value, int):
        return str(value)
    if value != 0 and (abs(value) < .0001 or abs(value) >= 1e8):
        return f"{value:.5e}"
    return f"{value:,.4f}"


def _table(rows, widths=None):
    count = len(rows[0])
    cell = ParagraphStyle("CalculationCell", fontName="Helvetica", fontSize=6.5 if count > 10 else 7 if count > 7 else 8,
                          leading=9 if count > 7 else 11, textColor=colors.HexColor("#121A46"))
    table = Table([[value if isinstance(value, Flowable) else Paragraph(escape(str(value)), cell) for value in row] for row in rows],
                  colWidths=widths or [500 / count] * count, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F2EFFF")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAFAFF")]),
        ("LINEBELOW", (0, 0), (-1, -1), .4, colors.HexColor("#DDE2F8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def _probability(value):
    return "< 0.0001" if value == 0 else _number(value)


def _compact(value):
    """Keep wide matrices readable without splitting a number across lines."""
    if value is None:
        return "N/A"
    return format(value, ".3g").replace("e+0", "e").replace("e-0", "e-").replace("e+", "e")


def _math_number(value):
    value = _number(value)
    if "e" in value and value != "Unavailable":
        mantissa, exponent = value.split("e")
        return row(mantissa, " × ", sup(text("10"), str(int(exponent))))
    return text(value.replace("-", "−"))


def _symbol(value):
    return sub("X", value[1:]) if value.startswith("X") else text(value, True)


def _s(i, j, k):
    return sub("S", ("Y" if i == k else str(i + 1)) + ("Y" if j == k else str(j + 1)))


def multiple_regression_calculations(payload, styles):
    c = payload.get("calculations")
    if not c or c.get("schema_version") != 1:
        return [Paragraph("Detailed calculations were not stored with this result. Rerun the analysis to include a calculation worksheet.", styles["StatiFyNote"])]
    n, k = c["n"], c["k"]
    symbols = [f"X{i + 1}" for i in range(k)] + ["Y"]
    coefficients = payload["coefficients"]
    raw, centered, sums, means = (c[key] for key in ("raw_cross_products", "centered_cross_products", "sums", "means"))
    story = [PageBreak(), Paragraph("Multiple Linear Regression - Detailed Calculations", styles["StatiFySection"])]

    def heading(text):
        story.append(Paragraph(escape(text), styles["StatiFySubsection"]))

    def formula(text):
        story.append(Paragraph(escape(text), styles["Normal"]))
        story.append(Spacer(1, 5))

    def equation(expression):
        story.append(Equation(expression))

    formula(f"Outcome: {payload['outcome']}. Complete observations: {n}; predictors: {k}; excluded rows: {payload['excluded_rows']}.")
    story.append(Paragraph("Values are shown rounded. All model calculations use full precision and all complete observations. Coefficients are fitted with centered, scaled least squares; the worksheet formulas describe the equivalent calculation. Very large worksheet products may be unavailable even when the scaled fit is valid.", styles["StatiFyNote"]))
    heading("1. Variables, raw summations, and means")
    rows = [["Symbol", "Variable / role", "Sum", "Sum of squares", "Mean"]]
    for j, name in enumerate([*payload["predictors"], payload["outcome"]]):
        rows.append([Equation(_symbol(symbols[j]),8), f"{name} ({'dependent' if j == k else 'independent'})",
                     _number(sums[j]), _number(raw[j][j]), Equation(row(frac(_math_number(sums[j]),text(n)), " = ", _math_number(means[j])),8)])
    story.append(_table(rows, [38, 145, 85, 85, 147]))

    heading("2. Corrected sums of squares and cross-products")
    equation(row(sub("S","AB"), " = ", summation(row(sub("A","i"),sub("B","i"))), " − ", frac(row(summation(sub("A","i")), summation(sub("B","i"))),text("n"))))
    formula("The corrected outcome sum of squares is SST.")
    if k == 2:
        rows = [["Term", "Substitution", "Result"]]
        for i, j in ((0, 0), (1, 1), (0, 1), (0, 2), (1, 2), (2, 2)):
            rows.append([Equation(_s(i,j,k),8),
                         Equation(row(_math_number(raw[i][j]), " − ", frac(row(_math_number(sums[i]), " × ", _math_number(sums[j])), text(n))),8),
                         _number(centered[i][j])])
        story.append(_table(rows, [75, 335, 90]))
    else:
        story.append(Paragraph("Wide matrices and multi-predictor observation tables use three significant figures for readability; the underlying saved values retain full precision.", styles["StatiFyNote"]))
        story.append(_table([["Raw products", *[Equation(_symbol(symbol),7) for symbol in symbols]]] + [[Equation(_symbol(symbol),7), *map(_compact, raw[j])] for j, symbol in enumerate(symbols)]))
        story.append(Spacer(1, 8))
        story.append(_table([["Corrected products", *[Equation(_symbol(symbol),7) for symbol in symbols]]] + [[Equation(_symbol(symbol),7), *map(_compact, centered[j])] for j, symbol in enumerate(symbols)]))

    heading("3. Regression coefficients and fitted equation")
    two = c["two_predictor"]
    if two:
        equation(row(text("D",True), " = ", _s(0,0,k),_s(1,1,k), " − ", sup(_s(0,1,k),2)))
        equation(row("D = ",_math_number(centered[0][0])," × ",_math_number(centered[1][1])," − ",sup(row("(",_math_number(centered[0][1]),")"),2)," = ",_math_number(two["determinant"])))
        numerators = [row(_s(0,2,k),_s(1,1,k)," − ",_s(1,2,k),_s(0,1,k)),row(_s(1,2,k),_s(0,0,k)," − ",_s(0,2,k),_s(0,1,k))]
        for index, expression in enumerate(numerators):
            equation(row(sub("b",index+1)," = ",frac(expression,text("D",True))," = ",frac(_math_number(two['numerators'][index]),_math_number(two['determinant']))," = ",_math_number(coefficients[index+1]['estimate'])))
    else:
        equation(row("(",sup(text("A",True),"T"),text("A",True),")",text("b",True)," = ",sup(text("A",True),"T"),text("Y",True)))
        formula("A contains an intercept and all predictor columns. The system uses a stable least-squares solver rather than explicitly inverting the normal-equation matrix.")
        labels = ["Intercept", *symbols[:k]]
        story.append(_table([["A'A", *labels, "A'Y"]] + [[label, *map(_compact, c["normal_equation_matrix"][j]), _compact(c["normal_equation_rhs"][j])] for j, label in enumerate(labels)]))
    equation(row(sub("b",0)," = ",bar(text("Y",True))," − ",summation(row(sub("b","j"),bar(sub("X","j"))),"j=1","k")))
    equation(row(sub("b",0)," = ",_math_number(means[k]),*[row(" − (",_math_number(coefficients[j+1]['estimate'])," × ",_math_number(means[j]),")") for j in range(k)]," = ",_math_number(coefficients[0]['estimate'])))
    equation(row(hat(text("Y",True))," = ",sub("b",0)," + ",summation(row(sub("b","j"),sub("X","j")),"j=1","k")))
    equation(row(hat(text("Y",True))," = ",_math_number(coefficients[0]['estimate']),*[row(" + (",_math_number(coefficients[j+1]['estimate']),")",sub("X",j+1)) for j in range(k)]))

    heading("4. Goodness of fit and ANOVA")
    equation(row("SST = ",summation(sup(row("(",sub("Y","i")," − ",bar(text("Y",True)),")"),2))," = ",_math_number(raw[k][k])," − ",frac(sup(row("(",_math_number(sums[k]),")"),2),text(n))," = ",_math_number(c["sst"])))
    equation(row("SSE = ",summation(sup(row("(",sub("Y","i")," − ",sub(hat(text("Y",True)),"i"),")"),2))," = ",_math_number(c["sse"])))
    equation(row("SSR = SST − SSE = ",_math_number(c['sst'])," − ",_math_number(c['sse'])," = ",_math_number(c['ssr'])))
    equation(row("SSR = ",summation(row(sub("b","j"),sub("S","jY")),"j=1","k")," = ",*sum(([" + " if j else "",_math_number(value)] for j,value in enumerate(c["ssr_components"])),[])," = ",_math_number(c["ssr"])))
    equation(row(sup(text("R",True),2)," = 1 − ",frac(text("SSE"),text("SST"))," = 1 − ",frac(_math_number(c['sse']),_math_number(c['sst']))," = ",_math_number(payload['r_squared'])))
    equation(row(sup(sub("R","adj"),2)," = 1 − (1 − ",sup(text("R",True),2),")",frac(text("n − 1"),text("n − k − 1"))," = 1 − (1 − ",_math_number(payload['r_squared']),")",frac(text(c['df_total']),text(c['df_error']))," = ",_math_number(payload['adjusted_r_squared'])))
    equation(row("MSR = ",frac(text("SSR"),text("k",True))," = ",frac(_math_number(c['ssr']),text(k))," = ",_math_number(c['msr'])))
    equation(row("MSE = ",frac(text("SSE"),text("n − k − 1"))," = ",frac(_math_number(c['sse']),text(c['df_error']))," = ",_math_number(c['mse'])))
    equation(row(text("F",True)," = ",frac(text("MSR"),text("MSE"))," = ",frac(_math_number(c['msr']),_math_number(c['mse'])) if payload['inference_available'] else text("Unavailable")," = ",_math_number(payload['f_statistic'])))
    story.append(_table([["Source", "Sum of squares", "df", "Mean square", "F"],
                         ["Regression", _number(c["ssr"]), c["df_regression"], _number(c["msr"]), _number(payload["f_statistic"])],
                         ["Error", _number(c["sse"]), c["df_error"], _number(c["mse"]), "-"],
                         ["Total", _number(c["sst"]), c["df_total"], "-", "-"]]))
    equation(row(text("R",True)," = ",sqrt(sup(text("R",True),2))," = ",_math_number(c['multiple_r']),";  ",sub("s","e")," = ",sqrt(text("MSE"))," = ",_math_number(payload['standard_error_estimate'])))
    equation(row(sub("H",0),": ",sub("β",1)," = ... = ",sub("β","k")," = 0;  α = ",_math_number(payload['alpha']),";  p ","< 0.0001" if payload['f_p_value'] == 0 else row("= ",_math_number(payload['f_p_value']))))
    formula(payload['decision'])
    if not payload["inference_available"]:
        story.append(Paragraph("Residual variance is effectively zero. F-tests, t-tests, and confidence intervals are unavailable; an exact fit does not provide a valid significance test.", styles["StatiFyWarning"]))

    heading("5. Coefficient inference and multicollinearity")
    equation(row("SE(",sub("b","j"),") = ",sqrt(row("Var(",sub("b","j"),")")),";  ",sub("t","j")," = ",frac(sub("b","j"),row("SE(",sub("b","j"),")"))))
    equation(row("CI(",sub("b","j"),") = ",sub("b","j")," ± ",sub("t","crit")," × SE(",sub("b","j"),")"))
    formula(f"Residual df = {c['df_error']}; two-sided t-critical for alpha = {_number(payload['alpha'])}: {_number(c['t_critical'])}.")
    rows = [["Term", "Variance of estimate", "SE", "t calculation", "p-value"]]
    for j, coefficient in enumerate(coefficients):
        rows.append([coefficient["variable"], _number(c["covariance_diagonal"][j]), _number(coefficient["standard_error"]),
                     Equation(row(frac(_math_number(coefficient['estimate']),_math_number(coefficient['standard_error']))," = ",_math_number(coefficient['t_statistic'])),8) if coefficient["t_statistic"] is not None else "Unavailable",
                     Equation(text("< 0.0001") if coefficient["p_value"] == 0 else _math_number(coefficient["p_value"]),8)])
    story.append(_table(rows, [110, 95, 75, 135, 85]))
    rows = [["Term", "Confidence interval calculation", "Saved interval"]]
    for coefficient in coefficients:
        interval = coefficient["confidence_interval"]
        rows.append([coefficient["variable"],
                     Equation(row(_math_number(coefficient['estimate'])," ± ",_math_number(c['t_critical'])," × ",_math_number(coefficient['standard_error'])),8) if interval else "Unavailable",
                     "[" + ", ".join(_number(value) for value in interval) + "]" if interval else "Unavailable"])
    story.append(Spacer(1, 8))
    story.append(_table(rows, [110, 240, 150]))
    equation(row(sub("VIF","j")," = ",frac(text(1),row("1 − ",sup(sub("R","j"),2)))))
    formula("The auxiliary R-squared comes from regressing predictor j on the other predictors.")
    story.append(_table([["Predictor", "Auxiliary R-squared", "VIF calculation"]] + [[coefficient["variable"], _number(c["auxiliary_r_squared"][j]), Equation(row(frac(text(1),row("1 − ",_math_number(c['auxiliary_r_squared'][j])))," = ",_math_number(coefficient['vif'])),8)] for j, coefficient in enumerate(coefficients[1:])], [155, 125, 220]))
    if two:
        equation(row(sub("r","12")," = ",frac(_s(0,1,k),sqrt(row(_s(0,0,k),_s(1,1,k))))," = ",_math_number(two['predictor_correlation'])))
        equation(row(sub("VIF",1)," = ",sub("VIF",2)," = ",frac(text(1),row("1 − ",sup(sub("r","12"),2)))))

    worked_start = len(story)
    heading("6. Worked prediction using the first complete observation")
    worked = c["worked_prediction"]
    equation(row(*[row("; " if j else "",sub("X",j+1)," = ",_math_number(worked['x'][j])) for j in range(k)]))
    equation(row(hat(text("Y",True))," = ",_math_number(coefficients[0]['estimate']),*[row(" + (",_math_number(coefficients[j+1]['estimate'])," × ",_math_number(worked['x'][j]),")") for j in range(k)]," = ",_math_number(worked['predicted_y'])))
    equation(row(sub("e",1)," = ",sub("Y",1)," − ",sub(hat(text("Y",True)),1)," = ",_math_number(worked['observed_y'])," − (",_math_number(worked['predicted_y']),") = ",_math_number(worked['residual'])))
    story.append(Paragraph("This is a worked fit for an existing complete observation, not validation on new data. Prediction does not establish causation.", styles["StatiFyNote"]))
    story[worked_start:] = [KeepTogether(story[worked_start:])]

    story.extend([PageBreak(), Paragraph("Appendix - Observation Computation Columns", styles["StatiFySection"])])
    appendix = c["appendix_rows"]
    formula(f"Showing the first {len(appendix)} of {n} complete observations (appendix limit: {c['appendix_row_limit']}). All sums and model statistics above use all {n} complete observations. Row numbers refer to complete observations, not source-file row numbers.")
    if k == 2:
        rows = [["Row",Equation(sub("X",1),8),Equation(sub("X",2),8),"Y",Equation(sup(sub("X",1),2),8),Equation(sup(sub("X",2),2),8),Equation(row(sub("X",1),sub("X",2)),8),Equation(row(sub("X",1),text("Y",True)),8),Equation(row(sub("X",2),text("Y",True)),8)]]
        for observation in appendix:
            rows.append([observation["complete_row"], *map(_number, observation["x"]), _number(observation["y"]),
                         *map(_number, observation["x_squared"]), _number(observation["x1_x2"]), *map(_number, observation["x_y"])])
    else:
        rows = [["Row", *[Equation(_symbol(symbol),7) for symbol in symbols]]] + [[observation["complete_row"], *map(_compact, observation["x"]), _compact(observation["y"])] for observation in appendix]
    story.append(_table(rows))
    story.append(Spacer(1, 10))
    heading("Fitted values and residual computation")
    story.append(_table([["Complete row", "Observed Y", "Predicted Y", "Residual (Y - predicted Y)", "Residual squared"]] + [[row["complete_row"], _number(row["y"]), _number(row["predicted_y"]), _number(row["residual"]), _number(row["residual_squared"])] for row in appendix]))
    story.append(Spacer(1, 14))
    return story
