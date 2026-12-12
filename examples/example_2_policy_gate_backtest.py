"""Apply the same policy as the API using dated fixture features.

Offline, deterministic illustration only. All signals use the visible prefix.
Run with python examples/example_2_policy_gate_backtest.py.
"""
if __package__:
    from ._research_fixture import Crossover, compare
else:
    from _research_fixture import Crossover, compare

from services.rag_service import _load_policy, _score_regimes, _compute_overlay


class FixedPositionStrategy(Crossover):
    def weight(self):
        return .1


class PolicyGateDynamicStrategy(Crossover):
    def init(self):
        super().init()
        self.policy = _load_policy()

    def weight(self):
        regime = _score_regimes(self.policy, {"vix": self.data.VIX.iloc[-1]})
        overlay = _compute_overlay(self.policy, regime["id"], [], {}, {})
        return min(overlay["absolute"]["max_invest"], .1 * overlay["multipliers"]["risk_multiplier"])


class PolicyGateWithStopLoss(PolicyGateDynamicStrategy):
    def next(self):
        super().next()
        if self.equity < .98 * self.config.initial_cash:
            self.position = 0.


if __name__ == "__main__":
    compare(FixedPositionStrategy, PolicyGateDynamicStrategy, PolicyGateWithStopLoss)
