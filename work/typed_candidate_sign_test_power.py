"""Calculate exact sign-test power and tie-adjusted fixed-block budgets.

This is a planning calculator for task-level paired candidate comparisons. It
assumes independent blocks, a one-sided exact sign test among non-ties, and a
fixed total number of blocks. It does not estimate those assumptions from
pilot data or calculate joint power across contrasts and task families.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
from math import exp, fsum, lgamma, log, log1p


def _binomial_pmf(trials: int, probability: float) -> tuple[float, ...]:
    """Build a stable binomial PMF from its mode using adjacent ratios."""
    if trials < 0 or not 0.0 <= probability <= 1.0:
        raise ValueError("binomial_parameters_invalid")
    if probability == 0.0:
        return (1.0,) + (0.0,) * trials
    if probability == 1.0:
        return (0.0,) * trials + (1.0,)

    mode = min(trials, int((trials + 1) * probability))
    log_mode_mass = (lgamma(trials + 1) - lgamma(mode + 1)
        - lgamma(trials - mode + 1) + mode * log(probability)
        + (trials - mode) * log1p(-probability))
    masses = [0.0] * (trials + 1)
    masses[mode] = exp(log_mode_mass)
    for wins in range(mode, trials):
        masses[wins + 1] = (masses[wins] * (trials - wins)
            / (wins + 1) * probability / (1.0 - probability))
    for wins in range(mode, 0, -1):
        masses[wins - 1] = (masses[wins] * wins
            / (trials - wins + 1) * (1.0 - probability) / probability)
    return tuple(masses)


@lru_cache(maxsize=None)
def sign_test_power(non_tied_blocks: int, *, alpha: float,
        win_probability: float) -> tuple[int | None, float]:
    """Return the exact critical win count and power conditional on non-ties."""
    if non_tied_blocks < 1:
        return None, 0.0
    if (not 0.0 < alpha < 1.0
            or not 0.5 < win_probability < 1.0):
        raise ValueError("sign_test_power_parameters_invalid")
    null_masses = _binomial_pmf(non_tied_blocks, 0.5)
    critical = None
    null_tail = 0.0
    for wins in range(non_tied_blocks, -1, -1):
        null_tail += null_masses[wins]
        if null_tail <= alpha:
            critical = wins
        else:
            break
    if critical is None:
        return None, 0.0
    alternative_masses = _binomial_pmf(non_tied_blocks, win_probability)
    return critical, fsum(alternative_masses[critical:])


def fixed_block_power(total_blocks: int, *, tie_probability: float,
        alpha: float, win_probability: float) -> float:
    """Average exact sign-test power over the random non-tie count."""
    if not 0.0 <= tie_probability < 1.0:
        raise ValueError("tie_probability_out_of_range")
    if total_blocks < 1:
        raise ValueError("total_blocks_invalid")
    if tie_probability == 0.0:
        return sign_test_power(total_blocks, alpha=alpha,
            win_probability=win_probability)[1]
    non_tie_probability = 1.0 - tie_probability
    non_tied_masses = _binomial_pmf(total_blocks, non_tie_probability)
    return fsum(non_tied_masses[non_tied]
        * sign_test_power(non_tied, alpha=alpha,
            win_probability=win_probability)[1]
        for non_tied in range(total_blocks + 1))


def minimum_fixed_blocks(*, tie_probability: float, alpha: float,
        win_probability: float, target_power: float,
        maximum_blocks: int = 500) -> tuple[int, float]:
    if (not 0.0 < alpha < 1.0
            or not 0.5 < win_probability < 1.0
            or not 0.0 < target_power < 1.0
            or type(maximum_blocks) is not int or maximum_blocks < 1):
        raise ValueError("sign_test_power_parameters_invalid")
    for total_blocks in range(1, maximum_blocks + 1):
        power = fixed_block_power(total_blocks,
            tie_probability=tie_probability, alpha=alpha,
            win_probability=win_probability)
        if power >= target_power:
            return total_blocks, power
    raise ValueError("sign_test_power_maximum_blocks_insufficient")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alpha", type=float, default=0.025)
    parser.add_argument("--win-probability", type=float, default=0.70,
        help="candidate win probability among non-tied blocks")
    parser.add_argument("--target-power", type=float, default=0.80)
    parser.add_argument("--tie-rates", type=float, nargs="+",
        default=(0.0, 0.1, 0.2, 0.3, 0.4))
    parser.add_argument("--families", type=int, default=3)
    parser.add_argument("--answer-arms", type=int, default=3,
        help="number of model answer calls per task block")
    parser.add_argument("--induction-calls", type=int, default=3)
    args = parser.parse_args()
    if (type(args.families) is not int or args.families < 1
            or type(args.answer_arms) is not int or args.answer_arms < 1
            or type(args.induction_calls) is not int
            or args.induction_calls < 0):
        raise ValueError("sign_test_power_call_budget_invalid")
    print("tie_probability,blocks_per_family,power,answer_calls,induction_calls,total_calls")
    for tie_probability in args.tie_rates:
        blocks, power = minimum_fixed_blocks(
            tie_probability=tie_probability, alpha=args.alpha,
            win_probability=args.win_probability,
            target_power=args.target_power)
        answer_calls = blocks * args.families * args.answer_arms
        print(f"{tie_probability:.3f},{blocks},{power:.6f},{answer_calls},"
            f"{args.induction_calls},{answer_calls + args.induction_calls}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
