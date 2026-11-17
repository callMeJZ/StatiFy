"""
Statistical Analysis Selection & Validation registry.

This is the primary computational contribution of the project (per the spec): before any
statistic is computed, the requested analysis is checked against the classified type of
each selected variable. An analysis is only "allowed" if every selected variable's type is
in its `allowed_types` set and the variable count matches. This keeps the rule set
declarative and centralized in one place (REGISTRY), so adding a new analysis type later
means adding one entry here, not rewriting this module or any of its callers.

Two categories of validation exist, deliberately kept separate:
  - Compatibility (this module): purely structural, based on variable types/count. Can be
    checked before touching any data, e.g. for a recommendation UI.
  - Conditions (see chi_square.py, t_test.py, anova.py, regression.py): statistical
    assumptions that require the actual data. These can only be checked once the data is
    in hand, immediately before running the test.

Inferential analyses additionally require role-based validation: e.g. an independent
t-test needs exactly 1 numerical variable (the measurement) and 1 categorical variable
(the grouping variable), in a specific structure. The `variable_roles` field on
AnalysisDefinition encodes these constraints.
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
    "one_sample_ttest",
    "independent_ttest",
    "paired_ttest",
    "one_way_anova",
    "simple_linear_regression",
    "multiple_linear_regression",
]

NUMERIC_ONLY: frozenset[VariableType] = frozenset({"numerical"})
CATEGORICAL_LIKE: frozenset[VariableType] = frozenset({"categorical", "ordinal"})
ANY_TYPE: frozenset[VariableType] = frozenset({"categorical", "ordinal", "numerical"})


@dataclass(frozen=True)
class VariableRole:
    """Describes what type(s) a specific variable position must have."""
    label: str  # e.g. "numerical measurement", "grouping variable"
    allowed_types: frozenset[VariableType]


@dataclass(frozen=True)
class AnalysisDefinition:
    name: AnalysisType
    label: str
    required_variable_count: int
    allowed_types: frozenset[VariableType]
    description: str
    variable_roles: tuple[VariableRole, ...] = ()  # if set, per-position role validation
    maximum_variable_count: int | None = None


REGISTRY: dict[AnalysisType, AnalysisDefinition] = {
    "multiple_linear_regression": AnalysisDefinition("multiple_linear_regression", "Multiple Linear Regression", 3, NUMERIC_ONLY, "Models one numerical outcome using 2–10 numerical predictors.", maximum_variable_count=11),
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
        "chi_square_test_of_independence", "Chi-Square Test of Independence", 2, CATEGORICAL_LIKE,
        "Tests whether two categorical/ordinal variables are statistically associated.",
    ),
    "one_sample_ttest": AnalysisDefinition(
        "one_sample_ttest", "One-Sample t-Test", 1, NUMERIC_ONLY,
        "Compares the mean of one numerical variable against a specified reference value.",
    ),
    "independent_ttest": AnalysisDefinition(
        "independent_ttest", "Independent-Samples t-Test", 2, ANY_TYPE,
        "Compares the means of one numerical variable across exactly two independent groups.",
        variable_roles=(
            VariableRole("numerical measurement", NUMERIC_ONLY),
            VariableRole("categorical grouping variable", CATEGORICAL_LIKE),
        ),
    ),
    "paired_ttest": AnalysisDefinition(
        "paired_ttest", "Paired-Samples t-Test", 2, NUMERIC_ONLY,
        "Compares two related numerical measurements from the same or matched subjects.",
    ),
    "one_way_anova": AnalysisDefinition(
        "one_way_anova", "One-Way ANOVA", 2, ANY_TYPE,
        "Compares the mean of one numerical variable across three or more independent groups.",
        variable_roles=(
            VariableRole("numerical measurement", NUMERIC_ONLY),
            VariableRole("categorical grouping variable", CATEGORICAL_LIKE),
        ),
    ),
    "simple_linear_regression": AnalysisDefinition(
        "simple_linear_regression", "Simple Linear Regression", 2, NUMERIC_ONLY,
        "Models the linear relationship between one numerical predictor and one numerical outcome.",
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

    if definition.maximum_variable_count is not None:
        if not definition.required_variable_count <= len(variable_types) <= definition.maximum_variable_count:
            return AnalysisValidation(analysis_type, definition.label, False, f"{definition.label} requires one outcome and 2–10 predictors (3–11 numerical variables in total).")
    elif len(variable_types) != definition.required_variable_count:
        plural = "variable" if definition.required_variable_count == 1 else "variables"
        return AnalysisValidation(analysis_type, definition.label, False, f"{definition.label} requires exactly {definition.required_variable_count} {plural}, but {len(variable_types)} were selected.")

    # Check for unclassified variables first
    for variable_type in variable_types:
        if variable_type is None:
            return AnalysisValidation(analysis_type, definition.label, False, "Every selected variable must be classified (categorical, ordinal, or numerical) before analysis.")

    # Role-based validation: if variable_roles are defined, check each position
    if definition.variable_roles:
        return _validate_with_roles(definition, variable_types)

    # Simple type check: all variables must be in allowed_types
    for variable_type in variable_types:
        if variable_type not in definition.allowed_types:
            if definition.allowed_types == NUMERIC_ONLY:
                return AnalysisValidation(analysis_type, definition.label, False, f"{definition.label} is not appropriate for this {variable_type} variable. Consider frequency or percentage analysis.")
            return AnalysisValidation(analysis_type, definition.label, False, f"{definition.label} does not support {variable_type} variables.")

    return AnalysisValidation(analysis_type, definition.label, True)


def _validate_with_roles(definition: AnalysisDefinition, variable_types: list[VariableType | None]) -> AnalysisValidation:
    """
    Role-based validation: try to find a valid assignment of the provided variables
    to the defined roles.  For a 2-variable analysis with roles, we check both
    orderings (user can select variables in any order) and accept if at least one works.
    """
    roles = definition.variable_roles
    n = len(variable_types)

    # Try to match variable types to roles in any permutation
    # For 2 variables this is at most 2 permutations
    from itertools import permutations
    for perm in permutations(range(n)):
        valid = True
        for role_idx, var_idx in enumerate(perm):
            if variable_types[var_idx] not in roles[role_idx].allowed_types:
                valid = False
                break
        if valid:
            return AnalysisValidation(definition.name, definition.label, True)

    # Build a helpful rejection message
    role_descriptions = [
        f"one {role.label} ({'/'.join(sorted(role.allowed_types))})"
        for role in roles
    ]
    given_types = [str(t) for t in variable_types]
    return AnalysisValidation(
        definition.name,
        definition.label,
        False,
        f"{definition.label} requires {' and '.join(role_descriptions)}, "
        f"but the selected variables are: {', '.join(given_types)}."
    )


def evaluate_all_analyses(variable_types: list[VariableType | None]) -> list[AnalysisValidation]:
    """
    Evaluate every registered analysis against the given selection, allowed ones first.

    Used for the "Recommend Analysis" step: shows not just what's available, but why the
    rest were rejected, so the researcher understands the system's reasoning rather than
    just seeing a shortened list.
    """
    results = [validate_compatibility(name, variable_types) for name in REGISTRY]
    return sorted(results, key=lambda r: not r.allowed)
