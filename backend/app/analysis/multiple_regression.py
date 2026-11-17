"""Ordinary least squares with an intercept and 2–10 numerical predictors."""

from dataclasses import dataclass
import math

import numpy as np

from app.analysis.distributions import f_survival, t_critical, t_two_tailed_p
from app.analysis.regression import RegressionError
from app.analysis.multiple_regression_calculations import build_calculation_details


@dataclass
class MultipleLinearRegressionResult:
    predictors: list[str]
    outcome: str
    n: int
    excluded_rows: int
    degrees_of_freedom: int
    coefficients: list[dict]
    equation: str
    r_squared: float
    adjusted_r_squared: float
    standard_error_estimate: float
    f_statistic: float | None
    f_p_value: float | None
    alpha: float
    significant: bool
    inference_available: bool
    decision: str
    interpretation: str
    conditions: dict
    observed_x: list[list[float]]
    predictor_correlations: list[dict]
    observed_y: list[float]
    fitted_y: list[float]
    residuals: list[float]
    calculations: dict


def compute_multiple_linear_regression(predictors: list[str], outcome: str, x_values: list[list[float]], y_values: list[float], alpha: float = 0.05, excluded_rows: int = 0) -> MultipleLinearRegressionResult:
    k = len(predictors)
    if not 2 <= k <= 10:
        raise RegressionError("Multiple linear regression requires 2–10 predictors.")
    if len(set([outcome, *predictors])) != k + 1:
        raise RegressionError("Choose distinct predictors and a different outcome variable.")
    if not math.isfinite(alpha) or not 0 < alpha < 1:
        raise RegressionError("The significance level must be between 0 and 1.")
    n = len(y_values)
    if n < k + 2:
        raise RegressionError(f"With {k} predictors, at least {k + 2} complete observations are required; only {n} are available.")
    if len(x_values) != n or any(len(row) != k for row in x_values):
        raise RegressionError("Each outcome must have one complete row of predictor values.")
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return _fit(predictors, outcome, np.asarray(x_values, dtype=float), np.asarray(y_values, dtype=float), alpha, excluded_rows)
    except (FloatingPointError, np.linalg.LinAlgError, OverflowError):
        raise RegressionError("The data exceed the supported numeric range or the model cannot be estimated reliably. Check variable scales and predictor overlap.") from None


def _fit(predictors, outcome, x, y, alpha, excluded_rows):
    n, k = x.shape
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise RegressionError("All observations must be finite numbers.")
    means = x.mean(axis=0)
    scales = x.std(axis=0)
    constant = [name for name, scale in zip(predictors, scales) if scale == 0]
    if constant:
        raise RegressionError(f"Predictors with zero variance cannot be used: {', '.join(constant)}.")
    centered_y = y - y.mean()
    sst = float(centered_y @ centered_y)
    if sst == 0:
        raise RegressionError("The outcome has zero variance. Choose an outcome with different values.")

    # Center and scale the columns so units do not dominate the rank check.
    design = np.column_stack((np.ones(n), (x - means) / scales))
    gamma, _, rank, singular = np.linalg.lstsq(design, centered_y, rcond=None)
    if rank < k + 1 or singular[0] / singular[-1] > 1e8:
        raise RegressionError("Predictors are redundant or too closely related to estimate separate coefficients reliably. Remove overlapping predictors.")
    transform = np.zeros((k + 1, k + 1))
    transform[0, 0] = 1
    transform[0, 1:] = -means / scales
    transform[1:, 1:] = np.diag(1 / scales)
    beta = transform @ gamma
    beta[0] += y.mean()
    fitted = y.mean() + design @ gamma
    residual = y - fitted
    sse = float(residual @ residual)
    df = n - k - 1
    mse = sse / df
    r2 = min(1.0, max(0.0, 1 - sse / sst))
    # Treat floating-point noise in an exact fit as zero residual variance.
    inference = bool(sse > np.finfo(float).eps ** 2 * max(float(y @ y), sst) * n * 100)
    f = max(0.0, (sst - sse) / k / mse) if inference else None
    f_p = f_survival(f, k, df) if f is not None else None

    # SVD covariance avoids squaring the design's condition number by inversion.
    _, s, vt = np.linalg.svd(design, full_matrices=False)
    inverse = (vt.T / s ** 2) @ vt
    covariance = mse * transform @ inverse @ transform.T
    critical = t_critical(alpha, df) if inference else None
    coefficients = []
    warnings = []
    for index, name in enumerate(["Intercept", *predictors]):
        estimate = float(beta[index])
        se = math.sqrt(max(0.0, float(covariance[index, index]))) if inference else None
        t = estimate / se if se is not None and se > 0 else None
        p = t_two_tailed_p(t, df) if t is not None else None
        vif = max(1.0, float(n * inverse[index, index])) if index else None
        coefficients.append({"variable": name, "is_intercept": index == 0, "estimate": estimate, "standard_error": se, "t_statistic": t, "p_value": p, "confidence_interval": [estimate - critical * se, estimate + critical * se] if se is not None and critical is not None else [], "vif": vif})
        if vif is not None and vif >= 5:
            warnings.append(f"{name} has VIF = {vif:.2f}; predictor overlap may make its coefficient unstable.")
    if excluded_rows:
        warnings.append(f"Excluded {excluded_rows} rows with missing, invalid, or non-finite values in any selected variable. Consider whether this exclusion may bias the model.")
    if n < 10 * (k + 1):
        warnings.append("There are relatively few observations for this number of predictors. Estimates may be unstable; consider a simpler model or more data.")
    if not inference:
        warnings.append("The model fits these observations exactly. Significance tests and confidence intervals are unavailable because residual variance is zero.")
    significant = f_p is not None and f_p < alpha
    decision = ("Reject the null hypothesis (all predictor coefficients = 0)." if significant else "Fail to reject the null hypothesis (all predictor coefficients = 0).") if inference else "Inference unavailable: zero residual variance."
    interpretation = f"The model explains {r2 * 100:.2f}% of the observed variation in {outcome}. Each predictor coefficient describes its association with the outcome while holding the other selected predictors constant. This does not establish causation or guarantee prediction on new data."
    equation = f"Predicted {outcome} = {beta[0]:.6g}" + "".join(f" {'+' if value >= 0 else '-'} {abs(value):.6g} * {name}" for name, value in zip(predictors, beta[1:]))
    # All rows are fitted; limit plotting data to 500 evenly spaced observations.
    shown = np.linspace(0, n - 1, min(n, 500), dtype=int)
    # Pairwise correlations and trend lines use all complete rows, not the plot sample.
    y_scale = math.sqrt(sst / n)
    correlations = np.clip(design[:, 1:].T @ (centered_y / y_scale) / n, -1, 1)
    slopes = correlations * y_scale / scales
    predictor_correlations = [
        {"predictor": name, "pearson_r": float(r), "slope": float(slope),
         "intercept": float(y.mean() - slope * mean)}
        for name, r, slope, mean in zip(predictors, correlations, slopes, means)
    ]
    return MultipleLinearRegressionResult(
        predictors=predictors, outcome=outcome, n=n, excluded_rows=excluded_rows,
        degrees_of_freedom=df, coefficients=coefficients, equation=equation,
        r_squared=r2, adjusted_r_squared=1 - (1 - r2) * (n - 1) / df,
        standard_error_estimate=math.sqrt(mse), f_statistic=f, f_p_value=f_p,
        alpha=alpha, significant=significant, inference_available=inference,
        decision=decision, interpretation=interpretation,
        conditions={"sufficient_observations": True, "full_rank": True,
                    "normality_note": "Check residual normality, linearity, and constant variance; assess independence from the study design. These assumptions are not automatically verified.",
                    "additional_warnings": warnings},
        observed_x=x[shown].tolist(), predictor_correlations=predictor_correlations,
        observed_y=y[shown].tolist(), fitted_y=fitted[shown].tolist(), residuals=residual[shown].tolist(),
        calculations=build_calculation_details(x, y, fitted, residual, beta, coefficients,
                                               covariance, critical, sst, sse, inference),
    )
