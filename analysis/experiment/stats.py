"""Statistics for a two-arm test on a proportion."""
import hashlib

import numpy as np
from scipy.stats import chisquare, norm


def sample_size(p1: float, p2: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Visitors per arm for a two-sided two-proportion z test."""
    pooled = (p1 + p2) / 2
    z_alpha, z_power = norm.ppf(1 - alpha / 2), norm.ppf(power)
    numerator = (z_alpha * np.sqrt(2 * pooled * (1 - pooled))
                 + z_power * np.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return int(np.ceil(numerator / (p2 - p1) ** 2))


def two_proportion_p(x_a, n_a, x_b, n_b):
    """Two-sided p value with a pooled standard error. Works on arrays."""
    pooled = (x_a + x_b) / (n_a + n_b)
    se = np.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(se > 0, (x_b / n_b - x_a / n_a) / se, 0.0)
    return 2 * norm.sf(np.abs(z))


def difference_interval(x_a, n_a, x_b, n_b, level: float = 0.95):
    """Wald interval for rate B minus rate A."""
    a, b = x_a / n_a, x_b / n_b
    half = norm.ppf(0.5 + level / 2) * np.sqrt(a * (1 - a) / n_a + b * (1 - b) / n_b)
    return float(b - a), float(b - a - half), float(b - a + half)


def wilson_interval(successes: int, trials: int, level: float = 0.95):
    z = norm.ppf(0.5 + level / 2)
    p = successes / trials
    centre = (p + z * z / (2 * trials)) / (1 + z * z / trials)
    half = z * np.sqrt(p * (1 - p) / trials + z * z / (4 * trials ** 2)) / (1 + z * z / trials)
    return float(centre - half), float(centre + half)


def srm_p(n_a: int, n_b: int) -> float:
    """Sample ratio mismatch test against an intended 50/50 split."""
    return float(chisquare([n_a, n_b]).pvalue)


def _hash64(text: str) -> int:
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:8], "big")


def visitor_hashes(visitor_ids) -> np.ndarray:
    return np.array([_hash64(str(v)) for v in visitor_ids], dtype=np.uint64)


def assign(hashes: np.ndarray, salt: str) -> np.ndarray:
    """True for treatment. A salted, deterministic 50/50 split (splitmix64 finaliser)."""
    with np.errstate(over="ignore"):
        z = hashes ^ np.uint64(_hash64(salt))
        z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        z = z ^ (z >> np.uint64(31))
    return (z & np.uint64(1)).astype(bool)
