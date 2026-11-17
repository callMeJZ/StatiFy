"""
One-way independent-groups ANOVA with optional post-hoc pairwise comparisons.

Validates:
  - One numerical dependent variable
  - One categorical grouping variable
  - At least 3 groups (recommends independent t-test for exactly 2)
  - At least 2 usable observations per group
  - Homogeneity of variance (Levene's test, median variant)

Post-hoc:
  When the overall F-test is significant, pairwise comparisons are computed using
  the pooled MSE from the ANOVA with Bonferroni-corrected significance levels.
  This is a conservative but statistically rigorous post-hoc procedure.  The
  architecture is modular so Tukey HSD (which requires the studentized range
  distribution) can be swapped in later without rewriting the ANOVA engine.

Interpretation uses non-causal language throughout.
"""

import math
import statistics as pystats
from dataclasses import dataclass, field

from app.analysis.distributions import f_survival, t_two_tailed_p


class AnovaError(ValueError):
    """Raised when ANOVA cannot be performed due to a data/structural problem."""


# ---------------------------------------------------------------------------
# Result structures
# ---------------------------------------------------------------------------

@dataclass
class GroupSummary:
    label: str
    n: int
    mean: float
    std_dev: float
    minimum: float
    maximum: float


@dataclass
class PostHocComparison:
    group1: str
    group2: str
    mean_difference: float
    t_statistic: float
    p_value: float
    bonferroni_alpha: float
    significant: bool


@dataclass
class LeveneResult:
    f_statistic: float | None
    p_value: float | None
    equal_variances: bool


@dataclass
class AnovaConditions:
    groups_sufficient: bool
    observations_sufficient: bool
    levene_test: LeveneResult
    variance_note: str
    normality_notes: dict[str, str]
    additional_warnings: list[str] = field(default_factory=list)


@dataclass
class OneWayAnovaResult:
    numerical_variable: str
    grouping_variable: str
    group_summaries: list[GroupSummary]
    n_total: int
    k_groups: int
    ss_between: float
    ss_within: float
    ms_between: float
    ms_within: float
    f_statistic: float
    df_between: int
    df_within: int
    p_value: float
    alpha: float
    significant: bool
    decision: str
    interpretation: str
    conditions: AnovaConditions
    post_hoc: list[PostHocComparison] | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normality_note(label: str, n: int) -> str:
    if n >= 30:
        return (
            f"Group '{label}' (n = {n}): sample size ≥ 30; Central Limit Theorem "
            "may improve robustness, but does not verify normality. Assess outliers and a Q-Q plot."
        )
    return (
        f"Group '{label}' (n = {n}): small sample; the normality assumption "
        "should be verified."
    )


def _levene_test_groups(groups: dict[str, list[float]]) -> LeveneResult:
    """Levene's test (median variant) for homogeneity of variance across k groups."""
    labels = sorted(groups.keys())
    k = len(labels)

    # Compute absolute deviations from each group's median
    z_groups: dict[str, list[float]] = {}
    for label in labels:
        med = pystats.median(groups[label])
        z_groups[label] = [abs(x - med) for x in groups[label]]

    N = sum(len(g) for g in z_groups.values())
    z_means = {label: pystats.fmean(z_groups[label]) for label in labels}
    grand_mean = sum(len(z_groups[l]) * z_means[l] for l in labels) / N

    ss_between = sum(len(z_groups[l]) * (z_means[l] - grand_mean) ** 2 for l in labels)
    ss_within = sum(
        sum((z - z_means[l]) ** 2 for z in z_groups[l]) for l in labels
    )

    if ss_within == 0:
        return LeveneResult(f_statistic=None, p_value=0.0 if ss_between > 0 else None, equal_variances=False)

    f_stat = (ss_between / (k - 1)) / (ss_within / (N - k))
    p = f_survival(f_stat, k - 1, N - k)
    return LeveneResult(
        f_statistic=round(f_stat, 4),
        p_value=round(p, 6),
        equal_variances=p >= 0.05,
    )


# ---------------------------------------------------------------------------
# Post-hoc pairwise comparisons (Bonferroni-corrected)
# ---------------------------------------------------------------------------

def _post_hoc_pairwise(
    groups: dict[str, list[float]],
    ms_within: float,
    df_within: int,
    alpha: float,
) -> list[PostHocComparison]:
    """Pairwise comparisons using pooled MSE with Bonferroni correction."""
    labels = sorted(groups.keys())
    k = len(labels)
    n_comparisons = k * (k - 1) // 2
    bonferroni_alpha = alpha / n_comparisons if n_comparisons > 0 else alpha

    means = {label: pystats.fmean(groups[label]) for label in labels}
    comparisons = []
    for i in range(k):
        for j in range(i + 1, k):
            l1, l2 = labels[i], labels[j]
            n1, n2 = len(groups[l1]), len(groups[l2])
            m1, m2 = means[l1], means[l2]
            mean_diff = m1 - m2
            se = math.sqrt(ms_within * (1 / n1 + 1 / n2))

            if se == 0:
                comparisons.append(PostHocComparison(
                    group1=l1, group2=l2, mean_difference=round(mean_diff, 6),
                    t_statistic=0.0, p_value=1.0,
                    bonferroni_alpha=round(bonferroni_alpha, 6), significant=False,
                ))
                continue

            t_stat = mean_diff / se
            p = t_two_tailed_p(t_stat, df_within)
            sig = p < bonferroni_alpha

            comparisons.append(PostHocComparison(
                group1=l1,
                group2=l2,
                mean_difference=round(mean_diff, 6),
                t_statistic=round(t_stat, 4),
                p_value=p,
                bonferroni_alpha=round(bonferroni_alpha, 6),
                significant=sig,
            ))

    return comparisons


# ---------------------------------------------------------------------------
# Main computation
# ---------------------------------------------------------------------------

def compute_one_way_anova(
    numerical_variable: str,
    grouping_variable: str,
    groups: dict[str, list[float]],
    alpha: float = 0.05,
) -> OneWayAnovaResult:
    """
    One-way independent-groups ANOVA.

    Parameters
    ----------
    groups : dict mapping group label → list of numerical values (missing values
             already excluded by the caller).
    """
    labels = sorted(groups.keys())
    k = len(labels)
    if k > 50:
        raise AnovaError("ANOVA supports at most 50 groups; combine categories or choose a more suitable design.")
    if any(not math.isfinite(v) for values in groups.values() for v in values):
        raise AnovaError("All observations must be finite numbers.")

    if k < 3:
        if k == 2:
            raise AnovaError(
                "One-way ANOVA requires at least 3 groups, but only 2 were found. "
                "Consider using an independent-samples t-test instead."
            )
        raise AnovaError(
            f"One-way ANOVA requires at least 3 groups, but only {k} were found."
        )

    warnings: list[str] = []
    for label in labels:
        n_g = len(groups[label])
        if n_g < 2:
            raise AnovaError(
                f"Group '{label}' has fewer than 2 observations (n = {n_g}). "
                "Each group must have at least 2 observations."
            )

    # Compute group summaries
    all_values: list[float] = []
    summaries: list[GroupSummary] = []
    for label in labels:
        vals = groups[label]
        all_values.extend(vals)
        summaries.append(GroupSummary(
            label=label,
            n=len(vals),
            mean=round(pystats.fmean(vals), 6),
            std_dev=round(pystats.stdev(vals), 6),
            minimum=round(min(vals), 6),
            maximum=round(max(vals), 6),
        ))

    N = len(all_values)
    grand_mean = pystats.fmean(all_values)

    # Sum of squares
    ss_between = sum(
        len(groups[l]) * (pystats.fmean(groups[l]) - grand_mean) ** 2
        for l in labels
    )
    group_means = {label: pystats.fmean(groups[label]) for label in labels}
    ss_within = sum(
        sum((x - group_means[l]) ** 2 for x in groups[l])
        for l in labels
    )

    df_between = k - 1
    df_within = N - k

    if df_within <= 0:
        raise AnovaError(
            f"Not enough observations (N = {N}) relative to the number of groups "
            f"(k = {k}) to estimate within-group variance."
        )

    ms_between = ss_between / df_between
    ms_within = ss_within / df_within

    if ms_within == 0:
        raise AnovaError("Within-group variance is zero; ANOVA inference is undefined. No result was saved.")
    f_stat = ms_between / ms_within
    p = f_survival(f_stat, df_between, df_within)

    sig = p < alpha

    # Conditions
    levene = _levene_test_groups(groups)
    normality_notes = {label: _normality_note(label, len(groups[label])) for label in labels}

    variance_note = (
        f"Levene's test: F = {levene.f_statistic}, p = {levene.p_value}. "
    )
    if not levene.equal_variances:
        raise AnovaError("Equal variances were not established by Levene's test. Standard ANOVA and pooled post-hoc comparisons are unavailable; consider Welch ANOVA. No result was saved.")
    variance_note += "Levene's test did not detect unequal variances; assess the study design and distributions as well."

    conditions = AnovaConditions(
        groups_sufficient=k >= 3,
        observations_sufficient=all(len(groups[l]) >= 2 for l in labels),
        levene_test=levene,
        variance_note=variance_note,
        normality_notes=normality_notes,
        additional_warnings=warnings,
    )

    if sig:
        decision = "Reject the null hypothesis."
        interpretation = (
            f"There is a statistically significant difference in {numerical_variable} "
            f"across the groups of {grouping_variable}, "
            f"F({df_between}, {df_within}) = {f_stat:.4f}, p = {p:.4f} < α = {alpha}."
        )
    else:
        decision = "Fail to reject the null hypothesis."
        interpretation = (
            f"There is no statistically significant difference in {numerical_variable} "
            f"across the groups of {grouping_variable}, "
            f"F({df_between}, {df_within}) = {f_stat:.4f}, p = {p:.4f} ≥ α = {alpha}."
        )

    # Post-hoc: only when significant
    post_hoc = None
    if sig and ms_within > 0:
        post_hoc = _post_hoc_pairwise(groups, ms_within, df_within, alpha)

    return OneWayAnovaResult(
        numerical_variable=numerical_variable,
        grouping_variable=grouping_variable,
        group_summaries=summaries,
        n_total=N,
        k_groups=k,
        ss_between=round(ss_between, 6),
        ss_within=round(ss_within, 6),
        ms_between=round(ms_between, 6),
        ms_within=round(ms_within, 6),
        f_statistic=round(f_stat, 4) if math.isfinite(f_stat) else f_stat,
        df_between=df_between,
        df_within=df_within,
        p_value=p,
        alpha=alpha,
        significant=sig,
        decision=decision,
        interpretation=interpretation,
        conditions=conditions,
        post_hoc=post_hoc,
    )

