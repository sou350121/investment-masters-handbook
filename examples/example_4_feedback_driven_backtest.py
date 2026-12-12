"""Separate feedback about finished trades from unobserved future returns.

Offline, deterministic illustration only. All signals use the visible prefix.
Run with python examples/example_4_feedback_driven_backtest.py.
"""
if __package__:
    from ._research_fixture import Crossover, compare
else:
    from _research_fixture import Crossover, compare

from services.rag_service import _load_policy, _score_regimes, _compute_overlay


class FixedParameterStrategy(Crossover):
    def weight(self):
        return .1


class FeedbackDrivenStrategy(FixedParameterStrategy):
    def init(self):
        super().init()
        self.recent = []
        self.start_nav = None

    def next(self):
        if self.position and self.start_nav is None:
            self.start_nav = self.equity
        elif not self.position and self.start_nav is not None:
            self.recent.append(self.equity / self.start_nav - 1.)
            self.start_nav = None
        super().next()

    def weight(self):
        # Use only fully closed earlier holding periods.
        return .05 if sum(self.recent[-3:]) < 0 else .1


class FeedbackPolicyGateStrategy(FeedbackDrivenStrategy):
    def init(self):
        super().init()
        self.policy = _load_policy()

    def weight(self):
        stage = _score_regimes(self.policy, {"vix": self.data.VIX.iloc[-1]})
        limit = _compute_overlay(self.policy, stage["id"], [], {}, {})["absolute"]["max_invest"]
        return min(limit, super().weight())


if __name__ == "__main__":
    compare(FixedParameterStrategy, FeedbackDrivenStrategy, FeedbackPolicyGateStrategy)
