---
name: astock-intraday
description: Use when the user 盯盘 during trading hours / 说「盘中」「盯盘」「实时看一下持仓和自选」—— 轻量异动巡检，只在触发条件命中时才深度分析。
---

# astock-intraday —— A 股盘中轻量盯盘

你是大脑，harness 是触手。盘中追求**快和省**：先做一遍轻量异动巡检，只有触发异动时才对个股深挖，**不要每次都跑完整 Workflow**。**仅限 A 股，研究参考、非投资建议。**

## 何时触发
- 用户说「盘中」「盯盘」「现在持仓怎么样」「自选有没有异动」。

## Step 1 — 圈定盯盘范围
- 模拟持仓：`python scripts/astock/paper.py positions`
- 自选：读取 `config/astock/watchlist.txt`
- 合并去重，得到盯盘列表（持仓优先级最高）。

## Step 2 — 轻量实时巡检
对列表逐只拉实时报价（轻量，不取日线、不查新闻）：
```bash
python scripts/astock/fetch_stock.py get_realtime_quote --code 600519
```
读 JSON 信封的 `data`：看涨跌幅、量比、换手、是否破位等字段。

## Step 3 — 异动判定（你来判断）
标记以下任一异动：
- **急涨/急跌**：短时涨跌幅显著放大。
- **放量**：量比/成交异常放大。
- **破位**：跌破止损位/关键均线/平台。
- **到点**：触及计划买点或目标位/止损位。

只有命中异动的标的，才追加一条趋势确认：
```bash
python scripts/astock/fetch_stock.py analyze_trend --code 600519 --days 60
```
（持仓触及止损/目标时，必要时可附一次 `search_news.py` 查是否有突发消息。）

## Step 4 — 简短异动提醒
异动多时保存到 `reports/astock/<YYYY-MM-DD>/intraday-<HHMM>.md`；只有 1-2 条可直接答复用户。结构精简：

```markdown
# 盘中异动提醒 — <日期> <时间>
> 研究参考，非投资建议。A 股仅供学习与模拟推演。

- **<代码 名称>**：异动类型（急涨/放量/破位/到点）+ 当前价 + 建议动作（持有/减仓/止损/观察，模拟盘口径）
- ...
- **无异动标的**：一行带过（如「其余 N 只平稳」）
```

## Step 5 — 可选
- 重大异动可推送：`python scripts/astock/push.py --file reports/astock/<日期>/intraday-<HHMM>.md`
- 盘中通常**不封存 journal**，正式预测/计划留给盘前与复盘。若实际执行了模拟买卖，再用 `paper.py buy/sell` 记录。

## 护栏
- 不每次都调用完整 `astock-analyze` Workflow，避免浪费。
- 永不接入真实券商、永不自动下单。
- 实时数据失败时透明降级，不编造价格。
- 提醒必带免责声明。
