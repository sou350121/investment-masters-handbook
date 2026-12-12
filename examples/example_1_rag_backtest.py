"""Retrieve handbook evidence without treating a mention as a trade.

Offline, deterministic illustration only. All signals use the visible prefix.
Run with python examples/example_1_rag_backtest.py.
"""
if __package__:
    from ._research_fixture import Crossover, compare
else:
    from _research_fixture import Crossover, compare

from tools.rule_query import filter_by_keyword, load_rules


class RAGRuleStrategy(Crossover):
    """Use the local rule index. Attach evidence to the signal, never parse advice as a price forecast."""
    def init(self):
        super().init()
        self.rules = load_rules()
        self.evidence = {}

    def next(self):
        before = self.position
        super().next()
        if self.position != before:
            terms = ("风险",) if self.data.VIX.iloc[-1] >= 40 else ("仓位", "头寸", "凯利比例", "下注比例")
            ids = list(dict.fromkeys(
                rule["rule_id"] for word in terms for rule in filter_by_keyword(self.rules, word)
            ))
            if not ids:
                raise LookupError(terms)
            self.evidence[self.data.index[-1]] = ids
            print(self.data.index[-1].date(), terms, ids[:2])


class InvestorBlendStrategy(RAGRuleStrategy):
    def init(self):
        super().init()
        self.rules = [r for r in self.rules if r["investor_id"] in {
            "howard_marks", "warren_buffett", "ed_thorp", "charlie_munger"}]


if __name__ == "__main__":
    compare(Crossover, RAGRuleStrategy, InvestorBlendStrategy)
