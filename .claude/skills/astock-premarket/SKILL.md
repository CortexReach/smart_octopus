---
name: astock-premarket
description: Use when the user runs a pre-open routine / 说「盘前」「今日关注」「开盘前选股」—— Claude 充当大脑，从全市场素材选候选、结合自选、出今日关注清单。
---

# astock-premarket —— A 股盘前选股与今日关注清单

你是大脑，harness 是触手。盘前目标：在开盘前从**全市场素材**里筛出值得关注的标的，结合自选股，输出可执行的今日计划。**仅限 A 股，研究参考、非投资建议。**

## 何时触发
- 用户说「盘前」「开盘前看一下」「今日关注 / 今日选股」。

## Step 1 — 读取选股策略
- 读取 `usage` 为 `selection` 或 `both` 的策略（内置 `strategies/*.yaml` + 自定义 `config/astock/my_strategies/*.yaml`，同名覆盖）。
- 优先「盘前催化 / 题材 / 事件驱动」类，如 `hot_theme.yaml`、`event_driven.yaml`、`dragon_head.yaml`、`volume_breakout.yaml`。
- 读取其 `instructions` 作为本次选股的筛选标准（**你来应用标准，工具只给原料**）。

## Step 2 — 拉全市场素材 + 新闻
工具返回 JSON 信封，先看 `ok`。
```bash
python scripts/astock/screen.py limit_up --n 20
python scripts/astock/screen.py sector_leaders --n 5
python scripts/astock/screen.py concept_leaders --n 5
python scripts/astock/screen.py hot --n 10
python scripts/astock/fetch_market.py indices
python scripts/astock/fetch_market.py breadth
python scripts/astock/fetch_market.py sectors --n 5
```
对初筛出的候选，逐个查新闻确认催化真伪：
```bash
python scripts/astock/search_news.py search_stock_news --code 600519
```

## Step 3 — 调用选股 Workflow
优先调用 Workflow 工具，脚本为 `scriptPath: .claude/skills/astock-premarket/workflow.js`（选股 → 甄别 → 今日清单）。若不可用，自己 inline：按策略 `instructions` 对 screen 素材打分排序，剔除概念蹭热点/高乖离/利空票。

## Step 4 — 合并自选
读取 `config/astock/watchlist.txt`，把自选股并入候选池，标注「自选」来源，避免遗漏长期跟踪标的。

## Step 5 — 甄别 Top 候选
对排名靠前的候选做一轮快速分析（可复用 astock-analyze 的取数逻辑：`fetch_stock get_daily_history + analyze_trend`），剔除经不起证伪的。

## Step 6 — 输出今日关注清单
保存到 `reports/astock/<YYYY-MM-DD>/premarket.md`：

```markdown
# 今日关注清单 — <日期>
> 研究参考，非投资建议。A 股仅供学习与模拟推演。

- **市场环境**：当前 regime + 大盘背景一句话
- **核心候选**（按优先级排序）：
  | 代码 | 名称 | 入选理由 | 命中策略 | 计划买点 | 止损 | 目标 |
  |------|------|----------|----------|----------|------|------|
- **自选股盘前提示**：自选中需重点留意的票与原因
- **今日预案**：分情况触发条件（放量突破/回踩承接/退潮规避）
- **数据来源与时间**
```

## Step 7 — 封存预测
把今日候选与方向写入 journal，盘后/次日用于校准：
```bash
python scripts/astock/journal.py record --payload '{"type":"premarket","date":"2026-06-21","candidates":[{"code":"600519","direction":"watch","reason":"题材扩散","strategy":"hot_theme"}]}'
```

可选推送：`python scripts/astock/push.py --file reports/astock/<日期>/premarket.md`

## 护栏
- 永不接入真实券商、永不自动下单；「计划买点」仅为模拟推演。
- 单一数据源失败不应中断整体流程，透明降级。
- 报告必带免责声明。
