# A 股 Claude harness 用法说明

> 仅供研究学习，不构成投资建议。本系统只输出研究性分析与模拟盘记录，**不接券商、不下真单**。
> 面向使用者的快速上手与页面操作指南见 [`docs/astock-usage.md`](./astock-usage.md)；本文是工具 / 接口 / 字段级参考。

## 1. 定位

A 股 Claude harness 是一套「Claude 大脑 + harness 触手」的章鱼式架构：

- **Claude 是大脑**：负责所有推理、判断、决策、裁决与表达。
- **harness 是触手**：`scripts/astock/` 下的一组小工具只负责取数、记账、推送，不做判断。
- **范围**：仅限 A 股（沪深主板 / 创业板 / 科创板 / 北交所）。非 A 股标的会被工具直接拒绝（`error: not_ashare:<code>`）。
- **能力边界**：只产出研究建议与模拟盘（paper trading），**不接入任何券商交易接口、不执行真实下单**。

## 2. 数据源

| 维度 | 数据源 | 说明 |
| --- | --- | --- |
| 个股行情 / 资料 / 新闻 | AkShare | 日线、实时报价、基础资料、个股新闻（best-effort） |
| 大盘指数 / 市场宽度 | TickFlow | 主要指数、市场广度等大盘画像增强 |

- TickFlow 需要 `TICKFLOW_API_KEY`，通过 `.env` 注入（参见 `.env.example`，Key 申请：<https://tickflow.org>）。
- TickFlow 为**可选增强**：未配置时大盘类工具会退回 AkShare 可得范围，不会拖垮整个分析流程。

## 3. 数据工具命令清单（`scripts/astock/`）

所有工具从仓库根目录以模块方式运行，例如：

```bash
python -m scripts.astock.fetch_stock get_daily_history --code 600519 --days 120
```

### 统一 JSON 信封

每个工具都向 stdout 打印一行 JSON，字段固定如下；`ok=true` 退出码 0，`ok=false` 退出码 1：

```json
{
  "ok": true,
  "tool": "fetch_stock.get_daily_history",
  "code": "600519",
  "data": { "...": "工具结果" },
  "source": "akshare",
  "error": null,
  "generated_at": "2026-06-21T09:30:00+08:00"
}
```

- `ok`：布尔，是否成功。
- `tool`：工具/子命令标识。
- `code`：相关标的代码（无标的时为 `null`）。
- `data`：成功时的结果载荷，失败时为 `null`。
- `source`：数据来源（如 `akshare` / `tickflow`），可空。
- `error`：失败原因字符串，成功时为 `null`。
- `generated_at`：东八区 ISO8601 时间戳。

### fetch_stock —— 单只个股数据（AkShare）

| 子命令 | 用途 | 示例 |
| --- | --- | --- |
| `get_daily_history` | 日线历史 | `python -m scripts.astock.fetch_stock get_daily_history --code 600519 --days 120` |
| `get_realtime_quote` | 实时报价 | `python -m scripts.astock.fetch_stock get_realtime_quote --code 000001` |
| `get_stock_info` | 基础资料 | `python -m scripts.astock.fetch_stock get_stock_info --code 300750` |
| `analyze_trend` | 趋势/均线技术快照 | `python -m scripts.astock.fetch_stock analyze_trend --code 600519 --days 60` |

### fetch_market —— 大盘数据（TickFlow / AkShare）

| 子命令 | 用途 | 示例 |
| --- | --- | --- |
| `indices` | 主要指数 | `python -m scripts.astock.fetch_market indices` |
| `breadth` | 市场广度（涨跌家数等） | `python -m scripts.astock.fetch_market breadth` |
| `sectors` | 行业涨跌排名 | `python -m scripts.astock.fetch_market sectors` |
| `concepts` | 概念涨跌排名 | `python -m scripts.astock.fetch_market concepts` |
| `limit_up` | 涨停板池 | `python -m scripts.astock.fetch_market limit_up` |

### screen —— 全市场选股原料

| 子命令 | 用途 | 示例 |
| --- | --- | --- |
| `limit_up` | 涨停池原料 | `python -m scripts.astock.screen limit_up` |
| `sector_leaders` | 板块领涨 | `python -m scripts.astock.screen sector_leaders` |
| `concept_leaders` | 概念领涨 | `python -m scripts.astock.screen concept_leaders` |
| `hot` | 热门股 | `python -m scripts.astock.screen hot` |

### search_news —— 个股新闻检索（best-effort）

| 子命令 | 用途 | 示例 |
| --- | --- | --- |
| `search_stock_news` | 检索个股相关新闻 | `python -m scripts.astock.search_news search_stock_news --code 600519 --query 业绩 --n 10` |

### paper —— 模拟盘账本

| 子命令 | 用途 | 示例 |
| --- | --- | --- |
| `buy` | 模拟买入 | `python -m scripts.astock.paper buy --code 600519 --price 1680 --qty 100 --reason "突破确认" --strategy volume_breakout` |
| `sell` | 模拟卖出 | `python -m scripts.astock.paper sell --code 600519 --price 1720 --qty 100 --reason "止盈"` |
| `positions` | 查看持仓 | `python -m scripts.astock.paper positions` |
| `history` | 查看成交历史 | `python -m scripts.astock.paper history` |
| `mark` | 按最新价做市值标记并回写账本 | `python -m scripts.astock.paper mark` |

默认账本文件为 `config/astock/paper_account.json`，可用 `--account-file` 覆盖。

### journal —— 不可篡改预测日志

| 子命令 | 用途 | 示例 |
| --- | --- | --- |
| `record` | 追加一条预测 | `python -m scripts.astock.journal record --payload '{"code":"600519","view":"看多","target":1800}'` |
| `list` | 列出历史预测 | `python -m scripts.astock.journal list` |
| `verify` | 校验哈希链完整性 | `python -m scripts.astock.journal verify` |
| `score` | 用真实行情回测命中率，结果写入 sidecar `config/astock/journal_scores.json` | `python -m scripts.astock.journal score --horizon 5` |

默认日志文件为 `config/astock/journal.jsonl`，可用 `--journal-file` 覆盖。

### push —— 报告推送

复用项目 `NotificationService` 推送 Markdown 报告：

```bash
python -m scripts.astock.push --file reports/astock/2026-06-21/analyze_600519.md
python -m scripts.astock.push --text "盘前关注：..."
```

## 4. 策略

- 内置策略位于 `strategies/*.yaml`，自定义策略可放在 `config/astock/my_strategies/`（通过 `AGENT_SKILL_DIR` 指向的目录与内置一并加载，**自定义同名策略覆盖内置**）。
- 策略 schema 新增 `usage` 字段，取值：
  - `analysis`：用于个股深度分析。
  - `selection`：用于盘前/盘中从全市场选股。
  - `both`：两类场景皆可。
- **premarket_catalyst（盘前强催化选股）**：`usage: selection` 的代表策略，盘前基于强事件 / 强催化，从全 A 股筛选当日值得关注的研究性候选清单（仅推荐，不含持仓管理）。

## 5. 技能（`.claude/skills/astock-*`）

| 技能 | 触发场景 |
| --- | --- |
| `astock-analyze` | 「分析 600519」「分析自选」——对个股做多镜头深度分析并产出决策仪表盘。 |
| `astock-premarket` | 「盘前」「今日关注」「开盘前选股」——从全市场素材选候选、结合自选出今日清单。 |
| `astock-intraday` | 「盘中」「盯盘」——轻量异动巡检，仅在触发条件命中时才深挖个股。 |
| `astock-review` | 「复盘」「盘后总结」「明日计划」——完整复盘、更新模拟盘、校准历史预测命中率。 |
| `astock-screen` | 「选股」「扫一遍市场」——独立全市场扫描，套用选股类策略输出带理由的排序候选。 |
| `astock-learn-strategy` | 「我教你一个战法」「把这篇文章整理成策略」——访谈/文档/复盘三种模式产出合规策略 YAML。 |

## 6. 工作流（客观性交叉验证）

- `astock-analyze`（`.claude/skills/astock-analyze/workflow.js`，经 Workflow 工具的 `scriptPath` 调用）：多策略镜头并行 + 对抗校验 + 裁决，输出客观个股决策，降低单一视角偏差。
- `astock-premarket`（`.claude/skills/astock-premarket/workflow.js`，经 Workflow 工具的 `scriptPath` 调用）：选股策略落地 → 候选复核 → 今日清单，由多 agent 交叉验证候选的真实催化与板块共振。

工作流的核心是让多个 agent 从不同策略镜头独立得出结论，再交叉校验，避免 Claude 单线推理产生确认偏差。

## 7. 模拟盘与预测日志

- **模拟盘 `paper.py`**：纯纸面记账，记录模拟买卖、持仓与盈亏，便于回看建议质量；不触达任何真实交易通道。`mark` 会把最新价、单标的浮动盈亏（`last_mark` / `unrealized`）与整体 `total_unrealized`、`marked_at` 回写账本，供 Web Copilot「模拟盘」直接展示现价与浮动盈亏。
- **预测日志 `journal.py`**：append-only 的 sha256 哈希链日志。每条记录形如：

  ```json
  {"seq": 1, "ts": "2026-06-21T09:30:00+08:00", "prev_hash": "GENESIS", "payload": {"...": "..."}, "hash": "<sha256>"}
  ```

  其中 `hash = sha256(prev_hash + "|" + canonical_payload + "|" + ts + "|" + seq)`，首条 `prev_hash` 为 `GENESIS`。`journal verify` 校验整条链是否被篡改，`journal score` 用真实行情对历史预测做命中率校准：它懒加载行情数据源，取每条预测日之后 `--horizon`（默认 5）根日线，按 target/stop/收盘兜底判定 `hit`/`miss`，未到期或数据不足的条目计入 `pending`。评分结果写入独立 sidecar `config/astock/journal_scores.json`（`{"<seq>": {"outcome", "confidence", "horizon", "scored_at"}}`，绝不改写 append-only 的 `journal.jsonl`），由 Web Copilot「校准」页只读消费（接口只读、不触网）。

## 8. 交付

- 报告产物按日期落到 `reports/astock/<date>/`（如 `reports/astock/2026-06-21/`）。
- 可选用 `push` 将报告或清单推送到已配置的通知渠道。
- 本地产物（`reports/astock/`、`config/astock/paper_account.json`、`config/astock/journal.jsonl`、评分 sidecar `config/astock/journal_scores.json`）默认在 `.gitignore` 中忽略，不入库；`config/astock/watchlist.txt` 与 `config/astock/my_strategies/` 可手动维护并保留。

## 9. 定时节律（盘前 / 盘中 / 盘后）

harness 可由本地定时任务驱动，让 Claude 在固定节奏自动跑对应技能。两个配套件：

- **交易日门控** `scripts/astock/trading_day.py`：A 股交易日退出码 0，非交易日退出码 1，输出 JSON 信封（`data.trading_day`）。供 shell `&&` 门控，避免周末/节假日空跑。
  ```bash
  python scripts/astock/trading_day.py && echo "今天是 A 股交易日"
  ```
- **节律运行器** `scripts/astock/run_routine.sh <premarket|intraday|review|screen|analyze>`：先做交易日门控，再以 headless 方式 `claude -p` 触发对应 `astock-*` 技能，日志追加到 `reports/astock/_cron/<routine>.log`。可用环境变量 `CLAUDE_BIN` 指定 claude 可执行文件。

> 运行器**不会**自行写入你的 crontab / launchd；请自行安装下列任一方式。两者都已含交易日门控，非交易日自动跳过。

### 方式 A：cron（Linux / macOS 通用）

`crontab -e` 追加（请把路径换成你的仓库绝对路径）：

```cron
# 盘前 09:00：选股 + 自选 → 今日清单
0 9 * * 1-5  /abs/path/smart_octopus/scripts/astock/run_routine.sh premarket
# 盘中 09:30-15:00 每 30 分钟：盯持仓与关注股异动
*/30 9-14 * * 1-5  /abs/path/smart_octopus/scripts/astock/run_routine.sh intraday
# 盘后 15:10：复盘 + 更新模拟盘 + 校准 + 明日计划
10 15 * * 1-5  /abs/path/smart_octopus/scripts/astock/run_routine.sh review
```

`* * 1-5` 仅排除周末；法定节假日由脚本内的交易日门控（依赖 `exchange-calendars`，建议安装以提高准确度）再次过滤。

### 方式 B：macOS launchd

为每个节律建一个 `~/Library/LaunchAgents/com.astock.<routine>.plist`，`ProgramArguments` 指向 `run_routine.sh <routine>`，用 `StartCalendarInterval` 设定时间，再 `launchctl load` 加载。日志同样落到 `reports/astock/_cron/`。

## 9.5 Web → harness 桥（网页直接用 claude 大脑分析）

除 CLI 与定时节律外，Web 工作台的 **首页 / 问股 / 持仓 / AI建议** 四个页面已重接到本机 `claude` CLI（A 股 harness 大脑）：页面点击 → 后台以 `claude -p` headless 触发对应 `astock-*` 技能 → 技能产出报告 → 页面渲染 markdown。

| 页面 | 路由 | 触发技能 | 输入 |
| --- | --- | --- | --- |
| 首页（个股分析） | `/` | `astock-analyze` | A 股代码 |
| 问股 | `/chat` | 对话式 claude（挂载 astock 工具） | 自由文本 |
| 持仓 | `/portfolio` | `astock-review` | 无 |
| AI建议 | `/decision-signals` | `astock-screen` | 无 |

### 接口（`/api/v1/harness`）

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `POST` | `/run` | 校验输入 → 后台异步触发，返回作业 `{id, status}` |
| `GET` | `/jobs/{id}` | 查询作业状态；成功后带 `report_date`/`report_name`（技能页）或 `result_text`（问股） |
| `GET` | `/jobs` | 最近作业列表 |

- 作业异步执行（`claude -p` 可能耗时数分钟），前端轮询作业状态，完成后用 Copilot 既有 `/copilot/reports` 接口取报告 markdown 渲染；问股答案直接来自作业 `result_text`。
- 技能页报告产物仍落在 `reports/astock/<date>/`，与 CLI/定时节律一致。

### 前置条件与配置

- 需本机**已安装并登录 `claude` CLI**（与 `run_routine.sh` 同一依赖）。未安装时 `POST /run` 直接返回 503「claude harness 不可用」，**绝不静默回退**到旧 LLM 流水线；其它入口（CLI、定时任务、其余页面）不受影响。
- 非 A 股代码（首页）返回 400 `not_ashare:<code>`。
- 相关环境变量（见 `.env.example`）：
  - `CLAUDE_BIN`：claude 可执行文件，默认 `claude`，可指向绝对路径。
  - `CLAUDE_PERMISSION_MODE`：headless 权限模式，默认 `bypassPermissions`（headless 无法应答交互式权限提示，必须用非交互模式，否则技能首个工具调用即卡住）。
  - `ASTOCK_HARNESS_MAX_CONCURRENCY`：后台 claude 作业并发上限，默认 2。
  - `ASTOCK_HARNESS_TIMEOUT`：单作业超时秒数，默认 1200（多镜头分析较重；自选较多时复盘可适当调高，如 1800）。
- 执行细节（为兼顾交互延迟与可靠性）：
  - 子进程注入仓库 `.venv/bin` 到 `PATH`，保证技能内 `python -m scripts.astock.*` 调用具备项目依赖（pandas 等）。
  - Web 入口的 prompt 要求 claude **inline 顺序完成、不调用 Workflow 工具**（review/screen 另要求精简要点式），避免逐只标的/全市场扇出成多 agent 工作流导致单次请求十几分钟乃至超时；需要完整多 agent 交叉验证时仍可走 CLI/定时节律直接触发技能。
- 安全：子进程一律以 argv 方式执行（绝不 shell 插值），个股代码先过 A 股白名单校验。

> 旧 in-app LLM 流水线端点未删除，作为回滚路径保留；如需恢复旧页面，前端改回调用对应旧 API 即可。

### Web 其余页面的 harness 化

为贯彻「Claude 大脑 + harness 触手」的定位，以下页面也按 harness 口径调整（仅前端展示层，不改后端契约）：

- **用量**（`/usage`）：从「按模型统计 token」改为「Claude 大脑·运行记录」，基于 `GET /api/v1/harness/jobs` 展示今日运行/进行中/成功/失败、按技能（分析/问股/复盘/选股）分布与最近作业耗时。作业为内存态（重启清空），CLI/定时节律的运行不计入此处。旧 `usage` 后端与接口保留作回滚。
- **设置**（`/settings`）：从设置导航隐藏旧的多渠道 LLM 配置（`ai_model` 分类），改以只读「Claude 大脑（harness）」说明卡呈现——claude 为唯一大脑、模型不在 UI 选择，相关配置经 `.env`（`CLAUDE_BIN` / `CLAUDE_PERMISSION_MODE` / `ASTOCK_HARNESS_MAX_CONCURRENCY` / `ASTOCK_HARNESS_TIMEOUT` / `TICKFLOW_API_KEY`）。`LLMChannelEditor` 组件与后端 `ai_model` 配置项均保留作回滚。
- **策略**（`/strategies`）：管理 `strategies/*.yaml`（内置只读、自定义可写），本就是 harness 原生页，无模型选择语义。

## 10. 合规声明

本 harness 的所有分析、选股、模拟盘与预测日志**仅供研究与学习参考，不构成任何投资建议**。市场有风险，决策需谨慎，由使用者自行承担一切后果。
