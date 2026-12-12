# 四个离线实验，先检查交易是怎么发生的

在项目根目录使用 Python 3.11，安装 `requirements.txt` 中的运行依赖。以下示例使用[同一组合成行情](../examples/_research_fixture.py)。不下载历史价格，不调用模型，不需要密钥。

| 运行命令 | 看哪里 | 无法由本例回答 |
|---|---|---|
| `python examples/example_1_rag_backtest.py` | 信号旁能否找回规则编号 | 基于关键词检索，未测向量语义和预测力 |
| `python examples/example_2_policy_gate_backtest.py` | 相同信号在不同风险限制下如何成交 | 场景得分没有校准为真实市场概率 |
| `python examples/example_3_multi_agent_backtest.py` | 单一判断、风险复核与组合权重的差异 | 多个模块可以依赖同一份数据 |
| `python examples/example_4_feedback_driven_backtest.py` | 已结束的持有期如何改变下一次权重 | 未验证样本外收益 |

## 三个可手算的检查

1. **成交时点**　最后一根才触发信号，默认没有成交。补上下一根后，才按下一根开盘价成交。选择收盘成交时，必须自行证明信号能在该时点前获得。
2. **费用**　以 100 买入、130 卖出，双边费率 0.2%，全额买入且买入费用由现金支付。初始 10,000 时，期末为 `10000 × 1.30 × 0.998 ÷ 1.002 ≈ 12948.10`。本例未模拟价差与市场冲击。
3. **权重漂移**　80% 的仓位连涨两天，每天 10%，其余资产不动。未再平衡净值为 `0.8 × 1.1² + 0.2 = 1.168`。若每天重新调到 80%，结果为 `1.08² = 1.1664`。

## 复核入口

安装 `pytest` 与 `httpx` 后运行 `python -m pytest -q tests scripts/test_research_contracts.py`。测试会替换网络和向量检索，检查场景输入、当时可见数据、交易账本、检索及证据指针。要核对市场表现，还要另做时间隔离、基准比较、成本压力和样本外验证。

[回测账本](../services/backtest_platform.py) · [组合引擎](../tools/backtest_engine.py) · [风险输入](../config/scenarios.yaml) · [Trading Handbook 的执行成本核查](https://github.com/sou350121/Trading-Handbook/blob/main/foundations/evaluation-benchmarks/cost-aware-execution-filter.md)
