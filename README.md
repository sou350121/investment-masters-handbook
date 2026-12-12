# 投资大师手册　Investment Masters Handbook

**一只股票跌了三成。你最想先查哪件事？**

有人翻财报，有人找客户，也有人盯着债务到期表。先把你的解释写下来，再选一个最可能推翻它的人。

[读一个完整案例](docs/research-cases.md)　·　[28 位人物与 1 个团队](docs/INVESTORS.generated.md)　·　[305 条规则与反例](docs/rule-audit.md)　·　[本周原始资料](docs/research-watch.md)

![四条研究路线从同一场下跌出发，分别考察现金流、客户、融资和持有成本，最后写下改判条件。](docs/investment-map.svg)

## 同一个跌幅，四份不同的作业

| 你最先想到的解释 | 先读谁 | 怎么知道自己想错了 |
|---|---|---|
| 「现在有三成折扣」 | [巴菲特](investors/warren_buffett.md) · [卡拉曼](investors/seth_klarman.md) | 估值从 100 下修到 65，买价 70 还便宜吗？ |
| 「订单在涨，产品没问题」 | [费雪](investors/philip_fisher.md) · [林奇](investors/peter_lynch.md) | 同一批客户的续约、回款是否也改善？ |
| 「大家只是被迫卖出」 | [马克斯](investors/howard_marks.md) · [索罗斯](investors/george_soros.md) | 若融资窗口关上，公司有现金熬到下个还款日吗？ |
| 「研究这么久，应该能跑赢」 | [博格](investors/john_bogle.md) · [阿斯内斯](investors/cliff_asness.md) | 同样的风险暴露，扣完费用与交易成本还剩多少？ |

**第一次来**　从[虚构的软件公司](docs/research-cases.md)开始。最值得带走的是那张可以复制的复盘卡，尤其是最后一格「什么证据会让我改判」。

**想看两个框架怎样交叉核查**　打开[费雪与卡拉曼的会诊复盘](docs/committee-review.md)。从同一组订单出发，一个查续约，另一个查股东最终能拿回多少钱。

**已经在做研究**　看[索普的例子](investors/ed_thorp.md)，分清公式的前提与仓位假设。再用 [Trading Handbook](https://github.com/sou350121/Trading-Handbook/blob/main/foundations/evaluation-benchmarks/overview.md) 设计样本外检验。

## 沿着分歧继续读

- **好公司也可能买贵**　[芒格](investors/charlie_munger.md) · [段永平](investors/duan_yongping.md) · [邱国鹭](investors/qiu_guolu.md) · [冯柳](investors/feng_liu.md) · [格林布拉特](investors/joel_greenblatt.md)
- **周期拐点与尾部风险**　[达利奥](investors/ray_dalio.md) · [德鲁肯米勒](investors/stanley_druckenmiller.md) · [塔勒布](investors/nassim_taleb.md) · [伯里](investors/michael_burry.md)
- **信号、创新与叙事**　[西蒙斯](investors/james_simons.md) · [伍德](investors/cathie_wood.md) · [帕里哈皮蒂亚](investors/chamath_palihapitiya.md) · [纳瓦尔](investors/naval_ravikant.md)
- **谁能改变资本配置**　[阿克曼](investors/bill_ackman.md) · [伊坎](investors/carl_icahn.md) · [阿贝尔](investors/greg_abel.md) · [伯克希尔接班团队](investors/berkshire_successors.md)
- **谈判、财商与公开披露**　[特朗普](investors/donald_trump.md) · [清崎](investors/robert_kiyosaki.md) · [佩洛西](investors/nancy_pelosi.md)。这些材料用于研究公开行为和信息局限，无法据此得知个人实时仓位或动机。

## 一条规则，能信到哪一步？

每条规则都能回到手册中的条件行。人物页的延伸阅读给出核查起点，具体数字要另找依据。当前版本有 **89 条含数字的待核假设**，逐条附反例或检查方法。另有 1 条有条件公式、197 条编辑转述、18 条公开行为观察。请把这四类分开使用。

每周日北京时间 09:17，GitHub 检查橡树资本备忘录、伯克希尔财报与股东信目录。只有官方目录发生变化才更新[书架](docs/research-watch.md)。它只整理出处，未自动改写人物观点。[查看运行记录](https://github.com/sou350121/investment-masters-handbook/actions/workflows/research-watch.yml)

<details>
<summary><strong>本地使用 · 搜规则、读案例、运行网页</strong></summary>

只查手册可用 Python 3.11 和 PyYAML，无需模型密钥。在仓库根目录运行下面的命令。

```sh
python -m pip install pyyaml
python tools/rule_query.py --keyword 護城河 --limit 3
python tools/rule_query.py --investor philip_fisher --format json
```

需要网页时，先安装完整依赖。首次建立语义索引需要本地嵌入模型。仅浏览本页、查规则和阅读原文都不需要此步骤。

```sh
python -m pip install -r requirements.txt
cd web
npm ci
npm run build
cd ..
python -m uvicorn services.rag_service:app --host 127.0.0.1 --port 8001
```

打开 [本地手册](http://127.0.0.1:8001/imh/) 或 [API 文档](http://127.0.0.1:8001/docs)。问题匹配使用本地索引，完整语义检索须等待向量库就绪。普通检索会优先展示匹配的中文原文或规则编号。向量库未就绪时，普通检索仍可查文字，页面会区分两种来源。匹配分数只用于找材料。

**本地向量模式**　Windows 默认使用 NumPy。首次运行前请准备好指定版本的 MiniLM，向量计算和查找都在本地完成。运行 `python scripts/verify_local_research.py` 可以实测检索和风控。模型会诊单独开启，见[安装、验证与回退](docs/features/S-0011-local-retrieval/status.md)。

**纯文字启动**　使用上面的服务命令前，在 PowerShell 中执行 `$env:IMH_TEXT_ONLY='1'`，或在 macOS / Linux 中执行 `export IMH_TEXT_ONLY=1`。此模式只需 PyYAML、FastAPI、Pydantic 2 与 Uvicorn。它不加载嵌入模型。依赖完整向量检索的委员会与风控接口仍会提示未就绪。

</details>

<details>
<summary><strong>研究与开发 · 规则、回测、协作</strong></summary>

- [Investment Expert 使用说明](tools/investment-expert/SKILL.md) · [决策问题索引](decision_router.md) · [速查卡](guides/quick_reference.md)
- [规则 JSON](config/decision_rules.generated.json) · [风险条件](config/policy_gate.yaml) · [三个场景](config/scenarios.yaml) · [四份离线回测](docs/ADVANCED_BACKTEST_EXAMPLES.md)
- [产品手册](PRODUCT_MANUAL.md) · [检索指南](guides/rag_guide.md) · [NOFX 集成](guides/nofx_integration.md) · [安全说明](docs/SECURITY.md)
- [贡献指南](docs/CONTRIBUTING.md) · [更新日志](CHANGELOG.md) · [本轮验证与限制](docs/features/S-0010-investment-research/status.md)

历史指南中的例子用来解释早期版本。当前字段、证据边界和可运行命令见以上入口。

</details>

## ⚠️ 免责声明

本项目仅供**教育和研究**目的，不构成投资建议。投资有风险，请根据自身情况谨慎决策。

## 📄 License

MIT License
