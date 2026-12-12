---
investor_id: philip_fisher
full_name: Philip Fisher
chinese_name: 菲利普·费雪
nationality: 美国
fund: Fisher & Co.
intro_zh: 用公开的多方证据核查增长质量、研发效率与管理层执行。
style:
- growth_research
applicable_scenarios:
- growth_research
decision_weight:
  risk_check: 0.5
  portfolio: 0.5
tags:
- 成长质量
- 渠道调研
- 客户访谈
- 研发效率
- 交叉验证
---

# 菲利普·费雪 · Philip Fisher

> **投资方法 · 阅读边界**　[Wiley · Common Stocks and Uncommon Profits，第 2、3 章](https://www.wiley.com/en-us/common-stocks-and-uncommon-profits-and-other-writings-2nd-edition-p-9781119143130)
> 从访谈寻找能被推翻的假说。销售说法、客户续约和公开财务记录要彼此独立。出版社目录只确认章节主题。下文条件和动作是手册整理，除明确标注的公式外，不视为本人指令。

用公开的多方证据核查增长质量、研发效率与管理层执行。

## 订单增长了，客户为什么没有续约？

假设某家软件企业宣布签约额增长。先拆开新增客户、续约、席位数和提价，再检查收入确认与回款。若新增签约靠一次性折扣，短期订单可能掩盖老客户流失。

**三条独立线索**　查公开客户案例中的部署周期，核对合作伙伴公布的续约条件，再读年报中的应收账款与递延收入。若三条线索都来自同一篇新闻稿，只能算一个来源。只采用合法公开信息。

**推翻条件**　如果核心产品续约持续走弱，且第二产品仍未改善回款，先前的复利假设需要重写。将这个判断与[博格的基准成本检查](john_bogle.md)放在一起，看研究优势能否覆盖成本。

## 研究问题 (DECISION_RULES)

### 检查条件

```
IF 公司以新增签约证明产品优势
   THEN 对照同批客户续约和实际回款
   BECAUSE 新增客户可能遮住旧客户流失

IF 多家媒体转述同一份公司公告
   THEN 折叠为一个证据来源并另查独立材料
   BECAUSE 转载次数不能增加证据的独立性

IF 研发投入上升但新产品回款停滞
   THEN 检查产品周期、商业化里程碑和反面案例
   BECAUSE 研发支出和研发产出有时间差
```
