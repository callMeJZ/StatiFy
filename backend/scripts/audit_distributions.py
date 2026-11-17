"""Optional SciPy comparison for StatiFy's dependency-free t/F functions.

Run with a Python environment that has SciPy available:
    python scripts/audit_distributions.py

SciPy is used only as an independent reference here, not by the application.
"""

from scipy.stats import f as scipy_f
from scipy.stats import t as scipy_t

from app.analysis.distributions import f_cdf, f_survival, t_cdf, t_critical, t_survival, t_two_tailed_p


def main() -> None:
    worst: dict[str, tuple[float, float, tuple[float, ...]]] = {}
    worst_relative: dict[str, tuple[float, float, tuple[float, ...]]] = {}
    counts: dict[str, int] = {}
    failures = 0

    def check(name: str, actual: float, expected: float, args: tuple[float, ...]) -> None:
        nonlocal failures
        error = abs(actual - expected)
        relative = error / abs(expected) if expected else 0.0
        counts[name] = counts.get(name, 0) + 1
        if name not in worst or error > worst[name][0]:
            worst[name] = (error, relative, args)
        if expected and (name not in worst_relative or relative > worst_relative[name][0]):
            worst_relative[name] = (relative, error, args)
        tolerance = 1e-10 if name == "t_critical" else 3e-12
        if error > 1e-300 and (not expected or relative > tolerance):
            failures += 1
            print(f"OUTSIDE TOLERANCE {name}{args}: got {actual:.17g}, SciPy {expected:.17g}, abs {error:.3g}, rel {relative:.3g}")

    dfs = [1, 2, 3, 5, 10, 30, 100, 1000, 1.25, 4.6, 12.7]
    t_values = [0, 1e-8, 0.1, 0.5, 1, 2, 2.228, 3, 10, 20, 100, 1000, 1e6, 1e100]
    for df in dfs:
        for magnitude in t_values:
            for value in (-magnitude, magnitude):
                args = (value, df)
                check("t_sf", t_survival(*args), scipy_t.sf(*args), args)
                check("t_cdf", t_cdf(*args), scipy_t.cdf(*args), args)
                check("t_two_tailed", t_two_tailed_p(*args), 2 * scipy_t.sf(abs(value), df), args)
        for alpha in (0.5, 0.1, 0.05, 0.049, 0.01, 0.001, 0.0001):
            args = (alpha, df)
            check("t_critical", t_critical(*args), scipy_t.isf(alpha / 2, df), args)

    f_pairs = [(1, 1), (1, 2), (2, 1), (1, 10), (2, 27), (5, 5), (10, 20), (30, 100), (100, 100), (1, 1000), (1000, 1000), (1, 98), (2, 97), (4, 45), (1, 12.7)]
    f_values = [1e-8, 0.001, 0.1, 0.5, 1, 2, 3, 4.26, 10, 100, 1000, 1e6, 1e100, 1e300]
    for df1, df2 in f_pairs:
        for value in f_values:
            args = (value, df1, df2)
            check("f_sf", f_survival(*args), scipy_f.sf(*args), args)
            check("f_cdf", f_cdf(*args), scipy_f.cdf(*args), args)

    for name in sorted(worst):
        error, relative, args = worst[name]
        max_relative, abs_at_relative, relative_args = worst_relative[name]
        print(f"{name}: {counts[name]} cases; max abs {error:.3g} at {args}; max relative {max_relative:.3g} (abs {abs_at_relative:.3g}) at {relative_args}")
    if failures:
        raise SystemExit(f"{failures} comparison(s) exceeded tolerance")


if __name__ == "__main__":
    main()
