"""p95 nearest-rank must match hand calculation — the interview-verifiable fixture.

Hand check for n=20, values 1..20:
  rank = ceil(0.95 * 20) = ceil(19.0) = 19  -> 19th smallest = 19
Hand check for n=66 (22 queries x 3 rounds), values 1..66:
  rank = ceil(0.95 * 66) = ceil(62.7) = 63 -> 63
Hand check for n=3: rank = ceil(2.85) = 3 -> max
"""
from __future__ import annotations

import math

import pytest

from src.stats import SAMPLE_INSUFFICIENT_N, compute_stats, p95_nearest_rank


def test_p95_hand_calc_n20():
    values = list(range(1, 21))  # 1..20
    # hand: ceil(0.95*20)=19 -> 19th value
    assert math.ceil(0.95 * 20) == 19
    assert p95_nearest_rank(values) == 19


def test_p95_hand_calc_n66():
    values = list(range(1, 67))  # 1..66
    assert math.ceil(0.95 * 66) == 63
    assert p95_nearest_rank(values) == 63


def test_p95_small_n_takes_max():
    assert p95_nearest_rank([5.0, 1.0, 9.0]) == 9.0


def test_p95_unsorted_input():
    values = [30, 10, 20, 50, 40]
    # sorted: 10,20,30,40,50; rank=ceil(4.75)=5 -> 50
    assert p95_nearest_rank(values) == 50


def test_p95_empty_raises():
    with pytest.raises(ValueError):
        p95_nearest_rank([])


def test_compute_stats_reports_n_and_insufficient_flag():
    # 3 successful samples out of 4 attempts
    st = compute_stats([10.0, 20.0, 30.0], attempts=4)
    assert st.n == 3
    assert st.avg == pytest.approx(20.0)
    assert st.min == 10.0
    assert st.max == 30.0
    assert st.p95 == 30.0  # rank=ceil(2.85)=3
    assert st.success_rate == pytest.approx(0.75)
    assert st.sample_insufficient is True  # n=3 < 20
    assert SAMPLE_INSUFFICIENT_N == 20


def test_compute_stats_sufficient_sample_flag():
    st = compute_stats(list(range(1, 21)), attempts=20)
    assert st.sample_insufficient is False
    assert st.p95 == 19


def test_compute_stats_all_failed():
    st = compute_stats([], attempts=5)
    assert st.n == 0
    assert st.success_rate == 0.0
    assert st.sample_insufficient is True


def test_compute_stats_rejects_inconsistent():
    with pytest.raises(ValueError):
        compute_stats([1.0, 2.0], attempts=1)
    with pytest.raises(ValueError):
        compute_stats([], attempts=0)


def test_avg_is_not_p95_when_long_tail():
    # avg must not silently replace p95 — the whole point of the design.
    # n=20, two large values at ranks 19 and 20:
    #   sorted = [10]*18 + [900, 1000]
    #   rank = ceil(0.95*20) = 19 -> 900
    #   avg = (18*10 + 900 + 1000) / 20 = 104.0
    values = [10.0] * 18 + [900.0, 1000.0]
    st = compute_stats(values, attempts=20)
    assert st.avg == pytest.approx(104.0)
    assert st.p95 == 900.0
    assert st.p95 > st.avg * 5  # tail is visible in p95, diluted in avg


def test_p95_n20_boundary_single_outlier_not_included():
    # Documented nearest-rank boundary: at n=20 rank=19, so a single
    # worst value at position 20 is NOT part of p95 (it is the max).
    # sorted = [10]*19 + [1000]; rank 19 -> 10; max -> 1000.
    values = [10.0] * 19 + [1000.0]
    st = compute_stats(values, attempts=20)
    assert st.p95 == 10.0
    assert st.max == 1000.0
    # This is why we also report max alongside p95 — honest disclosure of shape.
