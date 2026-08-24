"""
Chi-Square Test of Independence.

Assumption check (Cochran's rule), per the spec's requirement to "check whether the data
are appropriate before performing the test":
  - No expected cell count may be below 1.
  - No more than 20% of cells may have an expected count below 5.
If either is violated, the test's p-value is not considered reliable. The caller (see
app/analysis/service.py) is expected to check `ChiSquareConditions.met` and refuse to run
the test when it is False, rather than silently returning a misleading p-value.
"""

from dataclasses import dataclass, field

from scipy import stats as scipy_stats

from app.analysis.cross_tabulation import ContingencyTable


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
    p_value = float(scipy_stats.chi2.sf(statistic, degrees_of_freedom))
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
