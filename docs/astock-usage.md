# A 股 Claude Harness 使用文档

> 仅供研究学习，不构成投资建议。本系统只产出研究性分析与模拟盘（paper trading）记录，**不接券商、不下真单**。
> 本文是面向使用者的操作指南；工具/接口/字段级参考见 [`docs/astock-harness.md`](./astock-harness.md)。

---

## 1. 这是什么

「Claude 大脑 + harness 触手」的章鱼式 A 股研究助手：

- **Claude 是大脑**：负责所有推理、判断、裁决、表达。
- **harness 是触手**：`scripts/astock/` 一组小工具只负责取数 / 记账 / 推送，不做判断。
- **范围**：仅 A 股（沪深主板 / 创业板 / 科创板 / 北交所）。非 A 股一律拒绝（`not_ashare:<code>`）。
- **能力边界**：只产出研究建议与模拟盘，**永不接入真实交易**。

两种使用入口：

| 入口 | 适合 | 大脑 |
| --- | --- | --- |
| **Web 工作台** | 点点点、看报告、看模拟盘 | 后台 `claude -p` 起的 headless 会话 |
| **对话 / CLI** | 直接让当前 Claude 当大脑、或脚本化定时 | 当前 Claude 会话 / `claude -p` |

---

## 2. 前置准备

1. **claude CLI**：本机已安装并登录（Web 入口依赖它；用 `claude --version` 自检）。
2. **Python 环境**：仓库根建 `.venv` 并装依赖：
   ```bash
   python -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
3. **`.env`（可选增强）**：复制 `.env.example`，按需配置：
   - `TICKFLOW_API_KEY`：大盘指数/宽度增强（不配也能跑，退回 AkShare 可得范围）。
   - `CLAUDE_BIN`：claude 可执行文件，默认 `claude`，可填绝对路径。
   - `CLAUDE_PERMISSION_MODE`：headless 权限模式，默认 `bypassPermissions`。
   - `ASTOCK_HARNESS_MAX_CONCURRENCY`：Web 后台并发 claude 作业上限，默认 `2`。
   - `ASTOCK_HARNESS_TIMEOUT`：单作业超时秒数，默认 `1200`（自选多时复盘可调高至 `1800`）。
4. **可选**：`config/astock/watchlist.txt` 一行一个代码维护自选；`config/astock/my_strategies/*.yaml` 放自定义策略。

> 不配置 key 也能运行，配置后增强能力；**唯一硬依赖是 Web 入口需要已登录的 claude CLI**。

---

## 3. 启动 Web 工作台

```bash
# 终端 1：后端 API（:8000）
.venv/bin/python -m uvicorn server:app --host 127.0.0.1 --port 8000
#   或： python main.py --serve

# 终端 2：前端开发服务器（:5173，自动把 /api 代理到 :8000）
cd apps/octopus-web && npm ci && npm run dev
```

浏览器打开 **http://localhost:5173/**。（若启用了登录，会跳 `/login`，登录后再用。）

> 生产部署可 `cd apps/octopus-web && npm run build` 产出到 `static/`，由后端直接托管，无需单独跑前端。

---

## 4. 页面速查（重要：报告去哪看）

四个分析页都已重接到 claude harness 大脑——点击 → 后台跑对应技能 → 渲染产出的 markdown。

| 页面 | 路由 | 触发技能 | 输入 | 产物 / 在哪看 |
| --- | --- | --- | --- | --- |
| **首页** 个股分析 | `/` | `astock-analyze` | A 股代码 | 报告**当场渲染在本页**，并落到 `reports/astock/<日期>/<code>.md` |
| **问股** | `/chat` | 对话式 claude | 自由提问 | 答案**当场渲染在本页**（来自 claude 输出，不落报告文件） |
| **持仓** 复盘 | `/portfolio` | `astock-review` | 无 | 复盘报告当场渲染，并落 `reports/astock/<日期>/review.md` |
| **AI 建议** 选股 | `/decision-signals` | `astock-screen` | 无 | 候选清单当场渲染，并落 `reports/astock/<日期>/screen-<HHMM>.md` |
| **副驾** Copilot | `/copilot` | —（只读） | — | **所有分析/复盘报告的归档**（今日清单）+ 模拟盘 + 预测校准 |
| **策略** | `/strategies` | —（增删改查） | — | 内置/自定义策略管理 |

> 🔑 **关键澄清**：
> - **个股/复盘/选股报告只在「触发它的那一页」当场渲染，或之后到「副驾 → 今日清单」按日期回看。**
> - **`/chat`（问股）只显示问答，不显示个股分析报告**；分析报告别去 `/chat` 找。
> - 若分析是在对话里直接让 Claude 跑技能产出的（没走 Web），网页不会自动出现"提交记录"，但报告文件已落到 `reports/astock/<日期>/`，可在**副驾 → 今日清单**选对应日期查看。

---

## 5. 典型用法

### 5.1 在 Web 分析一只个股
1. 打开首页 `/`，输入代码（如 `300496`），点「分析」。
2. 页面显示「claude 正在分析（多镜头工作流，可能需要数分钟）…」。
3. 约 4–6 分钟后，决策仪表盘 markdown 直接渲染（结论 / 评分 / 趋势 / 买卖点 / 风险 / 催化 / 操作清单 / 数据来源）。
4. 之后随时可在**副驾 → 今日清单**按日期回看同一份报告。

### 5.2 在 Web 问股
打开 `/chat`，问「601975 现在技术面怎么样？用 harness 取最新行情」之类，claude 会按需调工具取数后作答（约 1–2 分钟）。

### 5.3 持仓复盘 / 全市场选股
- `/portfolio` 点「复盘持仓 + 自选」→ 对 `watchlist.txt` + 模拟盘持仓做复盘、更新模拟盘、校准历史预测、出明日计划。
- `/decision-signals` 点「全市场扫描选股」→ 套用选股策略输出带理由的排序候选。

### 5.4 在对话里直接让 Claude 当大脑（不走 Web）
直接对 Claude 说：

- 「分析 300496」/「看看中科创达」→ 触发 `astock-analyze`
- 「盘前」「今日关注」→ `astock-premarket`
- 「盯盘」「盘中」→ `astock-intraday`
- 「复盘」「明日计划」→ `astock-review`
- 「选股」「扫一遍市场」→ `astock-screen`
- 「我教你一个战法」「把这篇文章整理成策略」→ `astock-learn-strategy`

产物同样落 `reports/astock/<日期>/`，可在副驾页查看。

### 5.5 直接用 harness CLI 工具（脚本/调试）
```bash
# 个股
.venv/bin/python -m scripts.astock.fetch_stock analyze_trend --code 300496 --days 60
# 大盘
.venv/bin/python -m scripts.astock.fetch_market breadth
# 模拟盘
.venv/bin/python -m scripts.astock.paper positions
# 预测日志校验
.venv/bin/python -m scripts.astock.journal verify
```
完整子命令清单见 [`docs/astock-harness.md`](./astock-harness.md) 第 3 节。

---

## 6. 定时节律（盘前 / 盘中 / 盘后自动跑）

`scripts/astock/run_routine.sh <premarket|intraday|review|screen|analyze>` 会先做交易日门控（非交易日跳过），再以 `claude -p` 触发对应技能，日志落 `reports/astock/_cron/<routine>.log`。

用 `crontab -e` 装（路径换成你的仓库绝对路径）：
```cron
0 9 * * 1-5   /abs/path/scripts/astock/run_routine.sh premarket
*/30 9-14 * * 1-5  /abs/path/scripts/astock/run_routine.sh intraday
10 15 * * 1-5  /abs/path/scripts/astock/run_routine.sh review
```
详见 [`docs/astock-harness.md`](./astock-harness.md) 第 9 节（含 macOS launchd 方式）。

---

## 7. 模拟盘与预测日志

- **模拟盘**（`paper.py`）：纯纸面记账（买/卖/持仓/盈亏），`mark` 按最新价回写浮动盈亏；Web **副驾 → 模拟盘** 展示现价与浮盈。**永不真实下单。**
- **预测日志**（`journal.py`）：append-only sha256 哈希链；`verify` 校验未被篡改，`score` 用真实行情回测命中率，结果写独立 sidecar；Web **副驾 → 校准** 只读展示各置信度桶命中率。

---

## 8. 数据源与降级

- 个股行情/资料/新闻：AkShare（多 fetcher 兜底，如 Tencent/Efinance）。
- 大盘指数/宽度：TickFlow（需 key）+ AkShare。
- **单一数据源失败不拖垮整体**：工具会透明降级并在报告「数据来源与时间 / 失败项」里如实标注（如 `capital_flow timeout`、`news_not_configured`），**不编造数据**。

---

## 9. 常见问题（FAQ）

- **Q：首页/持仓/AI建议点了没反应或报「claude harness 不可用」（503）？**
  A：本机没装或没登录 claude CLI。安装并 `claude` 登录；或用 `CLAUDE_BIN` 指到正确路径。Docker/CI 等无 claude 的环境这几页不可用（设计如此，不静默回退）。
- **Q：为什么要等几分钟？**
  A：后台真在跑 `claude -p` 执行技能（取数 + 多镜头 + 证伪 + 裁决 + 写报告）。Web 入口已优化为 inline 顺序执行以控制延迟，仍需数分钟属正常。
- **Q：在 `/chat` 看不到我刚分析的个股报告？**
  A：`/chat` 是**问答页**，不展示个股分析报告。去**首页**（触发当场渲染）或**副驾 → 今日清单**（按日期回看）。
- **Q：报告里很多字段显示失败 / N/A？**
  A：对应数据源本次抓取失败（已透明降级）。结论会注明信息缺口，按"未验证"审慎参考；稍后数据源恢复可重跑。
- **Q：今天的报告里价格像是"盘中未定型"？**
  A：交易时段内取数得到的是当日未收盘 bar，量价会变；建议收盘后复跑复核。
- **Q：模拟盘会真的下单吗？**
  A：不会。`paper.py` 纯纸面记账，系统全程不接券商、不下真单。

---

## 10. 合规声明

本系统的所有分析、选股、模拟盘与预测日志**仅供研究与学习参考，不构成任何投资建议**。市场有风险，决策需谨慎，由使用者自行承担一切后果。
