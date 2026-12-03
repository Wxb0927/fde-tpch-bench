"""Statistics with a single, hand-checkable p95 definition.

p95 = nearest-rank: sort ascending, take element at index ceil(0.95 * n) - 1
(1-based rank ceil(0.95*n)). Sample size n is always disclosed.
If n < 20 the caller must label the value "sample insufficient".
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence


def p95_nearest_rank(values: Sequence[float]) -> float:
    """Nearest-rank p95. Raises ValueError on empty input."""
    if not values:
        raise ValueError("p95_nearest_rank: empty sample")
    ordered = sorted(values)
    rank = math.ceil(0.95 * len(ordered))
    rank = max(1, min(rank, len(ordered)))
    return ordered[rank - 1]


SAMPLE_INSUFFICIENT_N = 20  # n < 20 => report must say 样本不足


@dataclass(frozen=True)
class Stats:
    n: int
    avg: float
    min: float
    max: float
    p95: float
    success_rate: float  # 0..1 over all attempts (successes / n_total)
    sample_insufficient: bool

    def as_dict(self) -> dict:
        return {
            "n": self.n,
            "avg": round(self.avg, 3),
            "min": round(self.min, 3),
            "max": round(self.max, 3),
            "p95": round(self.p95, 3),
            "success_rate": round(self.success_rate, 4),
            "sample_insufficient": self.sample_insufficient,
        }


def compute_stats(elapsed_ms: Sequence[float], attempts: int) -> Stats:
    """elapsed_ms = successful query durations; attempts = all executed (for rate).

    attempts must be >= len(elapsed_ms); extra attempts are failures.
    """
    if attempts < 0:
        raise ValueError("attempts must be >= 0")
    if attempts == 0:
        raise ValueError("attempts == 0: no sample")
    if len(elapsed_ms) > attempts:
        raise ValueError("len(elapsed_ms) > attempts: inconsistent input")
    if not elapsed_ms:
        # all failed: durations undefined, but rate is meaningful.
        # avg/min/max/p95 are 0.0 placeholders — report must not treat them as timings.
        return Stats(
            n=0,
            avg=0.0,
            min=0.0,
            max=0.0,
            p95=0.0,
            success_rate=0.0,
            sample_insufficient=True,
        )
    return Stats(
        n=len(elapsed_ms),
        avg=sum(elapsed_ms) / len(elapsed_ms),
        min=min(elapsed_ms),
        max=max(elapsed_ms),
        p95=p95_nearest_rank(elapsed_ms),
        success_rate=len(elapsed_ms) / attempts,
        sample_insufficient=len(elapsed_ms) < SAMPLE_INSUFFICIENT_N,
    )
