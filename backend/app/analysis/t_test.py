"""
T-test implementations: one-sample, independent-samples, and paired-samples.

Each function validates inputs, computes the test statistic, determines the p-value
via the pure-Python t-distribution (app/analysis/distributions.py), assesses
statistical conditions, and returns a structured result object that the analysis
service can persist as an AnalysisResult JSON payload.

Statistical conventions:
  - Two-tailed tests (null: no difference).
  - Default α = 0.05.
  - Non-causal interpretation language.
  - Missing observations are handled by the caller (analysis service) and are not
    expected to appear in the values passed here.

Variance homogeneity for the independent-samples test:
  Levene's test (median variant) is used to decide between Student's t-test (pooled
  variance, equal variances assumed) and Welch's t-test (separate variances,
  Welch–Satterthwaite degrees of freedom).  The decision and its basis are recorded in
  the result so the researcher can review it.
"""

import math
import statistics as pystats
from dataclasses import dataclass, field

from app.analysis.distributions import f_survival, t_critical, t_two_tailed_p


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

class TTestError(ValueError):
    """Raised when the t-test cannot be performed due to a data/structural problem."""


@dataclass
class TTestConditions:
    """Condition/assumption information accompanying a t-test result."""
    sample_size_adequate: bool
    normality_note: str
    additional_warnings: list[str] = field(default_factory=list)


def _normality_note(n: int) -> str:
    return (
        f"Sample size n = {n}. Assess independence, outliers, and the distribution "
        "using the study design and a Q-Q plot. Larger samples may improve the "
        "normal approximation for the mean, but a threshold of 30 does not "
        "verify normality or guarantee robustness."
    )


def _ci(mean_diff: float, se: float, df: float, alpha: float) -> tuple[float, float]:
    tc = t_critical(alpha, df)
    margin = tc * se
    return (round(mean_diff - margin, 6), round(mean_diff + margin, 6))


# ---------------------------------------------------------------------------
# One-sample t-test
# ---------------------------------------------------------------------------

@dataclass
class OneSampleTTestResult:
    variable: str
    n: int
    mean: float
    reference_value: float
    mean_difference: float
    standard_error: float
    t_statistic: float
    degrees_of_freedom: int
    p_value: float
    alpha: float
    significant: bool
    confidence_interval: tuple[float, float]
    decision: str
    interpretation: str
    conditions: TTestConditions


def compute_one_sample_ttest(
    variable_name: str,
    values: list[float],
    mu_0: float,
    alpha: float = 0.05,
) -> OneSampleTTestResult:
    """Compare the mean of *values* against a specified reference value *mu_0*."""
    _finite(values + [mu_0])
    n = len(values)
    if n < 2:
        raise TTestError(
            f"One-sample t-test requires at least 2 observations, but only {n} "
            "valid observation(s) are available."
        )

    sample_mean = pystats.fmean(values)
    sample_sd = pystats.stdev(values)

    if sample_sd == 0:
        raise TTestError(
            "All observations have the same value; the standard deviation is zero "
            "and the t-statistic is undefined."
        )

    se = sample_sd / math.sqrt(n)
    t_stat = (sample_mean - mu_0) / se
    df = n - 1
    p = t_two_tailed_p(t_stat, df)
    sig = p < alpha
    ci = _ci(sample_mean - mu_0, se, df, alpha)

    if sig:
        decision = "Reject the null hypothesis."
        interpretation = (
            f"The sample mean ({sample_mean:.4f}) is significantly different from "
            f"the reference value ({mu_0}) (t({df}) = {t_stat:.4f}, "
            f"p = {p:.4f} < α = {alpha})."
        )
    else:
        decision = "Fail to reject the null hypothesis."
        interpretation = (
            f"There is no significant difference between the sample mean "
            f"({sample_mean:.4f}) and the reference value ({mu_0}) "
            f"(t({df}) = {t_stat:.4f}, p = {p:.4f} ≥ α = {alpha})."
        )

    conditions = TTestConditions(
        sample_size_adequate=n >= 2,
        normality_note=_normality_note(n),
    )

    return OneSampleTTestResult(
        variable=variable_name,
        n=n,
        mean=round(sample_mean, 6),
        reference_value=mu_0,
        mean_difference=round(sample_mean - mu_0, 6),
        standard_error=round(se, 6),
        t_statistic=round(t_stat, 4),
        degrees_of_freedom=df,
        p_value=p,
        alpha=alpha,
        significant=sig,
        confidence_interval=ci,
        decision=decision,
        interpretation=interpretation,
        conditions=conditions,
    )


# ---------------------------------------------------------------------------
# Independent-samples t-test  (Student's or Welch's, auto-selected)
# ---------------------------------------------------------------------------

@dataclass
class LeveneResult:
    f_statistic: float | None
    p_value: float | None
    equal_variances: bool


@dataclass
class IndependentTTestConditions:
    sample_sizes_adequate: bool
    normality_notes: dict[str, str]
    levene_test: LeveneResult
    variance_note: str
    additional_warnings: list[str] = field(default_factory=list)


@dataclass
class IndependentTTestResult:
    numerical_variable: str
    grouping_variable: str
    group_labels: list[str]
    group_ns: list[int]
    group_means: list[float]
    group_std_devs: list[float]
    mean_difference: float
    t_statistic: float
    degrees_of_freedom: float  # can be fractional for Welch's
    p_value: float
    alpha: float
    significant: bool
    confidence_interval: tuple[float, float]
    variant: str  # "Student's t-test" or "Welch's t-test"
    decision: str
    interpretation: str
    conditions: IndependentTTestConditions


def _levene_test(group1: list[float], group2: list[float]) -> LeveneResult:
    """Levene's test (median variant) for homogeneity of variance."""
    med1 = pystats.median(group1)
    med2 = pystats.median(group2)
    z1 = [abs(x - med1) for x in group1]
    z2 = [abs(x - med2) for x in group2]

    n1, n2 = len(z1), len(z2)
    N = n1 + n2
    mean1 = pystats.fmean(z1)
    mean2 = pystats.fmean(z2)
    grand_mean = (n1 * mean1 + n2 * mean2) / N

    ss_between = n1 * (mean1 - grand_mean) ** 2 + n2 * (mean2 - grand_mean) ** 2
    ss_within = sum((z - mean1) ** 2 for z in z1) + sum((z - mean2) ** 2 for z in z2)

    if ss_within == 0:
        # An undefined test does not establish equal variances. Use Welch
        # when both sums vanish; unequal constant deviations have a zero tail limit.
        return LeveneResult(f_statistic=None, p_value=0.0 if ss_between > 0 else None, equal_variances=False)

    f_stat = (ss_between / 1) / (ss_within / (N - 2))
    p = f_survival(f_stat, 1, N - 2)
    return LeveneResult(
        f_statistic=round(f_stat, 4),
        p_value=round(p, 6),
        equal_variances=p >= 0.05,
    )


def compute_independent_ttest(
    numerical_variable: str,
    grouping_variable: str,
    group1_label: str,
    group1_values: list[float],
    group2_label: str,
    group2_values: list[float],
    alpha: float = 0.05,
) -> IndependentTTestResult:
    """Compare means of a numerical variable across exactly two independent groups."""
    _finite(group1_values + group2_values)
    n1, n2 = len(group1_values), len(group2_values)

    if n1 < 2:
        raise TTestError(
            f"Group '{group1_label}' has fewer than 2 observations (n = {n1}). "
            "The independent-samples t-test requires at least 2 observations per group."
        )
    if n2 < 2:
        raise TTestError(
            f"Group '{group2_label}' has fewer than 2 observations (n = {n2}). "
            "The independent-samples t-test requires at least 2 observations per group."
        )

    mean1 = pystats.fmean(group1_values)
    mean2 = pystats.fmean(group2_values)
    var1 = pystats.variance(group1_values)
    var2 = pystats.variance(group2_values)
    sd1 = math.sqrt(var1)
    sd2 = math.sqrt(var2)

    if var1 == 0 and var2 == 0:
        raise TTestError(
            "Both groups have zero variance (all observations within each group "
            "are identical). The t-statistic is undefined."
        )

    levene = _levene_test(group1_values, group2_values)

    if levene.equal_variances:
        # Student's t-test: pooled variance
        pooled_var = ((n1 - 1) * var1 + (n2 - 1) * var2) / (n1 + n2 - 2)
        se = math.sqrt(pooled_var * (1 / n1 + 1 / n2))
        df = float(n1 + n2 - 2)
        variant = "Student's t-test"
        variance_note = (
            f"Levene's test indicates equal variances (F = {levene.f_statistic}, "
            f"p = {levene.p_value}). Student's t-test (pooled variance) was used."
        )
    else:
        # Welch's t-test: separate variances, Welch-Satterthwaite df
        se = math.sqrt(var1 / n1 + var2 / n2)
        numerator = (var1 / n1 + var2 / n2) ** 2
        denominator = (var1 / n1) ** 2 / (n1 - 1) + (var2 / n2) ** 2 / (n2 - 1)
        df = numerator / denominator if denominator > 0 else float(n1 + n2 - 2)
        variant = "Welch's t-test"
        variance_note = (
            f"Equal variances were not established by Levene's test (F = {levene.f_statistic}, "
            f"p = {levene.p_value}). Welch's t-test (separate variances, "
            f"Welch–Satterthwaite df = {df:.2f}) was used."
        )

    if se == 0:
        raise TTestError(
            "The standard error of the mean difference is zero; the t-statistic "
            "is undefined."
        )

    mean_diff = mean1 - mean2
    t_stat = mean_diff / se
    p = t_two_tailed_p(t_stat, df)
    sig = p < alpha
    ci = _ci(mean_diff, se, df, alpha)

    if sig:
        decision = "Reject the null hypothesis."
        interpretation = (
            f"There is a statistically significant difference in {numerical_variable} "
            f"between {group1_label} (M = {mean1:.4f}) and {group2_label} "
            f"(M = {mean2:.4f}), t({df:.2f}) = {t_stat:.4f}, p = {p:.4f} < "
            f"α = {alpha}."
        )
    else:
        decision = "Fail to reject the null hypothesis."
        interpretation = (
            f"There is no statistically significant difference in {numerical_variable} "
            f"between {group1_label} (M = {mean1:.4f}) and {group2_label} "
            f"(M = {mean2:.4f}), t({df:.2f}) = {t_stat:.4f}, p = {p:.4f} ≥ "
            f"α = {alpha}."
        )

    conditions = IndependentTTestConditions(
        sample_sizes_adequate=n1 >= 2 and n2 >= 2,
        normality_notes={
            group1_label: _normality_note(n1),
            group2_label: _normality_note(n2),
        },
        levene_test=levene,
        variance_note=variance_note,
    )

    return IndependentTTestResult(
        numerical_variable=numerical_variable,
        grouping_variable=grouping_variable,
        group_labels=[group1_label, group2_label],
        group_ns=[n1, n2],
        group_means=[round(mean1, 6), round(mean2, 6)],
        group_std_devs=[round(sd1, 6), round(sd2, 6)],
        mean_difference=round(mean_diff, 6),
        t_statistic=round(t_stat, 4),
        degrees_of_freedom=round(df, 4),
        p_value=p,
        alpha=alpha,
        significant=sig,
        confidence_interval=ci,
        variant=variant,
        decision=decision,
        interpretation=interpretation,
        conditions=conditions,
    )


# ---------------------------------------------------------------------------
# Paired-samples t-test
# ---------------------------------------------------------------------------

@dataclass
class PairedTTestConditions:
    n_pairs: int
    sample_size_adequate: bool
    normality_note: str
    additional_warnings: list[str] = field(default_factory=list)


@dataclass
class PairedTTestResult:
    variable1: str
    variable2: str
    n_pairs: int
    mean1: float
    mean2: float
    mean_difference: float
    std_dev_difference: float
    standard_error: float
    t_statistic: float
    degrees_of_freedom: int
    p_value: float
    alpha: float
    significant: bool
    confidence_interval: tuple[float, float]
    decision: str
    interpretation: str
    conditions: PairedTTestConditions


def compute_paired_ttest(
    variable1: str,
    variable2: str,
    values1: list[float],
    values2: list[float],
    alpha: float = 0.05,
) -> PairedTTestResult:
    """Compare two related numerical measurements from the same or matched subjects."""
    _finite(values1 + values2)
    if len(values1) != len(values2):
        raise TTestError(
            f"Paired t-test requires equal-length paired observations, but got "
            f"{len(values1)} values for '{variable1}' and {len(values2)} for "
            f"'{variable2}'."
        )

    n = len(values1)
    if n < 2:
        raise TTestError(
            f"Paired t-test requires at least 2 complete pairs, but only {n} "
            "pair(s) are available after excluding rows with missing values."
        )

    diffs = [a - b for a, b in zip(values1, values2)]
    mean_diff = pystats.fmean(diffs)
    sd_diff = pystats.stdev(diffs)

    if sd_diff == 0:
        raise TTestError(
            "All paired differences are identical (standard deviation is zero). "
            "The t-statistic is undefined."
        )

    se = sd_diff / math.sqrt(n)
    t_stat = mean_diff / se
    df = n - 1
    p = t_two_tailed_p(t_stat, df)
    sig = p < alpha
    ci = _ci(mean_diff, se, df, alpha)

    mean1 = pystats.fmean(values1)
    mean2 = pystats.fmean(values2)

    if sig:
        decision = "Reject the null hypothesis."
        interpretation = (
            f"There is a statistically significant difference between {variable1} "
            f"(M = {mean1:.4f}) and {variable2} (M = {mean2:.4f}), "
            f"t({df}) = {t_stat:.4f}, p = {p:.4f} < α = {alpha}."
        )
    else:
        decision = "Fail to reject the null hypothesis."
        interpretation = (
            f"There is no statistically significant difference between {variable1} "
            f"(M = {mean1:.4f}) and {variable2} (M = {mean2:.4f}), "
            f"t({df}) = {t_stat:.4f}, p = {p:.4f} ≥ α = {alpha}."
        )

    normality_note_text = _normality_note(n)
    if n < 30:
        normality_note_text = (
            f"The normality assumption applies to the distribution of paired "
            f"differences (n = {n} pairs). " + normality_note_text
        )

    conditions = PairedTTestConditions(
        n_pairs=n,
        sample_size_adequate=n >= 2,
        normality_note=normality_note_text,
    )

    return PairedTTestResult(
        variable1=variable1,
        variable2=variable2,
        n_pairs=n,
        mean1=round(mean1, 6),
        mean2=round(mean2, 6),
        mean_difference=round(mean_diff, 6),
        std_dev_difference=round(sd_diff, 6),
        standard_error=round(se, 6),
        t_statistic=round(t_stat, 4),
        degrees_of_freedom=df,
        p_value=p,
        alpha=alpha,
        significant=sig,
        confidence_interval=ci,
        decision=decision,
        interpretation=interpretation,
        conditions=conditions,
    )



def _finite(values):
    if any(not math.isfinite(value) for value in values):
        raise TTestError("All observations and reference values must be finite numbers.")
