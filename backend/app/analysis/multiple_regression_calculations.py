"""Full-data worksheet values recorded alongside an OLS fit for PDF formatting."""

import math

import numpy as np


def _finite(value):
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_finite(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def build_calculation_details(x, y, fitted, residuals, beta, coefficients,
                              covariance, critical, sst, sse, inference):
    """Record intermediates from all complete observations, before plot sampling.

    Worksheet products can overflow even when a scaled fit is valid. Such values
    are marked unavailable without changing the fitted model or its inference.
    """
    n, k = x.shape
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        values = np.column_stack((x, y))
        sums = values.sum(axis=0)
        means = values.mean(axis=0)
        raw = values.T @ values
        centered_values = values - means
        centered = centered_values.T @ centered_values
        normal = np.empty((k + 1, k + 1))
        normal[0, 0] = n
        normal[0, 1:] = normal[1:, 0] = sums[:k]
        normal[1:, 1:] = raw[:k, :k]
        rhs = np.r_[sums[k], raw[:k, k]]
        two = None
        if k == 2:
            a, b, c = centered[0, 0], centered[1, 1], centered[0, 1]
            two = {
                "determinant": float(a * b - c * c),
                "numerators": [float(centered[0, 2] * b - centered[1, 2] * c),
                               float(centered[1, 2] * a - centered[0, 2] * c)],
                "predictor_correlation": float(c / np.sqrt(a) / np.sqrt(b)),
            }
        ssr = max(0.0, sst - sse)
        rows = []
        for index in range(min(n, 100)):
            rows.append({
                "complete_row": index + 1, "x": x[index].tolist(), "y": float(y[index]),
                "x_squared": (x[index] ** 2).tolist(),
                "x_y": (x[index] * y[index]).tolist(),
                "x1_x2": float(x[index, 0] * x[index, 1]) if k == 2 else None,
                "predicted_y": float(fitted[index]), "residual": float(residuals[index]),
                "residual_squared": float(residuals[index] ** 2),
            })
        details = {
            "schema_version": 1, "n": n, "k": k,
            "sums": sums.tolist(), "means": means.tolist(),
            "raw_cross_products": raw.tolist(), "centered_cross_products": centered.tolist(),
            "normal_equation_matrix": normal.tolist(), "normal_equation_rhs": rhs.tolist(),
            "two_predictor": two,
            "sst": sst, "ssr": ssr, "sse": sse,
            "ssr_components": (beta[1:] * centered[:k, k]).tolist(),
            "msr": ssr / k, "mse": sse / (n - k - 1),
            "df_regression": k, "df_error": n - k - 1, "df_total": n - 1,
            "multiple_r": math.sqrt(min(1.0, max(0.0, 1 - sse / sst))),
            "t_critical": critical,
            "covariance_diagonal": np.diag(covariance).tolist() if inference else [None] * (k + 1),
            "auxiliary_r_squared": [1 - 1 / item["vif"] for item in coefficients[1:]],
            "worked_prediction": {
                "x": x[0].tolist(), "contributions": (beta[1:] * x[0]).tolist(),
                "observed_y": float(y[0]), "predicted_y": float(fitted[0]),
                "residual": float(residuals[0]),
            },
            "appendix_row_limit": 100, "appendix_rows": rows,
        }
    return _finite(details)
