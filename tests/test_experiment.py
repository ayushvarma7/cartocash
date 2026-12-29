import numpy as np

from stats import (assign, difference_interval, sample_size, srm_p, two_proportion_p,
                   visitor_hashes, wilson_interval)


def test_sample_size_matches_a_known_reference():
    # R: power.prop.test(p1 = 0.10, p2 = 0.12, power = 0.8) gives n = 3840.85 per group.
    assert sample_size(0.10, 0.12) == 3841


def test_assignment_is_deterministic_balanced_and_salted():
    hashes = visitor_hashes(range(20000))
    first = assign(hashes, "a")
    assert np.array_equal(first, assign(hashes, "a"))
    assert abs(first.mean() - 0.5) < 0.02
    assert 0.47 < np.mean(first == assign(hashes, "b")) < 0.53


def test_p_value_interval_and_sample_ratio():
    assert two_proportion_p(100, 1000, 100, 1000) == 1
    assert two_proportion_p(100, 1000, 150, 1000) < 0.001
    difference, low, high = difference_interval(100, 1000, 150, 1000)
    assert low < difference < high and low > 0
    assert srm_p(5000, 5000) == 1 and srm_p(5000, 4600) < 0.001
    low, high = wilson_interval(50, 1000)
    assert low < 0.05 < high
