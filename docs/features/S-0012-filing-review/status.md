# S-0012 · 私人研究簿与财报复核

[实用示例](../../filing-review.md) · [需求](../../../stories/S-0012-filing-review.md) · [验证约定](../../../prompts/S-0012-filing-review.md) · [故障记录](../../../sessions/S-0012-filing-review/failures.md)

对应 `stories/S-0012-filing-review.md` 和 `prompts/S-0012-filing-review.md`。

## 如何判断服务在工作

1. 通过安全隧道访问仅绑定回环的服务。打开 `/review`，使用实例的访问码。不要把模型密钥当成访问码。页面仅在运行时使用输入值。
2. 在每条记录查看原问题、专家理由、改判条件、引用、基准期及最近成功检查时间。初次登记也会比对现状，单独显示当时已经触发的条件。重启后这些信息仍须一致。
3. 查看定时器和服务的退出码。定时器在激活后 75 秒和主机当地每小时 17 分触发，调度精度 30 秒，停机期间错过日历时点会补查。数据源失败时该次任务失败，下轮仍会重试。数据时间早于已保存资料时不覆盖。
4. 每份新报告只对指定的一个指标下判定。其他专家判断继续保留。复核器不加载模型密钥。上次成功时间超过三小时，研究簿会显示提醒。没有外发私人记录。

## 复现与检查

在仓库根目录运行以下命令。历史回放只读两份官方报表，不写研究簿。

```sh
python -m pytest -q tests scripts/test_research_contracts.py
python scripts/filing_review.py --replay
python scripts/validate-docops.py
```

以下为受管主机的只读状态命令。已在安全环境注入实例令牌的维护者可执行 `python scripts/verify_resident.py` 复核检索和风控。显式指定 `--committee MSFT` 或 `--committee TW:2330` 时，首次会产生付费示范会诊，并登记持续追踪。核验程序会先查最近 50 条是否已有该示范。

```sh
systemctl is-enabled imh.service imh-filings.timer
systemctl is-active imh.service imh-filings.timer
systemctl list-timers imh-filings.timer
systemctl show imh-filings.service -p Result -p ExecMainStatus
journalctl -u imh-filings.service -n 8 --no-pager
```

## 运行条件与恢复

[服务配置](../../../runbooks/imh/imh.service)与[财报定时器](../../../runbooks/imh/imh-filings.timer)供受管 Linux 环境使用。自建实例请先准备独立非登录用户、私有状态目录和 Python 3.11 环境。用[精简依赖](../../../runbooks/imh/requirements-cpu.txt)运行。应用和模型目录只读，状态目录仅服务用户可写。部署时单独提供实例令牌及受保护的模型环境。示例中的启动钩子由主机维护者提供，仅向临时运行目录注入指定变量，启动后立即移除。不可直接复制其他项目的整份密钥配置。

服务采用[固定版本的 MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf)，将原始 `onnx/model.onnx` 与 `tokenizer.json` 放在 `IMH_ONNX_DIR`。程序检查两个文件的 SHA-256，运行全精度推理、带掩码的均值池化和单位归一化。原先的桌面运行方式保留。

私有数据库由 `IMH_JOURNAL` 指定。设置该变量或 `IMH_PRIVATE=1` 都强制每次会诊记录并验证反证。两者均未设置的独立旧客户端默认不保存，只有提供 `watch` 或请求 `record=true` 时才写入。新版页面会明确提示留存。使用 SQLite 备份接口备份，再检查完整性。主表、复核事件禁止更新和删除，巡检状态单独更新。摘要用于发现意外损坏，不能证明管理员未修改文件。不要把数据库或模型配置提交到仓库。手册升级与研究簿分开管理，回退时先停财报定时器，切回上一版程序并重新核验，保留私有数据库。初次安装可停用两个新单元，原有手册排程不变。

## 实测范围

- 实例重启后从本地重载 477 个向量。三个中文检索问题和三种风控情境均通过，每组风控核对八条依据。无令牌访问被拒绝。
- 两次成功的真实示范分别登记微软和台积电，均以 2026-09-30 为基准，有两位成员、逐条引证和改判条件。两例与历史重放独立。服务没有连接券商或个人账户。
- 使用微软 2026 年 6 月、9 月官方报表重放，低于 40% 的示例条件触发一次，重复读取零追加。没有把未来尚未披露的财报标为通过。
- 数据源范围限于这两条官方路径。台湾证交所提供当前表，服务无法重建缺失的中间期。新一期是否已经公开受来源更新进度影响。

- 2026-12-13 01:52:22（上海时间）服务器定时器自行触发。约四秒后核对完两家公司，零失败、零重复事件，原始记录摘要与数据库快速检查均通过。
