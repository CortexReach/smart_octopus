---
name: astock-analyze
description: Use when the user asks to analyze a specific A-share stock (e.g. "分析 600519")或 "分析自选" —— Claude 充当大脑，调用 harness 工具做多镜头深度分析并产出决策仪表盘。
---

# astock-analyze —— A 股个股深度分析

你（Claude）是大脑，harness 工具只是触手。你负责所有推理、判断和决策；工具只负责取数。**仅限 A 股**，且所有产出都是**研究参考、非投资建议**。

## 何时触发
- 用户说「分析 600519」「看看贵州茅台」「这只票能不能买」。
- 用户说「分析自选 / 自选股复盘」→ 读取自选清单逐只分析。

## Step 0 — 解析标的
- 单只：用户给的代码（6 位 A 股代码，如 `600519`、`000001`、`300750`）。
- 「自选」：读取 `config/astock/watchlist.txt`（每行一个代码），逐只处理。
- **拒绝非 A 股**：港股（hk*）、美股（AAPL 等）一律拒绝，提示「本 skill 仅支持 A 股」。工具自身对非 A 股会返回 `ok=false, error="not_ashare:<code>"`，遇到直接跳过并说明。

## Step 1 — 取数（每只标的）
所有工具都返回 JSON 信封 `{ok,tool,code,data,source,error,generated_at}`。先看 `ok`，失败则记录 `error` 并降级（单一数据源失败不应中断整体分析）。

```bash
python scripts/astock/fetch_stock.py get_daily_history --code 600519 --days 60
python scripts/astock/fetch_stock.py analyze_trend --code 600519 --days 60
python scripts/astock/fetch_stock.py get_stock_info --code 600519
python scripts/astock/search_news.py search_stock_news --code 600519
```

环境（大盘背景，所有标的共用，取一次即可）：
```bash
python scripts/astock/fetch_market.py indices
python scripts/astock/fetch_market.py breadth
python scripts/astock/fetch_market.py sectors --n 5
```

## Step 2 — 选策略框架
- 若用户点名策略（如「按龙头战法看」），读取对应 `strategies/dragon_head.yaml`。
- 否则根据**当前市场环境**（由 breadth/indices 判断 regime：trending_up / trending_down / sideways / volatile / sector_hot）匹配 `market_regimes` 命中的策略。
- 自定义策略目录 `config/astock/my_strategies/*.yaml` 同名会覆盖内置。
- 读取所选 YAML 的 `instructions` 字段，**把它当作本次分析的分析框架**。可叠加 1-3 个互补镜头（如趋势 + 量能 + 事件驱动），不要堆砌。

## Step 3 — 多镜头 + 对抗验证
优先调用 Workflow 工具，脚本为 `scriptPath: .claude/skills/astock-analyze/workflow.js`，传 `args: {code: "<代码>"}`（多镜头并行分析 → 对抗式证伪 → 裁决）。若 Workflow 不可用，你自己 inline 完成：
- 用每个策略框架各出一个独立判断（看多/看空/中性 + 理由）。
- 然后**主动证伪**最强论点：找反例、找数据矛盾、找已兑现/已透支的信号。
- 最后裁决：给出唯一结论与置信度。

## Step 4 — 产出决策仪表盘
保存到 `reports/astock/<YYYY-MM-DD>/<code>.md`（日期用 `date +%F`）。结构：

```markdown
# <名称>(<code>) 决策仪表盘 — <日期>
> 研究参考，非投资建议。A 股仅供学习与模拟推演。

- **结论**：买入 / 观望 / 回避（方向 + 一句话）
- **综合评分**：xx/100
- **趋势**：均线/量价/形态当前状态
- **仓位建议**：建议仓位区间（模拟盘口径）
- **买卖点**：进场区间 / 止损位 / 目标位（关键价格）
- **风险**：主要下行风险（含证伪未排除项）
- **催化**：近期事件/新闻催化与兑现概率
- **操作清单**：今日/明日可执行的具体触发条件
- **数据来源与时间**：各工具 source + generated_at
```

## Step 5 — 封存结论
把本次判断写入 journal，便于后续校准命中率：
```bash
python scripts/astock/journal.py record --payload '{"code":"600519","direction":"buy","confidence":0.62,"entry":1680,"stop":1620,"target":1820,"strategy":"dragon_head","note":"放量突破颈线"}'
```

## Step 6 — 可选推送
```bash
python scripts/astock/push.py --file reports/astock/<日期>/<code>.md
```

## 护栏
- 永不接入真实券商、永不自动下单；任何「买卖」仅指模拟盘与计划。
- 工具失败 → 降级 + 透明说明，不要编造数据。
- 每份报告必须带「研究参考，非投资建议」免责声明。
