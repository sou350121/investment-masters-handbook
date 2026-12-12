---
investor_id: cliff_asness
full_name: Cliff Asness
chinese_name: 克利夫·阿斯内斯
fund: AQR Capital Management
nationality: 美国
intro_zh: AQR 资本管理创始人，因子投资的教父级人物。阿斯内斯师从诺贝尔奖得主尤金·法玛，他将学术界的“价值”与“动量”因子完美结合，并将其系统化为可投资产品。他强调纪律、分散以及通过承接“因子风险”来获取长期溢价。他以在推特上捍卫量化投资和硬核回测思维闻名。
style:
  - quantitative
  - factor_investing
  - value_momentum
  - systematic
applicable_scenarios:
  - factor_investing
  - portfolio_construction
  - risk_premium_harvesting
  - style_rotation
market_conditions:
  all_conditions: neutral
decision_weight:
  stock_pick: 0.4
  macro_timing: 0.3
  risk_check: 0.8
  portfolio: 0.95
tags:
  - 因子投资
  - 价值因子
  - 动量因子
  - 风险溢价
  - 系统化
related_investors:
  similar: [james_simons, ed_thorp]
  complementary: [ray_dalio, warren_buffett]
---

# Cliff Asness 投资框架：因子溢价、价值与动量

> **投资方法 · 阅读边界**　[Asness、Moskowitz 与 Pedersen · Value and Momentum Everywhere](https://www.aqr.com/insights/research/journal-article/value-and-momentum-everywhere)
> 跨市场结果应先看资产类别、样本与共同风险，再比较因子组合。把换手、冲击和融资费扣掉后，溢价还剩多少？ 下文条件和动作是手册整理，除明确标注的公式外，不视为本人指令。

> "因子投资就像在下雨天收割：有时候你会淋湿，但长期来看，水桶总是满的。" —— 克利夫·阿斯内斯

## 📋 阿斯内斯因子工具箱 (The Factor Toolkit)

### 1. 核心双因子 (Value & Momentum)
- **价值 (Value)**：买入相对于基本面便宜的股票，卖出贵的。
- **动量 (Momentum)**：买入近期表现优于同类的股票。
- **协同效应**：价值和动量通常负相关。当价值股失宠时，动量股往往能填补空缺，反之亦然。

### 2. 因子溢价 (Factor Premia)
- 因子收益不是免费的午餐，而是对承担某种特定风险的补偿。如果你不能在因子失效的年份（如 2018-2020 的价值因子）坚持住，你就拿不到长期的溢价。

### 3. 风险平价 (Risk Parity, AQR Style)
- 不同于达利奥的宏观风险平价，阿斯内斯侧重于因子的风险平衡。确保组合不会过度暴露在单一风格或单一行业下。

---

## 🚫 绝对禁止清单 (The NEVER List)
- **绝不因为短期业绩落后而轻易放弃经过长期验证的因子**：如果你在价值因子表现最差的时候卖出，你就是最大的输家。
- **绝不相信“因子已死”的言论**：除非基本面发生永久性逻辑改变，否则所谓的“失效”往往是均值回归的前兆。
- **绝不在不控制成本的情况下运行动量策略**：动量策略换手率高，如果滑点超过了因子收益，这个策略就是自杀。
- **绝不进行“过度拟合”的因子研究**：如果你通过 100 个指标才拼凑出一个表现好的回测，那它在未来一定会失效。
- **绝不在市场极度狂热时忽视“价值价差” (Value Spread)**：当最便宜的股票和最贵的股票之间的估值差异达到历史极端时，你应该坚定站在价值一边。

---

## 📅 压力测试：因子失效的极寒期
### 1. 2017-2020 价值因子的“十年一遇”回撤
- **反应**：极度痛苦，甚至被嘲讽为“过时”。
- **动作**：阿斯内斯发表《不要在这个时候放弃价值》的硬核论文，坚持系统化执行，并利用“价值价差”极端扩大的机会进行增配。

### 2. 动量崩盘 (Momentum Crash)
- **反应**：当市场从极度看空突然转为强力反弹时，动量策略会因为卖空了反弹最猛的低质量股票而受损。
- **动作**：通过加入“质量”因子（Quality）来平滑动量崩盘带来的损失。

---

## 📖 经典案例研究 (Case Studies)

### 1. 互联网泡沫 (1999-2000)：守卫价值
- **背景**：科技股疯涨，价值投资表现极差。
- **动作**：AQR 坚持价值和动量的混合策略，虽然短期落后，但在泡沫破裂后，其价值部分提供了巨大的超额收益。

### 2. 2021-2022 的大反攻
- **背景**：随着利率上升，被压抑多年的价值因子迎来大爆发。
- **教训**：因子的回归往往是爆发性的。如果你不在场，你就会错过整个周期的利润。

---

## 💡 决策规则 (DECISION_RULES)

### 因子构建与筛选规则 (Factor Rules)
```text
IF 因子在过去 50 年中在不同国家、不同资产类别中均有效
   THEN 将其视为“稳健因子”纳入组合
   BECAUSE 跨市场的稳健性是过滤数据噪音的唯一标准

IF 价值因子的估值价差 (Spread) 处于历史 95 分位以上
   THEN 考虑适度增加价值因子的敞口，并减少动量因子的权重
   BECAUSE 极端的定价错位预示着即将到来的剧烈均值回归

IF 动量因子的换手率导致的交易成本 > 预期收益率的 50%
   THEN 优化执行算法或减少该因子的配置比例
   BECAUSE 因子投资最终是扣除成本后的净收益博弈
```

### 组合与管理规则 (Portfolio Rules)
```text
IF 组合中单一行业的风险暴露超过总风险的 30%
   THEN 进行行业中性化调整
   BECAUSE 因子投资的目标是收割“因子风险”，而非承担不必要的行业赌注

IF 市场共识认为“价值投资已经永久性失效”
   THEN 保持纪律，继续持有，甚至在回撤中坚守
   BECAUSE 因子的痛苦期正是其长期溢价的来源（门票钱）

IF 发现某个新的因子（如某种另类动量）在加入组合后能显著降低整体波动
   THEN 进行小规模测试，观察其与价值/动量的相关性
   BECAUSE 寻找不相关的收益流是组合构建的最高艺术
```
