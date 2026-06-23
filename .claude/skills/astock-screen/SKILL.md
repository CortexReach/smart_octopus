---
name: astock-screen
description: Use when the user 想随时全市场扫描选股 / 说「选股」「扫一遍市场」「有什么票」—— 独立的全市场扫描，套用选股策略输出带理由的排序候选（无盘前/自选合并框架）。
---

# astock-screen —— A 股全市场扫描选股（随时）

你是大脑，harness 是触手。这是**独立、可随时调用**的选股扫描，逻辑与盘前选股一致，但**不绑定开盘前时点、不合并自选**——纯粹「从全市场素材里按策略选票」。**仅限 A 股，研究参考、非投资建议。**

## 何时触发
- 用户说「选股」「扫一遍市场」「现在有什么值得看的票」「按 XX 战法选几只」。

## Step 1 — 读取选股策略
- 读取 `usage` 为 `selection` 或 `both` 的策略（`strategies/*.yaml` + `config/astock/my_strategies/*.yaml`，同名覆盖）。
- 用户点名战法则只用该策略；否则按当前市场 regime 选 1-3 个互补策略。
- 读取其 `instructions` 作为筛选标准——**你来应用标准，screen 工具只给原始素材**。

## Step 2 — 拉全市场素材
```bash
python scripts/astock/screen.py limit_up --n 20
python scripts/astock/screen.py sector_leaders --n 5
python scripts/astock/screen.py concept_leaders --n 5
python scripts/astock/screen.py hot --n 10
python scripts/astock/fetch_market.py indices
python scripts/astock/fetch_market.py breadth
python scripts/astock/fetch_market.py sectors --n 5
```
读 JSON 信封 `data`，先看 `ok`，失败的素材源透明跳过。

## Step 3 — 应用策略标准筛选 + 排序
按所选策略 `instructions` 给候选打分排序，剔除：概念蹭热点、乖离率过高、近期利空、流动性差。必要时对头部候选查新闻核实催化：
```bash
python scripts/astock/search_news.py search_stock_news --code 600519
```

## Step 4 — 输出排序候选清单
保存到 `reports/astock/<YYYY-MM-DD>/screen-<HHMM>.md`：

```markdown
# 全市场扫描候选 — <日期> <时间>
> 研究参考，非投资建议。A 股仅供学习与模拟推演。

- **市场环境**：regime + 一句话背景
- **使用策略**：命中的策略及理由
- **候选清单**（排序）：
  | 排名 | 代码 | 名称 | 入选理由 | 命中策略 | 关注买点 | 风险 |
- **数据来源与时间**
```

## Step 5 — 可选
- 推送：`python scripts/astock/push.py --file reports/astock/<日期>/screen-<HHMM>.md`
- 用户想深入某只 → 转 `astock-analyze`。
- 想纳入跟踪 → 提示可加入 `config/astock/watchlist.txt`（由用户确认，不擅自写）。

## 与 astock-premarket 的区别
- 相同：选股策略 + screen 素材 + 应用标准。
- 不同：本 skill **不合并自选、不做开盘前预案框架、可任意时点运行**；产出是排序候选，而非「今日关注清单 + 明日预案」。

## 护栏
- 永不接入真实券商、永不自动下单。
- 单一素材源失败不中断流程，透明降级。
- 报告必带免责声明。
