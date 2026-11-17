import math

import pytest

from app.analysis.distributions import (
    betainc,
    f_cdf,
    f_survival,
    t_cdf,
    t_critical,
    t_survival,
    t_two_tailed_p,
)

# Reference values in these tests are taken from standard statistical tables and
# mathematical identities. Standalone tests avoid any runtime dependency on scipy.


def test_betainc_boundary_values():
    """Verify regularized incomplete beta boundary values: I_0(a, b) = 0 and I_1(a, b) = 1."""
    test_params = [
        (1.0, 1.0),
        (0.5, 0.5),
        (2.0, 5.0),
        (10.0, 3.0),
        (0.5, 2.5),
    ]
    for a, b in test_params:
        assert betainc(a, b, 0.0) == pytest.approx(0.0, abs=1e-6)
        assert betainc(a, b, 1.0) == pytest.approx(1.0, abs=1e-6)
        # Values outside [0, 1] clamped to 0.0 and 1.0
        assert betainc(a, b, -0.5) == pytest.approx(0.0, abs=1e-6)
        assert betainc(a, b, 1.5) == pytest.approx(1.0, abs=1e-6)


def test_betainc_symmetry():
    """Verify symmetry relation: I_x(a, b) = 1 - I_{1-x}(b, a)."""
    test_cases = [
        (2.0, 3.0, 0.3),
        (3.0, 2.0, 0.7),
        (0.5, 2.5, 0.4),
        (5.0, 1.5, 0.6),
        (1.0, 4.0, 0.2),
        (2.5, 2.5, 0.5),
    ]
    for a, b, x in test_cases:
        left = betainc(a, b, x)
        right = 1.0 - betainc(b, a, 1.0 - x)
        assert left == pytest.approx(right, abs=1e-4)


def test_betainc_known_value():
    """Verify known reference value: I_{0.5}(1, 1) = 0.5."""
    assert betainc(1.0, 1.0, 0.5) == pytest.approx(0.5, abs=1e-4)
    # Also I_{0.5}(2, 2) = 0.5 by symmetry
    assert betainc(2.0, 2.0, 0.5) == pytest.approx(0.5, abs=1e-4)


def test_t_cdf_at_zero_is_half():
    """For any degrees of freedom, t-distribution CDF at 0 must equal 0.5."""
    for df in [1, 2, 5, 10, 30, 100]:
        assert t_cdf(0.0, df) == pytest.approx(0.5, abs=1e-4)


def test_t_survival_symmetry():
    """Verify t survival symmetry: sf(t, df) + sf(-t, df) = 1."""
    for df in [1, 5, 10, 30]:
        for t in [0.25, 0.5, 1.0, 1.5, 2.228, 3.0]:
            assert t_survival(t, df) + t_survival(-t, df) == pytest.approx(1.0, abs=1e-4)


def test_t_two_tailed_at_zero_is_one():
    """At t = 0, the two-tailed p-value is 1.0 for any degrees of freedom."""
    for df in [1, 2, 5, 10, 30, 100]:
        assert t_two_tailed_p(0.0, df) == pytest.approx(1.0, abs=1e-4)


def test_t_two_tailed_known_values():
    """Verify t two-tailed p-values against standard tabulated reference values."""
    # Critical value t = 2.228 with df = 10 gives p ≈ 0.05
    assert t_two_tailed_p(2.228, 10) == pytest.approx(0.05, abs=1e-3)
    assert t_two_tailed_p(-2.228, 10) == pytest.approx(0.05, abs=1e-3)

    # df = 1 corresponds to the standard Cauchy distribution; t = 1.0 gives p ≈ 0.5
    assert t_two_tailed_p(1.0, 1) == pytest.approx(0.5, abs=1e-4)
    assert t_two_tailed_p(-1.0, 1) == pytest.approx(0.5, abs=1e-4)


def test_t_critical_recovers_alpha():
    """Verify that t_two_tailed_p(t_critical(alpha, df), df) recovers alpha."""
    test_cases = [
        (0.05, 10),
        (0.01, 10),
        (0.05, 30),
        (0.10, 5),
        (0.001, 20),
    ]
    for alpha, df in test_cases:
        crit = t_critical(alpha, df)
        assert crit > 0.0
        assert t_two_tailed_p(crit, df) == pytest.approx(alpha, abs=1e-4)


def test_f_survival_at_zero_is_one():
    """For any degrees of freedom, F-distribution survival function at f <= 0 is 1.0."""
    for df1, df2 in [(1, 10), (2, 27), (5, 5), (10, 20)]:
        assert f_survival(0.0, df1, df2) == pytest.approx(1.0, abs=1e-4)
        assert f_survival(-1.0, df1, df2) == pytest.approx(1.0, abs=1e-4)


def test_f_cdf_known_value():
    """Verify F-distribution CDF against tabulated reference value (F=3.885, df1=2, df2=27 -> cdf ≈ 0.967)."""
    assert f_cdf(3.885, 2, 27) == pytest.approx(0.967, abs=1e-3)


def test_f_survival_known_value():
    """Verify F-distribution survival against tabulated reference value (F=4.26, df1=1, df2=10 -> p ≈ 0.066)."""
    assert f_survival(4.26, 1, 10) == pytest.approx(0.066, abs=1e-3)


def test_t_survival_raises_on_nonpositive_df():
    """Verify t_survival raises ValueError when degrees of freedom <= 0."""
    for invalid_df in [0, -1, -10, -0.5]:
        with pytest.raises(ValueError, match="Degrees of freedom must be positive"):
            t_survival(1.0, invalid_df)


def test_f_survival_raises_on_nonpositive_df():
    """Verify f_survival raises ValueError when either df1 <= 0 or df2 <= 0."""
    invalid_cases = [
        (0, 10),
        (10, 0),
        (0, 0),
        (-1, 5),
        (5, -2),
        (-3, -3),
    ]
    for df1, df2 in invalid_cases:
        with pytest.raises(ValueError, match="Degrees of freedom must be positive"):
            f_survival(1.0, df1, df2)


def test_cdf_survival_complementarity():
    """Verify cdf(x) + sf(x) = 1 for both t and F distributions."""
    for t_val in [-2.5, 0.0, 1.75]:
        assert t_cdf(t_val, 15) + t_survival(t_val, 15) == pytest.approx(1.0, abs=1e-6)

    for f_val in [0.5, 1.0, 3.885]:
        assert f_cdf(f_val, 2, 27) + f_survival(f_val, 2, 27) == pytest.approx(1.0, abs=1e-6)


# Generated with scipy.stats.t/f (SciPy 1.16.3). These fixed references keep
# the normal test suite independent of SciPy while covering the paths used by
# one-sample, paired, independent/Welch t-tests, Levene, ANOVA, and regression.
@pytest.mark.parametrize("value, df, expected_sf, expected_cdf", [
    (1e-8, 1, 0.4999999968169011, 0.5000000031830988),
    (0.1, 1000, 0.4601821845118021, 0.539817815488198),
    (1, 1, 0.24999999999999978, 0.7500000000000002),
    (2.228, 10, 0.025005885908555656, 0.9749941140914443),
    (2.042272456, 30, 0.025000000015845684, 0.9749999999841543),
    (1.96, 1000, 0.025136592477874357, 0.9748634075221256),
    (3, 4.6, 0.01671827546925799, 0.983281724530742),
    (10, 100, 4.950844492297047e-17, 0.9999999999999999),
    (20, 1, 0.015902251256176374, 0.9840977487438236),
    (100, 2, 4.999250124978129e-05, 0.9999500074987502),
    (1000, 1, 0.00031830978008055887, 0.9996816902199194),
    (1e6, 1, 3.1830988618368455e-07, 0.9999996816901138),
    (1e100, 1, 3.1830988618379063e-101, 1.0),
    (-10, 100, 0.9999999999999999, 4.950844492297047e-17),
    (-2, 12.7, 0.966322810033893, 0.033677189966107024),
])
def test_t_distribution_matches_scipy_reference(value, df, expected_sf, expected_cdf):
    assert math.isclose(t_survival(value, df), expected_sf, rel_tol=3e-12, abs_tol=1e-300)
    assert math.isclose(t_cdf(value, df), expected_cdf, rel_tol=3e-12, abs_tol=1e-300)
    assert math.isclose(t_two_tailed_p(value, df), 2 * min(expected_sf, expected_cdf), rel_tol=3e-12, abs_tol=1e-300)


@pytest.mark.parametrize("value, df1, df2, expected_sf, expected_cdf", [
    (1e-8, 1, 10, 0.999922178320091, 7.782167665053314e-05),
    (0.001, 2, 27, 0.9990005368315673, 0.0009994631684328709),
    (0.5, 1, 1, 0.6081734479693929, 0.39182655203060734),
    (1, 5, 5, 0.5000000000000001, 0.5000000000000001),
    (2, 1, 1000, 0.1576104641333799, 0.8423895358662986),
    (3, 2, 97, 0.05442816763470223, 0.9455718323652977),
    (4.26, 1, 10, 0.06594628299498688, 0.934053717005013),
    (10, 4, 45, 7.069245045882019e-06, 0.9999929307549541),
    (100, 1, 2, 0.009852457023325694, 0.9901475429766743),
    (1000, 1, 1, 0.020124978303644132, 0.9798750216963562),
    (1e6, 2, 27, 1.8173004120066456e-66, 0.9999999999999999),
    (1e300, 1, 1, 6.366197723675815e-151, 1.0),
])
def test_f_distribution_matches_scipy_reference(value, df1, df2, expected_sf, expected_cdf):
    assert math.isclose(f_survival(value, df1, df2), expected_sf, rel_tol=3e-12, abs_tol=1e-300)
    assert math.isclose(f_cdf(value, df1, df2), expected_cdf, rel_tol=3e-12, abs_tol=1e-300)


@pytest.mark.parametrize("alpha, df, expected", [
    (0.05, 1, 12.706204736432102),
    (0.05, 2, 4.302652729696144),
    (0.05, 10, 2.2281388519649385),
    (0.05, 1000, 1.9623390808264078),
    (0.0001, 1, 6366.197671315935),
    (0.0001, 2, 99.99249984549161),
    (0.01, 12.7, 3.024153930319619),
])
def test_t_critical_matches_scipy_reference(alpha, df, expected):
    assert math.isclose(t_critical(alpha, df), expected, rel_tol=1e-10)


@pytest.mark.parametrize("alpha, df", [(0, 10), (1, 10), (-0.1, 10), (1.1, 10), (0.05, 0)])
def test_t_critical_rejects_invalid_parameters(alpha, df):
    with pytest.raises(ValueError):
        t_critical(alpha, df)
