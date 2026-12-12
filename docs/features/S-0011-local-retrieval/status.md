# S-0011 · 本地向量检索与会诊复核

[需求](../../../stories/S-0011-local-retrieval.md) · [验证约定](../../../prompts/S-0011-local-retrieval.md) · [故障记录](../../../sessions/S-0011-local-retrieval/failures.md) · [案例](../../committee-review.md)

对应 `stories/S-0011-local-retrieval.md` 和 `prompts/S-0011-local-retrieval.md`。

## 运行边界

Windows 的自动模式使用 NumPy，其他平台保留 Chroma。可显式设置 `IMH_VECTOR_BACKEND=numpy` 或 `IMH_VECTOR_BACKEND=chroma`。原来的 `IMH_TEXT_ONLY=1` 优先级更高，会关闭向量、会诊与风险接口。切换后请重启服务。Chroma 的原生运行条件没有改变。

NumPy 在本地加载同一个 [MiniLM 模型](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf)。对通过过滤的全部单位向量计算余弦相似度。会诊与风控还比较手册条件和查询中的字词，避免仅凭英文模型选人。匹配度不能解释为投资成功概率。

每次启动都校验数据行数、形状、数值、模型版本、内容指纹、校验和及真实查询。索引损坏或来源改变时先建候选，再回读并原子替换。新建失败不会把旧结果冒充为本版数据。只保存可重建的向量文件，不在其中存入问题或模型密钥。

## 本次实跑

| 项目 | 检查结果 |
|---|---|
| 建库和重启 | 172 个正文段落与 305 条规则，合计 477 个 384 维向量。新建和跨进程重载均通过。 |
| 普通查询 | 三个中文问题的首项分别为费雪、博格、索普，每组都返回了向量命中。组合过滤与不存在的人物也已复核。 |
| 会诊 | 两次实际调用 DeepSeek Flash，使用同一个虚构问题。两次引用均指向费雪及卡拉曼各自的规则，核实了人物、原始行、证据类型和百分比合计。 |
| 风控 | 危机、风险偏好上升、滞胀三组固定输入均满足预期。每组交叉核查 8 条证据，冲突单位被拒绝。 |
| 失败检查 | 无授权会诊返回 401。缺少风控依据时不得报成功。离线测试还覆盖越界引用、重复成员、截断回复和索引损坏。 |

测试使用临时回环端口，退出后关闭。没有接入券商、实时交易或个人持仓。实跑与离线回归分列，自动化测试不消费外部模型。

## 复现

在独立 Python 环境中安装项目依赖，并确保 `langchain-text-splitters`、`pytest` 与 `httpx` 可用。没有模型缓存时，先在可联网的环境中下载一次指定版本。已有缓存可跳过此命令。

```sh
python -c "from huggingface_hub import snapshot_download; from tools.local_vectors import MODEL, REVISION; snapshot_download(MODEL,revision=REVISION,allow_patterns=['*.json','*.txt','model.safetensors'])"
```

在仓库根目录执行以下命令。第一次检查可建立索引，重复执行可验证缓存复用。

```sh
python scripts/verify_local_research.py
python -m pytest -q tests scripts/test_research_contracts.py
```

要实测模型合成，须先在当前进程环境提供 `DEEPSEEK_API_KEY`。运行 `python scripts/verify_local_research.py --committee` 会额外发出一次付费请求，内容是虚构问题、六条公开规则及输出格式。不会发送实际持仓。手册检查规则编号的归属，不能代替逐句事实核实。

日常使用可在当前终端设置 `IMH_VECTOR_BACKEND=numpy`，并按需设置 `LLM_PROVIDER=deepseek`、`DEEPSEEK_API_KEY` 及自选的 `IMH_API_TOKEN`。访问令牌与模型密钥分开保管。启动 `python -m uvicorn services.rag_service:app --host 127.0.0.1 --port 8001`，在 [健康接口](http://127.0.0.1:8001/health) 核对向量后端、条数与就绪状态。模型已配置只说明配置存在。

## 限制与回退

精确搜索的计算量随语料增长，适合当前规模。重启后读入新资料。临时关闭向量时可用纯文字模式，完整会诊与风控仍需可用向量。原 Chroma 目录没有被覆盖，切回前先检查系统支持和索引版本。如需回退程序，以反向提交撤销本次变更，保留其他已有编辑。
