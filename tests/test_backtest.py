import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import backtest as bt


def prices(values):
    return pd.Series(values, index=pd.date_range("2024-01-01", periods=len(values)), dtype=float)


def test_break_even():
    assert bt.break_even(0.76) == pytest.approx(0.5682, abs=1e-4)


def test_next_day_bets_skip_unchanged_days():
    close = prices([10, 11, 11, 10])
    assert bt.next_day_bets(close, pd.Series(1.0, index=close.index)) == (1, 2)


def test_signals_do_not_use_future_prices():
    rng = np.random.default_rng(0)
    close = prices(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 400))))
    changed = close.copy()
    changed.iloc[300:] *= 3
    for name, sig in bt.signals(close).items():
        pd.testing.assert_series_equal(sig.iloc[:300], bt.signals(changed)[name].iloc[:300])


def test_position_starts_the_day_after_the_signal():
    close = prices([100, 110, 121, 121])
    signal = pd.Series([0, 1, 0, 0], index=close.index, dtype=float)
    assert bt.strategy_returns(close, signal, cost=0).tolist() == pytest.approx([0, 0, 0.1, 0])


def test_each_buy_and_sell_costs_money():
    close = prices([100, 100, 100, 100])
    signal = pd.Series([1, 0, 0, 0], index=close.index, dtype=float)
    assert bt.strategy_returns(close, signal, cost=0.01).sum() == pytest.approx(-0.02)


def test_loader_sorts_and_cleans(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text('Date,Close/Last\n01/03/2024,"$1,200.50"\n01/02/2024,$1000\n')
    assert bt.load_prices(f).tolist() == [1000, 1200.5]
