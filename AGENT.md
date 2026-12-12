# AGENT.md

> 最后更新：2024-12-14 (v1.5.0)

## 项目概述

Investment Masters Handbook - 整理 28 位人物和 1 个团队的研究框架。IF-THEN 规则是可反查的研究假设，不能自动视为本人的交易指令。支持 RAG 检索、LLM System Prompt、AI Agent 决策、NOFX 量化交易集成。

## 技术栈

- **语言**: Python 3.9+, Markdown, YAML, JSON
- **无框架依赖**: 纯静态知识库，可直接被任何系统读取
- **CI**: GitHub Actions (链接检查、格式校验)

## 目录结构

```
investment-masters-handbook/
├── investors/              # 人物与团队研究框架 (.md)
├── config/                 # SSOT 配置文件
│   ├── investor_index.yaml     # 投资人结构化索引
│   ├── router_config.yaml      # 关键词路由配置
│   └── decision_rules.generated.json  # 机读规则（自动生成）
├── guides/                 # 使用指南
│   ├── llm_summary.md          # LLM System Prompt 模板
│   ├── practical_guide.md      # 200+ IF-THEN 规则
│   ├── quick_reference.md      # 速查卡片
│   └── nofx_integration.md     # NOFX 集成指南
├── prompts/                # AI 角色 Prompt 模板（含 AI500 量化大师）
├── strategies/             # NOFX 策略配置
│   ├── nofx_ai500_quantified.json  # AI500 策略配置
│   └── INVESTOR_MAPPING.md         # 投资人适配说明
├── docs/                   # 文档
├── scripts/                # 自动化脚本 (Python)
├── tools/                  # CLI 工具
├── examples/               # 集成示例
├── decision_router.md      # 决策路由器（核心入口）
└── router_config.yaml      # 路由配置
```

## 关键文件

| 文件 | 作用 |
|------|------|
| `decision_router.md` | 问题→投资人路由逻辑，核心入口 |
| `config/investor_index.yaml` | 所有投资人的结构化索引（SSOT） |
| `config/decision_rules.generated.json` | 机读 IF-THEN 规则 |
| `guides/llm_summary.md` | 浓缩版框架，可直接作为 System Prompt |
| `guides/quick_reference.md` | 一页速查卡片 |
| `investors/*.md` | 各投资大师的详细决策框架 |
| `prompts/nofx_ai500_master.md` | AI500 量化大师 Prompt（融合5位大师） |
| `strategies/nofx_ai500_quantified.json` | NOFX AI500 策略配置 |

## 常用命令

```bash
# （推荐）启动后端（同时托管 Web 静态站点）
python -m pip install -r requirements.txt
python services/rag_service.py

# 构建 Web 静态站点（生成 web/out，由后端托管）
cd web
npm install
npm run build

# 规则查询
python tools/rule_query.py --scenario "市场恐慌"
python tools/rule_query.py --investor buffett
python tools/rule_query.py --keyword "护城河"

# 生成派生文档
python scripts/generate_artifacts.py

# 校验
python scripts/check_links.py
python scripts/validate_front_matter.py
python scripts/check_router_config.py
```

## Web UI / Policy Gate 场景沙盒（Scenario Sandbox）

### 打开网页

1. 构建前端静态站点：
   - `cd web && npm install && npm run build`
2. 启动后端：
   - `python services/rag_service.py`
3. 打开浏览器：
   - `http://localhost:8001/imh/`（推荐）

> 快速自检：`GET /health` 应返回 `{"status":"ok","vectorstore_ready": ...}`。  
> 如果你看到的是 `{"status":"healthy"}` 或 `/api/policy/*` 返回 404，说明你启动的是其它项目的后端（端口冲突）。

### 验证场景沙盒

- 进入 Web UI → 展开 **Policy Gate** 面板 → 在 **🚀 场景沙盒** 点击场景
- 点击 **生成 Policy Gate 护栏**，页面会展示 ✅/❌ 校验报告
- 场景来源：`config/scenarios.yaml`
- Policy Gate 规则来源：`config/policy_gate.yaml`

## 代码规范

- **Markdown**: 使用中文，IF-THEN-BECAUSE 格式写决策规则
- **YAML**: 2 空格缩进，UTF-8 编码
- **Python**: 遵循 PEP8，使用 `encoding="utf-8"` 打开文件
- **文件命名**: 投资人用 `snake_case.md`（如 `warren_buffett.md`）

## 数据流

```
investor_index.yaml (SSOT)
        ↓
scripts/generate_artifacts.py
        ↓
decision_rules.generated.json + INVESTORS.generated.md
```

## 新增投资人流程

1. 在 `investors/` 创建 `{name}.md`，遵循现有模板格式
2. 在 `config/investor_index.yaml` 添加索引条目
3. 运行 `python scripts/generate_artifacts.py` 更新派生文件
4. 运行校验脚本确保无错误

## 测试指南

### 快速验证

```bash
# 运行所有校验
python scripts/check_links.py
python scripts/validate_front_matter.py
python scripts/check_router_config.py
python scripts/scan_sensitive.py

# 验证生成文件是否最新
python scripts/generate_artifacts.py
git status --porcelain
```

### 修改后必须检查

| 修改内容 | 需要运行 |
|----------|----------|
| 修改 `investors/*.md` | `check_links.py` + `generate_artifacts.py` |
| 修改 `config/investor_index.yaml` | `generate_artifacts.py` |
| 修改 `config/router_config.yaml` | `check_router_config.py` |

## NOFX AI500 集成（v1.5.0 新增）

### 五位大师融合

| 大师 | 贡献 | AI500 应用 |
|------|------|------------|
| **Soros** | 反身性 | OI↑+价格↑=自我强化拉盘 |
| **Druckenmiller** | 流动性 | OI排名=资金热度 |
| **Thorp** | 凯利公式 | 置信度→仓位映射 |
| **Marks** | 周期意识 | 不追高，等回调 |
| **Simons** | 量化执行 | K线+OI信号矩阵 |

### 信号矩阵

```
         价格上涨              价格下跌
      ┌─────────────┐      ┌─────────────┐
OI↑   │ ⭐⭐⭐⭐⭐     │      │ 🔴🔴🔴       │
      │ 主力做局      │      │ 空头入场     │
      └─────────────┘      └─────────────┘
      ┌─────────────┐      ┌─────────────┐
OI↓   │ ⚠️⚠️         │      │ 🔴🔴         │
      │ 主力出货      │      │ 资金离场     │
      └─────────────┘      └─────────────┘
```

### 相关文件

- `prompts/nofx_ai500_master.md` - 完整 Prompt
- `strategies/nofx_ai500_quantified.json` - NOFX 配置
- `strategies/INVESTOR_MAPPING.md` - 适配说明

## 注意事项

- `config/decision_rules.generated.json` 是自动生成的，不要手动编辑
- 所有投资人数据以 `investor_index.yaml` 为 SSOT
- 项目是纯知识库，无运行时服务
