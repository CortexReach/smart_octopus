---
name: astock-learn-strategy
description: Use when the user 想教 Claude 一套自己的交易策略 / 说「我教你一个战法」「把这篇文章整理成策略」「根据复盘优化策略」—— 通过访谈/文档/复盘三种模式产出合规的策略 YAML。
---

# astock-learn-strategy —— 教 Claude 自定义 A 股策略

你是大脑，负责把用户的交易经验**蒸馏成结构化策略 YAML**，写入 `config/astock/my_strategies/`，之后所有 astock skill 都能把它当作分析/选股框架使用。**仅限 A 股，研究参考、非投资建议。**

## 何时触发
- 用户说「我教你一个战法」「学一下我的策略」「把这篇文章/这段话整理成策略」「根据复盘结果优化某策略」。

## 三种模式

### ① 访谈式（用户脑子里有，但没写下来）
依次追问，问清再落笔：
- **买入逻辑**：什么信号/形态/事件触发买入？
- **卖出/止盈止损**：止损位怎么定？目标怎么算？
- **仓位管理**：单票/总仓位上限？加减仓节奏？
- **适用行情**：趋势上涨 / 下跌 / 震荡 / 高波动 / 题材热点（映射 `market_regimes`）。
- **选股条件**：板块/市值/量能/题材等硬性门槛。
- **失效条件**：什么情况下这套不灵、要规避？
问完总结复述，让用户确认，再生成 YAML。

### ② 文档式（用户给文本/URL）
- 用户贴文本：直接蒸馏。给 URL：用 WebFetch 取正文。
- 提炼出买卖逻辑、风控、仓位、适用行情、选股条件，去掉营销话术与无法执行的描述。
- 把模糊处列成「待确认项」回问用户，不要自行脑补成硬规则。

### ③ 复盘式（优化已有策略）
- 读已有策略：`strategies/<name>.yaml` 或 `config/astock/my_strategies/<name>.yaml`。
- 读校准证据：
  ```bash
  python scripts/astock/journal.py score --horizon 5
  python scripts/astock/journal.py list --n 50
  ```
- 结合命中率偏差 + 用户反馈，定位框架里哪条规则系统性失效，**最小化改动** `instructions`/`market_regimes`/评分调整，不要推倒重写。
- 说明改了什么、为什么、预期改善哪个置信度桶。

## 输出 YAML（必须匹配 schema）
写入 `config/astock/my_strategies/<name>.yaml`，`<name>` 用小写英文+下划线，与文件名一致。字段：

```yaml
name: my_breakout            # 唯一标识，与文件名一致
display_name: 我的突破战法
description: 一句话说明策略意图。
category: framework          # framework | pattern | reversal | trend
usage: both                  # analysis | selection | both
required_tools:              # 取本仓 astock 工具支持的能力名
  - analyze_trend
  - get_realtime_quote
  - search_stock_news
market_regimes: [trending_up, sector_hot]  # trending_up|trending_down|sideways|volatile|sector_hot
instructions: |
  **<策略名>**

  适用场景：...

  分析框架：
  1. 买入逻辑：...
  2. 风控/止损：...
  3. 仓位管理：...
  4. 失效/规避条件：...

  输出要求：明确触发条件与买卖点。

  评分调整建议：
  - 条件满足：sentiment_score +X
  - 信号转弱：sentiment_score -X
```

可选保留内置策略也有的 `aliases`、`core_rules`、`default_priority` 字段，保持与 `strategies/*.yaml` 风格一致。

## 写完必须校验
```bash
python -c "import yaml;yaml.safe_load(open('config/astock/my_strategies/<name>.yaml',encoding='utf-8'))"
```
报错则修正缩进/引号后重试，直到通过。

## 告知用户机制
- 该文件通过 `AGENT_SKILL_DIR`（指向 `my_strategies`）**自动加载**，无需注册。
- **同名覆盖**：自定义策略 `name` 与内置 `strategies/*.yaml` 同名时，自定义版本覆盖内置版本。
- 之后 `astock-analyze`/`astock-premarket`/`astock-screen`/`astock-review` 都能按 `usage`/`market_regimes` 自动命中并读取其 `instructions`。

## 护栏
- 只产出研究/模拟用途的分析框架，永不输出真实下单指令。
- 不擅自覆盖用户已有自定义策略——同名时先提示确认。
- 蒸馏时遇到无法执行的模糊规则，列为待确认项回问，不脑补。
