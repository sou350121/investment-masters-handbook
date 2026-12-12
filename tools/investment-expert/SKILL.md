---
name: investment-expert
description: Compare investment theses through different schools in Investment Masters Handbook. Use for 大师会诊、投資框架交叉檢驗、反證、估值與護城河、成長品質、信用風險、配置成本或把研究假設接到 Trading Handbook 評測。Use for research and thesis review, not live trading, individual suitability or brokerage actions.
---

# Investment Expert

Use the user's language. Begin with the decision that is actually uncertain. If information is incomplete, give the useful conditional answer and name the one missing fact most likely to change it.

## Find evidence

Run `python scripts/lookup.py "護城河"` from this skill's folder or use the script's absolute path. Try a second, conflicting question. Use `--investor john_bogle` to narrow a topic. The helper reads the adjacent repository if present, otherwise the included offline snapshot. Pass `--repo PATH` for an updated local checkout. It neither fetches market data nor calls a model. It drops empty matches.

- Prefer two lenses that could disagree. Pair enterprise value with liquidity, growth with retention, or an active thesis with the cost of a comparable index. Do not impersonate the authors or count votes.
- Use the returned rule ID and handbook line as evidence of what the handbook says. A reading URL is a lead. Open a primary source before attributing a position to the author. Label any unverified number as an assumption. For public disclosures distinguish reporting and execution dates, owner, reporting range and omissions.
- For current financial facts, verify dated filings and material claims against reliable primary sources. Separate observation, model assumptions, and inference. Do not invent prices, fact checks, historical results or probabilities. If live evidence is unavailable, keep the result hypothetical.

## Respond

Give a short provisional finding. Contrast the best supporting explanation with the strongest competing one. For each, identify a falsifier and a verifiable next observation. State the time horizon, units and source dates when relevant. Close with a review trigger. Do not turn an example percentage or a vote into an allocation instruction.

For a testable trading claim, hand off a precise hypothesis, information availability date, execution lag, benchmark, cost model and out-of-sample failure condition. Use [evaluation and benchmarks](https://github.com/sou350121/Trading-Handbook/blob/main/foundations/evaluation-benchmarks/overview.md) and [execution costs](https://github.com/sou350121/Trading-Handbook/blob/main/foundations/evaluation-benchmarks/cost-aware-execution-filter.md). Skip backtesting for an unmeasurable claim.

## Examples

- 「跌三成可以算有安全邊際嗎？」 Separate a change in quotation from a change in intrinsic value. Show what happens if the valuation falls below the price.
- 「客戶訂單大增，該相信成長嗎？」 Compare same-cohort retention, discounts, collections and renewal timing. Flag repeated press coverage from one issuer as one source.
- 「怎樣證明策略值得主動管理？」 Ask what remains after costs against a matched benchmark. Do not report an unrun test.

[Case study](https://github.com/sou350121/investment-masters-handbook/blob/main/docs/research-cases.md) · [Evidence boundaries](https://github.com/sou350121/investment-masters-handbook/blob/main/docs/rule-audit.md)
