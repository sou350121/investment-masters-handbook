# S-0010 · 投资研究手册核查记录

[需求](../../../stories/S-0010-investment-research.md) · [复核约定](../../../prompts/S-0010-investment-research.md) · [失败样本](../../../sessions/S-0010-investment-research/failures.md)

对应 `stories/S-0010-investment-research.md` 和 `prompts/S-0010-investment-research.md`。

## 这版验证了什么

- 在原 299 个规则编号上新增费雪、博格各三条，补齐接班团队目录。305 条均可追到手册行。89 条数字假设有逐条反查，其他条目提供人物背景和适用边界。没有把全部条目认定为作者原话。
- 既有路由文档的 16 个问题分别用繁体和简体测试。两种写法返回相同排序，第一位在相应问题的优先名单中。样本来自手册自身，不能推算到开放问题。
- 三个场景使用固定输入和隔离的证据检索。完整输入全部符合预期，仅保留 VIX 后无法通过这三组原断言。该测试不验证真实行情或未来表现。
- 两套回测账本检查费用、可见前缀、成交时点和持有期漂移。四个合成示例共运行 13 个策略版本，未作收益排名。
- [每周任务](../../../.github/workflows/research-watch.yml) 仅更新 3 个目录的 18 个阅读入口。首次发布、周日 01:17 UTC 及手动触发时检查。无变化不提交。缺页、过期回退或非正常返回使本次运行失败。详情页内容仍需人工核对。
- 离线助手的随附规则是生成时快照。安装后如需最新本地版本，请指定 `--repo`。网页服务按人物和规则的内容区分向量目录，旧目录保留。首次使用新目录须等待嵌入模型加载。离线检查不代表远程模型与市场数据链路已验证。

## 复核命令

使用项目根目录及 Python 3.11。最小测试依赖见 [quality.yml](../../../.github/workflows/quality.yml)。完整应用依赖见 [requirements.txt](../../../requirements.txt)。

```sh
python scripts/generate_artifacts.py
python -m pytest -q tests scripts/test_research_contracts.py
python scripts/check_links.py
python scripts/validate_front_matter.py
python scripts/check_router_config.py
python scripts/validate_tasks.py
python scripts/scan_sensitive.py
python scripts/validate-docops.py
python tools/investment-expert/scripts/lookup.py "客戶續約率" --limit 1
git diff --check
```

离线示例命令见[回测说明](../../ADVANCED_BACKTEST_EXAMPLES.md)。运行 `python scripts/update_research_watch.py` 会联网读取公开目录，可能更新书架。检查过期或取文失败时，先看 [Actions](https://github.com/sou350121/investment-masters-handbook/actions/workflows/research-watch.yml) 的真实结果。

## 维护与回退

修改人物规则后，按编号和原条件复核 `config/rule_challenges.json`，重新生成并核对变化。若需回退，请以反向提交恢复对应版本的代码、资料和生成物，保留后续独立变更。仅书架有问题时只回退该文件并手动重跑。不能以跳过验证代替修复。
