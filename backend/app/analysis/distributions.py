"""
Probability distribution functions for the t- and F-distributions.

Like the chi-square module (app/analysis/chi_square.py) this file deliberately avoids
scipy and implements the required survival / CDF functions via the regularized incomplete
beta function using the standard continued-fraction algorithm (Lentz's method, identical
to the implementation in Numerical Recipes ch. 6).  All results are verified against
scipy reference values in tests/test_distributions.py.

Provides:
    t_survival(t, df)        – P(T > t) for a t-distribution with *df* degrees of freedom
    t_cdf(t, df)             – P(T ≤ t)
    t_two_tailed_p(t, df)    – two-tailed p-value: 2 × P(T > |t|)
    t_critical(alpha, df)    – critical t-value for a two-tailed test at significance *alpha*
    f_survival(f, df1, df2)  – P(F > f) for an F-distribution
"""

import math

# ---------------------------------------------------------------------------
# Regularized incomplete beta function  I_x(a, b)
# ---------------------------------------------------------------------------

_TINY = 1e-300
_EPS = 3e-14
_MAX_ITER = 300


def _beta_cf(a: float, b: float, x: float) -> float:
    """Evaluate the continued fraction for I_x(a, b) using modified Lentz's method."""
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0

    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < _TINY:
        d = _TINY
    d = 1.0 / d
    h = d

    for m in range(1, _MAX_ITER + 1):
        m2 = 2 * m
        # even step
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < _TINY:
            d = _TINY
        c = 1.0 + aa / c
        if abs(c) < _TINY:
            c = _TINY
        d = 1.0 / d
        h *= d * c

        # odd step
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < _TINY:
            d = _TINY
        c = 1.0 + aa / c
        if abs(c) < _TINY:
            c = _TINY
        d = 1.0 / d
        delta = d * c
        h *= delta

        if abs(delta - 1.0) < _EPS:
            return h

    return h  # best estimate after max iterations


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0

    log_front = (
        a * math.log(x)
        + b * math.log1p(-x)
        + math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
    )
    front = math.exp(log_front)

    # Use the symmetry trick for numerical stability: evaluate whichever continued
    # fraction converges faster based on the relative magnitudes of x, a, and b.
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _beta_cf(a, b, x) / a
    else:
        return 1.0 - front * _beta_cf(b, a, 1.0 - x) / b


# ---------------------------------------------------------------------------
# t-distribution
# ---------------------------------------------------------------------------

def t_survival(t: float, df: float) -> float:
    """Upper-tail probability P(T > t) for a t-distribution with *df* degrees of freedom."""
    if df <= 0:
        raise ValueError(f"Degrees of freedom must be positive, got {df}")
    magnitude = abs(t)
    if magnitude < 1e-3:
        # Near zero, x rounds to 1 and the incomplete-beta form loses the
        # probability mass between 0 and t. Integrate the density's series.
        density_at_zero = math.exp(
            math.lgamma((df + 1.0) / 2.0)
            - math.lgamma(df / 2.0)
            - 0.5 * math.log(df * math.pi)
        )
        square = magnitude * magnitude
        area = density_at_zero * magnitude * (
            1.0 - (df + 1.0) * square / (6.0 * df)
            + (df + 1.0) * (df + 3.0) * square * square / (40.0 * df * df)
        )
        tail = 0.5 - area
    else:
        x = df / (df + magnitude * magnitude)
        tail = 0.5 * betainc(df / 2.0, 0.5, x)
    if t >= 0:
        return tail
    return 1.0 - tail


def t_cdf(t: float, df: float) -> float:
    """CDF P(T ≤ t) for a t-distribution with *df* degrees of freedom."""
    # Symmetry retains a small lower-tail probability that 1 - SF(t) would lose.
    return t_survival(-t, df)


def t_two_tailed_p(t: float, df: float) -> float:
    """Two-tailed p-value: 2 × P(T > |t|)."""
    return 2.0 * t_survival(abs(t), df)


def t_critical(alpha: float, df: float, *, max_iter: int = 200, tol: float = 1e-14) -> float:
    """
    Find the critical t-value for a **two-tailed** test at significance *alpha*.

    Returns the positive value t* such that P(|T| > t*) = alpha, i.e.
    P(T > t*) = alpha / 2.

    Uses bisection on the survival function.
    """
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"Alpha must be between 0 and 1, got {alpha}")
    if df <= 0:
        raise ValueError(f"Degrees of freedom must be positive, got {df}")
    target = alpha / 2.0
    lo, hi = 0.0, 1.0
    while t_survival(hi, df) > target:
        lo, hi = hi, hi * 2.0
    for _ in range(max_iter):
        mid = (lo + hi) / 2.0
        if t_survival(mid, df) > target:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol * max(1.0, mid):
            break
    return (lo + hi) / 2.0


# ---------------------------------------------------------------------------
# F-distribution
# ---------------------------------------------------------------------------

def f_survival(f: float, df1: float, df2: float) -> float:
    """Upper-tail probability P(F > f) for an F-distribution with (df1, df2) d.f."""
    if df1 <= 0 or df2 <= 0:
        raise ValueError(f"Degrees of freedom must be positive, got df1={df1}, df2={df2}")
    if f <= 0:
        return 1.0
    x = df2 / (df2 + df1 * f)
    return betainc(df2 / 2.0, df1 / 2.0, x)


def f_cdf(f: float, df1: float, df2: float) -> float:
    """CDF P(F ≤ f) for an F-distribution with (df1, df2) d.f."""
    if df1 <= 0 or df2 <= 0:
        raise ValueError(f"Degrees of freedom must be positive, got df1={df1}, df2={df2}")
    if f <= 0:
        return 0.0
    x = df1 * f / (df1 * f + df2)
    return betainc(df1 / 2.0, df2 / 2.0, x)
