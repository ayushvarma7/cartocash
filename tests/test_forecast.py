"""Forecast baselines on series with a known answer."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis" / "forecast"))

from forecast import backtest  # noqa: E402


def test_seasonal_naive_is_exact_on_a_repeating_year():
    values = [100 + 10 * (i % 12) for i in range(24)]
    result = backtest(values)
    assert result["seasonal_naive"]["mae"] == 0 and result["last_value"]["mae"] > 0


def test_growth_candidate_follows_steady_growth():
    year = [100 + 10 * i for i in range(12)]
    result = backtest(year + [v * 1.1 for v in year])
    assert result["seasonal_naive_growth"]["mae"] == pytest.approx(0, abs=1e-9)


def test_too_little_history_is_refused():
    with pytest.raises(ValueError):
        backtest([1.0] * 18)
