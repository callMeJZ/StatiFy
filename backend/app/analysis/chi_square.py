"""
Chi-Square Test of Independence.

The chi-square p-value is computed with a pure-Python regularized-gamma implementation
(see `_chi2_survival_function` below) rather than scipy. This is a deliberate choice: scipy
ships compiled native extensions (.pyd files on Windows) that some machines' security
software (e.g. Windows 11 Smart App Control, or managed-device Application Control
policies) blocks from loading, which would break this module entirely on those machines.
The math itself (the regularized upper incomplete gamma function, evaluated via the
standard series/continued-fraction algorithm) is exact to floating-point precision and
verified against scipy's results in tests/test_chi_square.py.

Assumption check (Cochran's rule), per the spec's requirement to "check whether the data
are appropriate before performing the test":
  - No expected cell count may be below 1.
  - No more than 20% of cells may have an expected count below 5.
If either is violated, the test's p-value is not considered reliable. The caller (see
app/analysis/service.py) is expected to check `ChiSquareConditions.met` and refuse to run
the test when it is False, rather than silently returning a misleading p-value.
"""

import math
from dataclasses import dataclass, field

from app.analysis.cross_tabulation import ContingencyTable


def _gamma_series(a: float, x: float, itmax: int = 200, eps: float = 3e-14) -> float:
    """Regularized lower incomplete gamma P(a,x), via series expansion. Valid for x < a+1."""
    ap = a
    total = 1.0 / a
    delta = total
    for _ in range(itmax):
        ap += 1
        delta *= x / ap
        total += delta
        if abs(delta) < abs(total) * eps:
            break
    return total * math.exp(-x + a * math.log(x) - math.lgamma(a))


def _gamma_continued_fraction(a: float, x: float, itmax: int = 200, eps: float = 3e-14, tiny: float = 1e-300) -> float:
    """Regularized upper incomplete gamma Q(a,x), via Lentz's continued-fraction method. Valid for x >= a+1."""
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, itmax + 1):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        if abs(d) < tiny:
            d = tiny
        c = b + an / c
        if abs(c) < tiny:
            c = tiny
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < eps:
            break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h


def _regularized_gamma_q(a: float, x: float) -> float:
    """Regularized upper incomplete gamma function Q(a, x), i.e. 1 - P(a, x)."""
    if x <= 0:
        return 1.0
    if x < a + 1:
        return 1.0 - _gamma_series(a, x)
    return _gamma_continued_fraction(a, x)


def _chi2_survival_function(statistic: float, degrees_of_freedom: int) -> float:
    """P(X > statistic) for a chi-square distribution with the given degrees of freedom."""
    return _regularized_gamma_q(degrees_of_freedom / 2, statistic / 2)


class ChiSquareNotApplicableError(ValueError):
    """Raised when the contingency table's shape makes the test meaningless (e.g. fewer than 2 rows/columns)."""


@dataclass
class ChiSquareConditions:
    minimum_expected_count: float
    cells_below_five: int
    total_cells: int
    percent_cells_below_five: float
    met: bool
    warnings: list[str] = field(default_factory=list)


def check_conditions(expected: list[list[float]]) -> ChiSquareConditions:
    flat = [cell for row in expected for cell in row]
    total_cells = len(flat)
    minimum_expected_count = min(flat) if flat else 0.0
    cells_below_five = sum(1 for v in flat if v < 5)
    percent_below_five = round(cells_below_five / total_cells * 100, 2) if total_cells else 0.0

    warnings: list[str] = []
    no_cell_below_one = minimum_expected_count >= 1
    cochran_rule = percent_below_five <= 20.0
    if not no_cell_below_one:
        warnings.append(f"At least one expected cell count is below 1 (minimum: {minimum_expected_count:.2f}). The Chi-Square test is not considered valid here.")
    if not cochran_rule:
        warnings.append(f"{percent_below_five:.1f}% of cells have an expected count below 5, which exceeds the 20% threshold (Cochran's rule). Consider combining categories or collecting more data.")

    return ChiSquareConditions(
        minimum_expected_count=minimum_expected_count,
        cells_below_five=cells_below_five,
        total_cells=total_cells,
        percent_cells_below_five=percent_below_five,
        met=no_cell_below_one and cochran_rule,
        warnings=warnings,
    )


@dataclass
class ChiSquareResult:
    row_variable: str
    column_variable: str
    expected: list[list[float]]
    statistic: float
    degrees_of_freedom: int
    p_value: float
    alpha: float
    significant: bool
    decision: str
    interpretation: str
    conditions: ChiSquareConditions


def compute_chi_square(table: ContingencyTable, alpha: float = 0.05) -> ChiSquareResult:
    n_rows = len(table.row_labels)
    n_cols = len(table.column_labels)
    if n_rows < 2 or n_cols < 2:
        raise ChiSquareNotApplicableError(f"Chi-Square requires at least 2 categories in each variable; got {n_rows} row categor{'y' if n_rows == 1 else 'ies'} and {n_cols} column categor{'y' if n_cols == 1 else 'ies'}.")
    if table.grand_total == 0:
        raise ChiSquareNotApplicableError("No complete observation pairs are available for these two variables.")

    expected = [[table.row_totals[i] * table.column_totals[j] / table.grand_total for j in range(n_cols)] for i in range(n_rows)]
    statistic = sum((table.observed[i][j] - expected[i][j]) ** 2 / expected[i][j] for i in range(n_rows) for j in range(n_cols))
    degrees_of_freedom = (n_rows - 1) * (n_cols - 1)
    p_value = _chi2_survival_function(statistic, degrees_of_freedom)
    significant = p_value < alpha

    conditions = check_conditions(expected)

    if significant:
        decision = "Reject the null hypothesis of independence."
        # Non-causal language: association, not causation (per spec).
        interpretation = f"There is a statistically significant association between {table.row_variable} and {table.column_variable} (p = {p_value:.4f} < \u03b1 = {alpha})."
    else:
        decision = "Fail to reject the null hypothesis of independence."
        interpretation = f"There is no statistically significant association between {table.row_variable} and {table.column_variable} (p = {p_value:.4f} \u2265 \u03b1 = {alpha})."

    return ChiSquareResult(
        row_variable=table.row_variable,
        column_variable=table.column_variable,
        expected=[[round(v, 4) for v in row] for row in expected],
        statistic=round(statistic, 4),
        degrees_of_freedom=degrees_of_freedom,
        p_value=p_value,
        alpha=alpha,
        significant=significant,
        decision=decision,
        interpretation=interpretation,
        conditions=conditions,
    )
