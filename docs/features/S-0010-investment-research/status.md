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

## 中文检索补充

本地用手册的 172 个段落与 305 条规则做了一次独立检验。将现有 MiniLM 的 384 维向量归一化后计算余弦相似度，简体问题“客户续约与实际回款”直到第 310 个结果才出现费雪。这里只记录这个样本，模型和切分方式变化会影响名次。该次测试没有使用 Chroma 后端。

普通检索现在先查本地原文。用繁体或简体查上面的问题，首项都能找到费雪。另测指数基金成本、凯利比例、空结果和多重过滤。可在服务启动前设置环境变量 IMH_TEXT_ONLY=1 关闭向量初始化。普通查询的 metadata.retrieval 区分 text 和 vector，分数不跨类型比较。健康接口仍单列向量状态，委员会和风控接口继续要求向量服务就绪。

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
