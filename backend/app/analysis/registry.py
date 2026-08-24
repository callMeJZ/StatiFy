"""
Statistical Analysis Selection & Validation registry.

This is the primary computational contribution of the project (per the spec): before any
statistic is computed, the requested analysis is checked against the classified type of
each selected variable. An analysis is only "allowed" if every selected variable's type is
in its `allowed_types` set and the variable count matches. This keeps the rule set
declarative and centralized in one place (REGISTRY), so adding a new analysis type later
(e.g. an independent-samples t-test) means adding one entry here, not rewriting this module
or any of its callers (Rule 10: keep the architecture modular).

Two categories of validation exist, deliberately kept separate:
  - Compatibility (this module): purely structural, based on variable types/count. Can be
    checked before touching any data, e.g. for a recommendation UI.
  - Conditions (see chi_square.py's check_conditions): statistical assumptions that require
    the actual data (e.g. minimum expected cell counts for Chi-Square). These can only be
    checked once the data is in hand, immediately before running the test.
"""

from dataclasses import dataclass, field
from typing import Literal

from app.data_processing.type_detection import VariableType

AnalysisType = Literal[
    "frequency",
    "percentage",
    "mode",
    "mean",
    "median",
    "minimum",
    "maximum",
    "range",
    "variance",
    "standard_deviation",
    "cross_tabulation",
    "chi_square_test_of_independence",
]

NUMERIC_ONLY: frozenset[VariableType] = frozenset({"numerical"})
CATEGORICAL_LIKE: frozenset[VariableType] = frozenset({"categorical", "ordinal"})
ANY_TYPE: frozenset[VariableType] = frozenset({"categorical", "ordinal", "numerical"})


@dataclass(frozen=True)
class AnalysisDefinition:
    name: AnalysisType
    label: str
    required_variable_count: int
    allowed_types: frozenset[VariableType]
    description: str


REGISTRY: dict[AnalysisType, AnalysisDefinition] = {
    "frequency": AnalysisDefinition("frequency", "Frequency", 1, ANY_TYPE, "Count of each distinct value."),
    "percentage": AnalysisDefinition("percentage", "Percentage", 1, ANY_TYPE, "Percentage share of each distinct value."),
    "mode": AnalysisDefinition("mode", "Mode", 1, ANY_TYPE, "The most frequently occurring value(s)."),
    "mean": AnalysisDefinition("mean", "Mean", 1, NUMERIC_ONLY, "Arithmetic average."),
    "median": AnalysisDefinition("median", "Median", 1, NUMERIC_ONLY, "The middle value when sorted."),
    "minimum": AnalysisDefinition("minimum", "Minimum", 1, NUMERIC_ONLY, "The smallest value."),
    "maximum": AnalysisDefinition("maximum", "Maximum", 1, NUMERIC_ONLY, "The largest value."),
    "range": AnalysisDefinition("range", "Range", 1, NUMERIC_ONLY, "Maximum minus minimum."),
    "variance": AnalysisDefinition("variance", "Variance", 1, NUMERIC_ONLY, "Average squared deviation from the mean."),
    "standard_deviation": AnalysisDefinition("standard_deviation", "Standard Deviation", 1, NUMERIC_ONLY, "Square root of the variance."),
    "cross_tabulation": AnalysisDefinition("cross_tabulation", "Cross-Tabulation", 2, CATEGORICAL_LIKE, "Contingency table of two categorical/ordinal variables."),
    "chi_square_test_of_independence": AnalysisDefinition(
        "chi_square_test_of_independence", "Chi-Square Test of Independence", 2, CATEGORICAL_LIKE, "Tests whether two categorical/ordinal variables are statistically associated."
    ),
}


@dataclass
class AnalysisValidation:
    analysis_type: AnalysisType
    label: str
    allowed: bool
    reason: str | None = None
    warnings: list[str] = field(default_factory=list)


def validate_compatibility(analysis_type: AnalysisType, variable_types: list[VariableType | None]) -> AnalysisValidation:
    """Structural check only: variable count and classified type. Does not look at any data."""
    definition = REGISTRY.get(analysis_type)
    if definition is None:
        return AnalysisValidation(analysis_type, analysis_type, False, f"Unknown analysis type '{analysis_type}'.")

    if len(variable_types) != definition.required_variable_count:
        plural = "variable" if definition.required_variable_count == 1 else "variables"
        return AnalysisValidation(analysis_type, definition.label, False, f"{definition.label} requires exactly {definition.required_variable_count} {plural}, but {len(variable_types)} were selected.")

    for variable_type in variable_types:
        if variable_type is None:
            return AnalysisValidation(analysis_type, definition.label, False, "Every selected variable must be classified (categorical, ordinal, or numerical) before analysis.")
        if variable_type not in definition.allowed_types:
            if definition.allowed_types == NUMERIC_ONLY:
                return AnalysisValidation(analysis_type, definition.label, False, f"{definition.label} is not appropriate for this {variable_type} variable. Consider frequency or percentage analysis.")
            return AnalysisValidation(analysis_type, definition.label, False, f"{definition.label} does not support {variable_type} variables.")

    return AnalysisValidation(analysis_type, definition.label, True)


def evaluate_all_analyses(variable_types: list[VariableType | None]) -> list[AnalysisValidation]:
    """
    Evaluate every registered analysis against the given selection, allowed ones first.

    Used for the "Recommend Analysis" step: shows not just what's available, but why the
    rest were rejected, so the researcher understands the system's reasoning rather than
    just seeing a shortened list.
    """
    results = [validate_compatibility(name, variable_types) for name in REGISTRY]
    return sorted(results, key=lambda r: not r.allowed)
