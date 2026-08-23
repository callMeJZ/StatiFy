"""
Descriptive statistics for a single variable (column).

Sample vs. population formulas
-------------------------------
Variance and standard deviation default to the SAMPLE formulas (denominator n-1,
Bessel's correction), matching the convention used by SPSS, Excel's STDEV/VAR, and R's
sd()/var(). This is the appropriate default because a dataset imported into this tool is
treated as a sample drawn from a larger population of interest, not the entire population
itself. Population formulas (denominator n) are available by passing sample=False, for the
case where the dataset genuinely IS the entire population under study.

Every result this module returns for variance/standard deviation carries an explicit
"sample" or "population" label (see `variance_type` on DescriptiveStatistics) so the
formula in use is never ambiguous to the caller or in a generated report.
"""

import statistics as pystats
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Literal

from app.data_processing.type_detection import VariableType, is_numeric_value

VarianceType = Literal["sample", "population"]


def frequency(values: list[Any]) -> dict[str, int]:
    """Count of each distinct value, keyed by its string representation for JSON-safety."""
    return dict(Counter(str(v) for v in values))


def percentage(values: list[Any]) -> dict[str, float]:
    """Percentage share of each distinct value, rounded to 2 decimal places. Empty input -> {}."""
    total = len(values)
    if total == 0:
        return {}
    counts = frequency(values)
    return {key: round(count / total * 100, 2) for key, count in counts.items()}


def mode(values: list[Any]) -> list[Any]:
    """
    All values tied for the highest frequency ("multimodal" set).

    Convention: if every value appears exactly once (max frequency == 1) and there is more
    than one distinct value, there is no meaningful mode, so an empty list is returned
    rather than every value in the dataset.
    """
    if not values:
        return []
    counts = Counter(values)
    max_count = max(counts.values())
    if max_count == 1 and len(counts) > 1:
        return []
    return [value for value, count in counts.items() if count == max_count]


def _as_floats(values: list[Any]) -> list[float]:
    return [float(v) for v in values]


def mean(values: list[float]) -> float | None:
    if not values:
        return None
    return pystats.fmean(_as_floats(values))


def median(values: list[float]) -> float | None:
    if not values:
        return None
    return pystats.median(_as_floats(values))


def minimum(values: list[float]) -> float | None:
    if not values:
        return None
    return min(_as_floats(values))


def maximum(values: list[float]) -> float | None:
    if not values:
        return None
    return max(_as_floats(values))


def value_range(values: list[float]) -> float | None:
    if not values:
        return None
    floats = _as_floats(values)
    return max(floats) - min(floats)


def variance(values: list[float], sample: bool = True) -> float | None:
    """Requires at least 2 values for the sample formula (n-1 denominator), 1 for population."""
    floats = _as_floats(values)
    if sample:
        if len(floats) < 2:
            return None
        return pystats.variance(floats)
    if len(floats) < 1:
        return None
    return pystats.pvariance(floats)


def standard_deviation(values: list[float], sample: bool = True) -> float | None:
    floats = _as_floats(values)
    if sample:
        if len(floats) < 2:
            return None
        return pystats.stdev(floats)
    if len(floats) < 1:
        return None
    return pystats.pstdev(floats)


@dataclass
class DescriptiveStatistics:
    column: str
    variable_type: VariableType | None
    n: int
    missing_count: int
    invalid_count: int
    frequency: dict[str, int]
    percentage: dict[str, float]
    mode: list[Any]
    mean: float | None = None
    median: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    range: float | None = None
    variance: float | None = None
    standard_deviation: float | None = None
    variance_type: VarianceType | None = None
    notes: list[str] = field(default_factory=list)


def compute_descriptive_statistics(
    column: str,
    variable_type: VariableType | None,
    all_values: list[Any],
    sample: bool = True,
) -> DescriptiveStatistics:
    """
    Compute the full descriptive statistics set for one column.

    `all_values` should be every raw value for this column, including missing entries
    (None/""), so n and missing_count are accurate. Frequency, percentage, and mode are
    computed over the non-missing values and apply to every variable type. Mean, median,
    minimum, maximum, range, variance, and standard deviation only apply to numerical
    variables (per the project spec: these are not statistically meaningful for
    categorical/ordinal data) and are left as None, with an explanatory note, otherwise.
    """
    missing_count = sum(1 for v in all_values if v is None or v == "")
    present = [v for v in all_values if not (v is None or v == "")]

    notes: list[str] = []
    numeric_values: list[float] = []

    if variable_type == "numerical":
        numeric_values = [v for v in present if is_numeric_value(v)]
        invalid_count = len(present) - len(numeric_values)
        if invalid_count:
            notes.append(f"{invalid_count} value(s) could not be interpreted as numbers and were excluded from mean/median/variance/etc.")
    else:
        invalid_count = 0
        notes.append("Mean, median, minimum, maximum, range, variance, and standard deviation are not computed for categorical/ordinal variables.")

    stats = DescriptiveStatistics(
        column=column,
        variable_type=variable_type,
        n=len(present),
        missing_count=missing_count,
        invalid_count=invalid_count,
        frequency=frequency(present),
        percentage=percentage(present),
        mode=mode(present),
        notes=notes,
    )

    if variable_type == "numerical":
        stats.mean = mean(numeric_values)
        stats.median = median(numeric_values)
        stats.minimum = minimum(numeric_values)
        stats.maximum = maximum(numeric_values)
        stats.range = value_range(numeric_values)
        stats.variance = variance(numeric_values, sample=sample)
        stats.standard_deviation = standard_deviation(numeric_values, sample=sample)
        stats.variance_type = "sample" if sample else "population"
        if len(numeric_values) < 2 and sample:
            notes.append("Sample variance/standard deviation require at least 2 numeric values; not enough data.")

    return stats
