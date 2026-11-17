"""
Simple linear regression:  Ŷ = β₀ + β₁X

Scope: one numerical predictor, one numerical outcome. Multiple regression is
implemented separately in multiple_regression.py.

Validates:
  - Both variables must be numerical.
  - Sufficient valid paired observations (≥ 3 for regression with 2 parameters).
  - Non-zero variance in the predictor.

Returns:
  Slope, intercept, equation string, R², adjusted R², standard error of the
  estimate, F-statistic with p-value, t-statistic for the slope with p-value,
  confidence interval for the slope, and residual summary statistics.

All interpretations use association/prediction language — never causal claims.
"""

import math
import statistics as pystats
from dataclasses import dataclass, field

from app.analysis.distributions import f_survival, t_critical, t_two_tailed_p


class RegressionError(ValueError):
    """Raised when regression cannot be performed."""


@dataclass
class RegressionConditions:
    sufficient_observations: bool
    predictor_has_variance: bool
    r_squared_note: str
    normality_note: str
    additional_warnings: list[str] = field(default_factory=list)


@dataclass
class SimpleLinearRegressionResult:
    predictor: str
    outcome: str
    n: int
    slope: float
    intercept: float
    equation: str
    r_squared: float
    adjusted_r_squared: float
    standard_error_estimate: float
    standard_error_slope: float
    f_statistic: float | None
    f_p_value: float | None
    t_statistic: float | None
    t_p_value: float | None
    alpha: float
    significant: bool
    slope_confidence_interval: tuple[float, ...]
    residual_std_dev: float
    decision: str
    interpretation: str
    conditions: RegressionConditions
    inference_available: bool
    # Chart-ready data: observed x/y pairs and fitted line endpoints
    observed_x: list[float]
    observed_y: list[float]
    fitted_line: dict  # {"x_min": ..., "x_max": ..., "y_min": ..., "y_max": ...}


def compute_simple_linear_regression(
    predictor_name: str,
    outcome_name: str,
    x_values: list[float],
    y_values: list[float],
    alpha: float = 0.05,
) -> SimpleLinearRegressionResult:
    """
    Fit Ŷ = β₀ + β₁X by ordinary least squares.

    Parameters
    ----------
    x_values, y_values : paired observations (missing values already excluded by caller).
    """
    if any(not math.isfinite(v) for v in x_values + y_values):
        raise RegressionError("All observations must be finite numbers.")
    if len(x_values) != len(y_values):
        raise RegressionError(
            f"Predictor and outcome must have equal numbers of observations, "
            f"got {len(x_values)} and {len(y_values)}."
        )

    n = len(x_values)
    if n < 3:
        raise RegressionError(
            f"Simple linear regression requires at least 3 valid paired observations, "
            f"but only {n} are available."
        )

    mean_x = pystats.fmean(x_values)
    mean_y = pystats.fmean(y_values)

    # Sum of squares and cross-products
    ss_xx = sum((x - mean_x) ** 2 for x in x_values)
    ss_yy = sum((y - mean_y) ** 2 for y in y_values)
    ss_xy = sum((x - mean_x) * (y - mean_y) for x, y in zip(x_values, y_values))

    if ss_xx == 0:
        raise RegressionError(
            f"The predictor variable '{predictor_name}' has zero variance (all "
            "values are identical).  Regression is not meaningful."
        )

    # Coefficients
    slope = ss_xy / ss_xx
    intercept = mean_y - slope * mean_x

    # Predicted values and residuals
    y_pred = [intercept + slope * x for x in x_values]
    residuals = [y - yhat for y, yhat in zip(y_values, y_pred)]

    # R²
    ss_res = sum(r ** 2 for r in residuals)
    ss_tot = ss_yy
    r_squared = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0

    # Adjusted R²
    adjusted_r2 = 1.0 - (1.0 - r_squared) * (n - 1) / (n - 2) if n > 2 else r_squared

    # Standard error of the estimate
    df_residual = n - 2
    mse = ss_res / df_residual if df_residual > 0 else 0.0
    se_estimate = math.sqrt(mse)

    # Standard error of the slope
    se_slope = math.sqrt(mse / ss_xx) if ss_xx > 0 and mse > 0 else 0.0

    # Residual standard deviation
    residual_sd = se_estimate

    # Warnings
    warnings: list[str] = []

    # F-test for overall significance (F = MSR / MSE)
    ss_reg = ss_tot - ss_res
    if mse > 0:
        f_stat = (ss_reg / 1) / mse  # df_regression = 1 for simple regression
        f_p = f_survival(f_stat, 1, df_residual)
    else:
        f_stat = None
        f_p = None
        if mse == 0 and ss_reg > 0:
            warnings.append(
                "All residuals are zero (perfect fit). Statistical inference "
                "results should be interpreted with caution."
            )

    # t-test for the slope
    if se_slope > 0:
        t_stat = slope / se_slope
        t_p = t_two_tailed_p(t_stat, df_residual)
    else:
        t_stat = None
        t_p = None

    inference_available = mse > 0
    sig = f_p is not None and f_p < alpha

    # Confidence interval for the slope
    if se_slope > 0 and df_residual > 0:
        tc = t_critical(alpha, df_residual)
        ci = (round(slope - tc * se_slope, 6), round(slope + tc * se_slope, 6))
    else:
        ci = ()

    # Equation string
    sign = "+" if intercept >= 0 else "-"
    equation = f"Ŷ = {slope:.4f}X {sign} {abs(intercept):.4f}"

    # R² interpretation
    if r_squared >= 0.7:
        r2_note = f"R² = {r_squared:.4f} indicates a strong linear association."
    elif r_squared >= 0.3:
        r2_note = f"R² = {r_squared:.4f} indicates a moderate linear association."
    elif r_squared > 0:
        r2_note = f"R² = {r_squared:.4f} indicates a weak linear association."
    else:
        r2_note = f"R² = {r_squared:.4f}; the linear model does not explain variability in the outcome."

    normality_note = (
        f"With n = {n} observations, assess residual normality with a Q-Q plot, "
        "constant variance with a residual-versus-fitted plot, and independence "
        "from the study design. Sample size alone does not verify these assumptions."
    )

    if not inference_available:
        decision = "Inference unavailable: zero residual variance."
        interpretation = f"The fitted coefficients describe the linear association in these observations: the outcome is predicted to {'increase' if slope > 0 else 'decrease' if slope < 0 else 'remain constant'} as the predictor rises. F/t significance tests and a slope confidence interval cannot be estimated from zero residual variance."
    elif sig:
        decision = "Reject the null hypothesis (slope = 0)."
        interpretation = (
            f"There is a statistically significant linear association between "
            f"{predictor_name} and {outcome_name} "
            f"(F(1, {df_residual}) = {f_stat:.4f}, p = {f_p:.4f} < α = {alpha}). "
            f"For each unit increase in {predictor_name}, {outcome_name} is "
            f"predicted to {'increase' if slope > 0 else 'decrease'} by "
            f"{abs(slope):.4f} units."
        )
    else:
        decision = "Fail to reject the null hypothesis (slope = 0)."
        interpretation = (
            f"There is no statistically significant linear association between "
            f"{predictor_name} and {outcome_name} "
            f"(F(1, {df_residual}) = {f_stat:.4f}, p = {f_p:.4f} ≥ α = {alpha}). "
            f"The predictor does not significantly predict the outcome."
        )

    conditions = RegressionConditions(
        sufficient_observations=n >= 3,
        predictor_has_variance=ss_xx > 0,
        r_squared_note=r2_note,
        normality_note=normality_note,
        additional_warnings=warnings,
    )

    # Chart-ready fitted line
    x_min, x_max = min(x_values), max(x_values)
    fitted_line = {
        "x_min": round(x_min, 6),
        "x_max": round(x_max, 6),
        "y_min": round(intercept + slope * x_min, 6),
        "y_max": round(intercept + slope * x_max, 6),
    }

    return SimpleLinearRegressionResult(
        predictor=predictor_name,
        outcome=outcome_name,
        n=n,
        slope=round(slope, 6),
        intercept=round(intercept, 6),
        equation=equation,
        r_squared=round(r_squared, 6),
        adjusted_r_squared=round(adjusted_r2, 6),
        standard_error_estimate=round(se_estimate, 6),
        standard_error_slope=round(se_slope, 6),
        f_statistic=round(f_stat, 4) if f_stat is not None else None,
        f_p_value=f_p,
        t_statistic=round(t_stat, 4) if t_stat is not None else None,
        t_p_value=t_p,
        alpha=alpha,
        significant=sig,
        slope_confidence_interval=ci,
        residual_std_dev=round(residual_sd, 6),
        decision=decision,
        interpretation=interpretation,
        conditions=conditions,
        inference_available=inference_available,
        observed_x=[round(x, 6) for x in x_values],
        observed_y=[round(y, 6) for y in y_values],
        fitted_line=fitted_line,
    )

