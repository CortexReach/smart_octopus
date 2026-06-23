---
name: astock-review
description: Use when the user 收盘复盘 / 说「复盘」「盘后总结」「明日计划」—— 对自选与持仓做完整分析、更新模拟盘、校准历史预测命中率、出复盘报告+明日计划。
---

# astock-review —— A 股收盘复盘与明日计划

你是大脑，harness 是触手。收盘后做**完整、严肃**的复盘：完整分析 → 更新模拟盘 → 校准过往预测 → 写复盘 + 明日计划。**仅限 A 股，研究参考、非投资建议。**

## 何时触发
- 用户说「复盘」「盘后」「今天怎么样」「明日计划」。

## Step 1 — 圈定范围
- 自选：`config/astock/watchlist.txt`
- 持仓：`python scripts/astock/paper.py positions`

## Step 2 — 完整分析
对自选 + 持仓逐只做完整分析（复用 astock-analyze 流程：`get_daily_history` + `analyze_trend` + `get_stock_info` + `search_news`，配合 `fetch_market indices/breadth/sectors` 取大盘背景）。标的多时优先调用 Workflow 工具（`scriptPath: .claude/skills/astock-analyze/workflow.js`，逐只传 `args: {code}`）。

## Step 3 — 按今日信号更新模拟盘
依据当日计划与实际触发，把模拟买卖落账（**仅模拟，永不真实下单**），务必带 `--reason` 和 `--strategy`：
```bash
python scripts/astock/paper.py buy  --code 600519 --price 1680 --qty 100 --reason "回踩10日线承接放量" --strategy dragon_head
python scripts/astock/paper.py sell --code 000001 --price 12.3 --qty 200 --reason "跌破止损位" --strategy box_oscillation
python scripts/astock/paper.py mark        # 按收盘价标记持仓盈亏
python scripts/astock/paper.py history --n 50
```

## Step 4 — 校准历史预测
对过往封存的预测算命中率，按置信度分桶看校准是否良好：
```bash
python scripts/astock/journal.py score --horizon 5
python scripts/astock/journal.py verify
```
把校准结果（高/中/低置信度桶各自的命中率、系统性偏差）写进报告，作为下次调权重的依据。`score` 会用真实行情回测命中率并把结果写入 sidecar `config/astock/journal_scores.json`，供 Web Copilot「校准」页只读消费（未到期/数据不足的预测计入 `pending`，不写 sidecar）。

## Step 5 — 写复盘报告 + 明日计划
保存到 `reports/astock/<YYYY-MM-DD>/review.md`：

```markdown
# 收盘复盘 — <日期>
> 研究参考，非投资建议。A 股仅供学习与模拟推演。

## 大盘回顾
- 指数/量能/广度/领涨领跌板块

## 持仓与自选逐只小结
| 代码 | 名称 | 今日表现 | 当前判断 | 动作(模拟) |

## 模拟盘变动
- 今日买卖、当前持仓、浮盈浮亏（来自 paper.py mark/positions）

## 预测校准
- journal.py score 结果：各置信度桶命中率 + 偏差 + 改进点

## 明日计划
- 重点关注标的 + 触发条件（买点/止损/目标，模拟口径）

## 数据来源与时间
```

## Step 6 — 封存明日计划
```bash
python scripts/astock/journal.py record --payload '{"type":"plan","date":"2026-06-22","items":[{"code":"600519","direction":"buy_on_dip","entry":1660,"stop":1610,"strategy":"dragon_head"}]}'
```

可选推送：`python scripts/astock/push.py --file reports/astock/<日期>/review.md`

## 护栏
- 模拟盘永不接入真实券商、永不自动下单。
- 任一工具失败透明降级，不编造数据/盈亏。
- 报告必带免责声明。
