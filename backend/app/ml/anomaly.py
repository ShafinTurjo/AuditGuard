"""Phase 5 starter: statistical outlier scoring (FR-DET-11 / FR-DET-12)."""
import math
from collections import Counter
from statistics import mean, pstdev


def compute_z_scores(values: list[float]) -> list[float]:
    if len(values) < 2:
        return [0.0 for _ in values]
    mu, sigma = mean(values), pstdev(values)
    return [0.0 for _ in values] if sigma == 0 else [(v - mu) / sigma for v in values]


def benford_deviation(amounts: list[float]) -> float:
    """Mean absolute deviation between observed and expected first-digit frequencies (0 = perfect fit)."""
    digits = [int(str(abs(a)).lstrip("0.")[0]) for a in amounts if a and str(abs(a)).lstrip("0.")[:1].isdigit()]
    if not digits:
        return 0.0
    counts = Counter(digits)
    return sum(abs(counts.get(d, 0) / len(digits) - math.log10(1 + 1 / d)) for d in range(1, 10)) / 9
