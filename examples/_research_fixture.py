"""Reproducible mechanics checks, not historical performance estimates."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.backtest_platform import BacktestEngine, BacktestConfig, SmaCrossStrategy


def sample():
    t = np.arange(285)
    close = 100 + 7 * np.sin(t / 8) + 0.02 * t + np.cos(t / 2)
    opening = np.r_[close[0], close[:-1]]
    return pd.DataFrame(dict(Open=opening, Close=close, High=np.maximum(opening, close)+1,
                             Low=np.minimum(opening, close)-1, VIX=np.where(t % 100 < 28, 45., 14.)),
                        index=pd.bdate_range('2020-01-01', periods=len(t)))


class Crossover(SmaCrossStrategy):
    def weight(self):
        return 1.

    def next(self):
        super().next()
        if self.position:
            self.position = self.weight()


def compare(*classes):
    data = sample()
    out = {}
    for cls in classes:
        cfg = BacktestConfig()
        result = BacktestEngine(cfg).run(cls(cfg), data, verbose=False)
        if not np.isfinite(result.equity_curve).all() or not len(result.fills):
            raise RuntimeError(f"No valid fills for {cls.__name__}")
        print(f"synthetic / {cls.__name__}: {len(result.fills)} fills, "
              f"{result.total_trades} closed lots, terminal NAV {result.equity_curve.iloc[-1]:.2f}")
        out[cls.__name__] = result
    return out
