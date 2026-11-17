from collections import Counter
from fastapi import HTTPException
from dataclasses import dataclass


@dataclass
class ContingencyTable:
    row_variable: str
    column_variable: str
    row_labels: list[str]
    column_labels: list[str]
    observed: list[list[int]]  # observed[i][j] = count where row==row_labels[i], col==column_labels[j]
    row_totals: list[int]
    column_totals: list[int]
    grand_total: int
    row_percentages: list[list[float]]  # cell / that row's total * 100
    column_percentages: list[list[float]]  # cell / that column's total * 100
    total_percentages: list[list[float]]  # cell / grand_total * 100


def cross_tabulate(row_variable: str, column_variable: str, pairs: list[tuple[str, str]]) -> ContingencyTable:
    """
    Build a contingency table from paired (row_value, column_value) observations.

    `pairs` should already exclude rows where either value is missing. Row/column labels
    are sorted for deterministic, reproducible output.
    """
    row_labels = sorted({row for row, _ in pairs})
    column_labels = sorted({col for _, col in pairs})
    counts = Counter(pairs)

    if len(row_labels) > 100 or len(column_labels) > 100:
        raise HTTPException(422, "Cross-tabulation supports at most 100 categories per variable.")
    observed = [[counts.get((row, col), 0) for col in column_labels] for row in row_labels]
    row_totals = [sum(row) for row in observed]
    column_totals = [sum(observed[i][j] for i in range(len(row_labels))) for j in range(len(column_labels))]
    grand_total = sum(row_totals)

    def safe_pct(count: int, denominator: int) -> float:
        return round(count / denominator * 100, 2) if denominator else 0.0

    row_percentages = [[safe_pct(observed[i][j], row_totals[i]) for j in range(len(column_labels))] for i in range(len(row_labels))]
    column_percentages = [[safe_pct(observed[i][j], column_totals[j]) for j in range(len(column_labels))] for i in range(len(row_labels))]
    total_percentages = [[safe_pct(observed[i][j], grand_total) for j in range(len(column_labels))] for i in range(len(row_labels))]

    return ContingencyTable(
        row_variable=row_variable,
        column_variable=column_variable,
        row_labels=row_labels,
        column_labels=column_labels,
        observed=observed,
        row_totals=row_totals,
        column_totals=column_totals,
        grand_total=grand_total,
        row_percentages=row_percentages,
        column_percentages=column_percentages,
        total_percentages=total_percentages,
    )
