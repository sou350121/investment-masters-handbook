"""Compare rule-based research roles with the same synthetic market path.

Offline, deterministic illustration only. All signals use the visible prefix.
Run with python examples/example_3_multi_agent_backtest.py.
"""
if __package__:
    from ._research_fixture import Crossover, compare
else:
    from _research_fixture import Crossover, compare

from agents.multi_agent_system import MarketData, MultiAgentCoordinator


class SingleAgentStrategy(Crossover):
    def init(self):
        super().init()
        self.team = MultiAgentCoordinator()

    def market(self):
        return MarketData(float(self.data.VIX.iloc[-1]), float(self.data.Close.iloc[-1]),
                          float(self.data.Close.tail(200).mean()), 2., 4., 4.5)

    def weight(self):
        stage = self.team.regime_analyst.identify_regime(self.market())
        return {"crisis": 0., "bear": .2, "sideways": .5, "bull": .7}[stage.regime.value]


class DualAgentStrategy(SingleAgentStrategy):
    def weight(self):
        stage = self.team.regime_analyst.identify_regime(self.market())
        risk = self.team.risk_manager.validate_proposal(.5, stage.regime)
        return min(super().weight(), risk.max_position) if risk.approved else 0.


class MultiAgentCoordinatorStrategy(SingleAgentStrategy):
    def weight(self):
        decision = self.team.analyze(self.market())
        risk = decision["risk_assessment"]
        return min(decision["portfolio_allocation"]["stocks"], risk["max_position"]) if risk["approved"] else 0.


class DynamicAgentWeightStrategy(MultiAgentCoordinatorStrategy):
    def weight(self):
        return super().weight() * min(1., 20 / self.market().vix)


if __name__ == "__main__":
    compare(SingleAgentStrategy, DualAgentStrategy, MultiAgentCoordinatorStrategy, DynamicAgentWeightStrategy)
