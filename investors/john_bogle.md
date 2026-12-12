---
investor_id: john_bogle
full_name: John Bogle
chinese_name: 约翰·博格
nationality: 美国
fund: Vanguard
intro_zh: 将费用与基准放进同一张表，检验主动管理的增量价值。
style:
- index_investing
applicable_scenarios:
- index_investing
decision_weight:
  risk_check: 0.5
  portfolio: 0.5
tags:
- 指数投资
- 跟踪误差
- 费率
- 指数基金
- 交易费用
- 低成本
---

# 约翰·博格 · John Bogle

> **投资方法 · 阅读边界**　[Bogle · The Arithmetic of “All-In” Investment Expenses](https://johncbogle.com/wordpress/wp-content/uploads/2010/04/FAJ-All-In-Investment-Expenses-Jan-Feb-2014.pdf#page=1)
> 先比较同一敞口下的净回报。把费率、换手成本和税负分列，避免将已反映在基金净值中的费用再次扣除。下文条件和动作是手册整理，除明确标注的公式外，不视为本人指令。

将费用与基准放进同一张表，检验主动管理的增量价值。

## 两只看似一样的指数基金

假设两只基金复制同一指数、使用同一币种和分红口径，费率分别是 0.1% 与 0.6%。一年相差 0.5 个百分点。若把扣费前回报都假设为每年 5%，用年末扣费的简化模型，十年后的净值倍数分别约为 1.61 和 1.54。这里没有预测市场收益。

先看跟踪差异，再看费用与交易摩擦能解释多少。若一只基金完全复制，另一只采用抽样或有汇率对冲，先核对暴露。已经使用净值回报时，管理费通常已反映在内，重复扣费会夸大差异。

**反例**　低费率产品若价差较大，对持有期很短的人，总成本仍可能更高。比较时写清买卖频率、价差和持有期。

## 研究问题 (DECISION_RULES)

### 检查条件

```
IF 比较两只跟踪同一指数的产品
   THEN 先对齐币种、分红与日期，再比较净值跟踪差异
   BECAUSE 暴露口径不同会混淆成本与市场表现

IF 用历史净值估算投资者净回报
   THEN 逐项标记哪些费用已经扣除
   BECAUSE 同一管理费重复计入会压低估算

IF 主动策略相对基准有毛超额
   THEN 扣除增量成本并检验样本外稳定性
   BECAUSE 高换手可能吞掉纸面优势
```
