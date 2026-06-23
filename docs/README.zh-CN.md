<div align="center">

<img src="../apps/octopus-web/public/octopus.svg" alt="Smart Octopus" width="92">

# 🐙 Smart Octopus · 聪明的章鱼

### 开源、可自托管的 AI 选股研究台 —— 本机 **Claude CLI 是大脑**，你的仓库是身体。

<em>八臂触达，洞察全市场 · Eight arms across every market</em>

[English](../README.md) · **简体中文**

[**🚀 快速开始**](#-快速开始) · [**🐙 为什么选它**](#-为什么选-smart-octopus) · [**📸 产品巡览**](#-产品巡览) · [**🧠 Claude Harness**](#-claude-harness)

<br>

<img src="assets/tour-analysis-dark.png" alt="Smart Octopus —— Claude 驱动的个股决策仪表盘" width="880">

</div>

---

> 🧠 **本机 `claude` CLI 就是分析引擎。** 输入代码，agent 跑多镜头技能、主动证伪自己的结论，并产出研究报告。**无需任何模型 API Key** —— 跑在你的 Claude 订阅上。
>
> ⚡ **自托管、隐私优先。** 数据不出本机。用你自己的 cron 调度 `astock-*` 节律，或在 headless / CI 环境退回旧版 GitHub Actions 管线。

## 这是什么？

Smart Octopus 是一个**跑在你自己仓库里的股票研究台** —— 没有 SaaS、没有按人头收费、数据不出本机。
它抓取多市场行情与新闻，把硬核推理交给 LLM agent，再产出结构化的**决策仪表盘**
（评分、趋势、买卖点、风险、催化、行动清单），推送到企业微信、飞书、Telegram、Discord、Slack 或邮件。

它和那些「让 ChatGPT 读一只票」的脚本不一样的地方：

- 🧠 **Claude CLI 是大脑。** Web 把本机 `claude` CLI 当成真正的 agent harness 来驱动 ——
  [技能](../.claude/skills/)、策略 YAML、确定性工具就是触手。输入代码，agent 跑多镜头
  `astock-analyze` 技能并产出报告。
- ⚡ **无需模型 Key、自托管。** Web 工作台与 `astock-*` 定时节律跑在本机 **Claude CLI** 上 —— 没有按次 API 账单、数据留本机。旧版 LLM 服务商管线（GitHub Actions / Docker / CI）保留给没有交互式 `claude` 登录的 headless 环境。
- 🌏 **五个市场、六个渠道。** A 股、港股、美股，外加日韩 —— 行情、K 线、技术面、资金流、筹码、新闻、基本面，
  开箱即用推送到六个渠道。
- 🔍 **InkSift 墨筛 选股引擎。** 内置的催化 / 量价选股引擎扫描全市场生成候选，再由 agent 对头部标的补充行情、基本面与新闻。

## 🚀 快速开始

默认大脑是本机 **Claude CLI** —— 安装 [Claude Code](https://claude.com/claude-code) 并 `claude` 登录一次即可，**无需任何模型 API Key**。

### 方式 1 —— 本地 Claude 工作台（推荐 · 无需模型 Key）

```bash
# 前置：安装 Claude CLI（Claude Code），运行 `claude` 登录。
git clone https://github.com/CortexReach/smart_octopus.git && cd smart_octopus
pip install -r requirements.txt
cp .env.example .env             # 只配数据源 key —— 无需模型 key

python main.py --serve-only      # 打开 http://127.0.0.1:8000，输入代码即可
```

**首页 / 问股 / 持仓 / AI 建议** 四个页面通过 `astock-*` 技能把本机 `claude` 当大脑 —— 手动分析、
任务进度、历史、Markdown 报告、回测、模拟盘、策略编辑器、明暗主题。这里唯一可选的 key 是
`TICKFLOW_API_KEY`（A 股指数与市场宽度数据）。详情 → [Harness 指南](astock-harness.md) ·
[A 股用法](astock-usage.md)。

### 方式 2 —— Claude 定时节律（你自己的 cron / launchd）

```bash
scripts/astock/run_routine.sh premarket   # 或：intraday | review | screen | analyze
```

先做交易日门控，再以 `claude -p` headless 跑对应 `astock-*` 技能，日志落 `reports/astock/_cron/`。
把它挂到已登录 `claude` 的机器的 `cron` / `launchd` 上 —— 这是 Claude 原生的「每日调度」替代方案。

### 方式 3 —— 旧版 LLM 服务商管线（headless / CI · GitHub Actions）

在**没有交互式 `claude` 登录**的环境（GitHub Actions、Docker、纯 CI），原来的服务商每日管线仍然可用。
它用一个**模型 API Key** + 一个推送渠道，替代 Claude CLI：

```bash
python main.py --stocks 600519,hk00700,AAPL   # 服务商管线，需要 .env 里配模型 key
```

Fork → 加 Secrets（一个模型 key，如 `GEMINI_API_KEY` / `AIHUBMIX_KEY` / 任意兼容 `OPENAI_API_KEY`
的服务，一个推送渠道，以及 `STOCK_LIST`）→ 启用 **Actions**。每个**交易日 18:00（北京时间）**运行
（`cron: 0 10 * * 1-5`）。所有模型 / 服务商与渠道 key 都在 [`.env.example`](../.env.example) 里就地注释说明。

## 🐙 为什么选 Smart Octopus

|                                       | 🐙 Smart Octopus | 闭源 AI 选股 SaaS | 普通「LLM 读票」脚本 |
| ------------------------------------- | :--------------: | :---------------: | :------------------: |
| 开源（MIT）                           |        ✅         |        ❌         |       通常 ✅        |
| 自托管，数据留在本机                  |        ✅         |        ❌         |         ✅          |
| GitHub Actions 零成本                 |        ✅         |        ❌         |         ❌          |
| 本机 **Claude-CLI agent harness**     |        ✅         |        ❌         |         ❌          |
| 无需模型 API Key（Claude 订阅）       |        ✅         |        ❌         |         ❌          |
| 五个市场（A / 港 / 美 / 日 / 韩）     |        ✅         |       部分        |        部分         |
| 内置六个推送渠道                      |        ✅         |       部分        |         ❌          |
| 内置全市场选股引擎                    |    ✅ InkSift     |       部分        |         ❌          |
| 可编辑策略 YAML（16 个内置）          |        ✅         |        ❌         |         ❌          |
| Web **+** 桌面工作台                  |        ✅         |       不定        |         ❌          |

## 📸 产品巡览

<div align="center">
<img src="assets/tour-screening-dark.png" alt="InkSift 选股引擎" width="880">
</div>

<table>
  <tr>
    <td width="50%"><img src="assets/tour-home-dark.png" alt="本机 Claude harness 个股分析"><br><sub><b>首页 · Claude harness</b> —— 输入代码，本机 <code>claude</code> 大脑跑多镜头分析。</sub></td>
    <td width="50%"><img src="assets/tour-screening-dark.png" alt="InkSift 选股引擎"><br><sub><b>InkSift 墨筛 · 选股</b> —— 催化 / 量价策略扫描全市场。</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/tour-strategies-dark.png" alt="可编辑策略 YAML"><br><sub><b>策略</b> —— 16 个可编辑、声明式策略，agent 直接读取（内置 + 自定义 YAML）。</sub></td>
    <td width="50%"><img src="assets/tour-copilot-dark.png" alt="副驾模拟盘与校准"><br><sub><b>副驾</b> —— 模拟盘、浮动盈亏、历史预测校准。</sub></td>
  </tr>
</table>

<details>
<summary>🌗 也有「宣纸」浅色主题</summary>
<br>
<img src="assets/tour-screening-light.png" alt="Smart Octopus 浅色主题" width="880">
</details>

## 🧠 Claude Harness

Smart Octopus 把本机 **Claude CLI 当成分析引擎**，把仓库当成它的 harness：

- **技能**（`.claude/skills/astock-*`）—— 盘前自选、个股深度、盘中盯盘、盘后复盘、全市场选股、策略学习。
- **策略 YAML**（`strategies/*.yaml`）—— 16 个声明式、可编辑策略（均线、缠论、波浪、趋势、情绪周期、
  事件驱动、成长、预期重估、热点题材……），agent 在分析时读取。
- **工具**（`scripts/astock/*`）—— 行情、市场宽度、新闻、模拟交易、记录、推送，每个都是确定性的
  JSON 进 / JSON 出命令，由 agent 调用。

Web 页面（首页 / 问股 / 选股 / 副驾）只是这套 harness 之上的轻前端，所以 CLI、API、Web 与定时 agent
背后**是同一个大脑**。详情 → [Claude Harness 指南](astock-harness.md)。

## 🌏 市场与渠道

| | 覆盖 |
| --- | --- |
| **市场** | 🇨🇳 A 股 · 🇭🇰 港股 · 🇺🇸 美股 · 🇯🇵 日本 · 🇰🇷 韩国 |
| **数据** | 行情 · K 线 · 技术面 · 资金流 · 筹码分布 · 基本面 · 新闻 |
| **数据源** | TickFlow · AkShare · Tushare · 腾讯 · efinance · Baostock · Yahoo Finance —— 优先级 + 优雅降级、字段标准化 |
| **推送** | 企业微信 · 飞书 · Telegram · Discord · Slack · 邮件（+ PushPlus / Server酱） |

单一数据源失败会优雅降级，而不会拖垮整个分析。

## 🏗️ 架构

```
            ┌──────────────────────────────────────────────────────┐
 行情   ──▶│  数据源  TickFlow · AkShare · Tushare · YF …          │
 新闻   ──▶│  （优先级 + 优雅降级、字段标准化）                    │
            └───────────────────────────┬──────────────────────────┘
                                        ▼
            ┌──────────────────────────────────────────────────────┐
 InkSift ──▶│        Claude CLI harness  （技能 · 策略）            │──▶ 决策仪表盘
 选股      │   多镜头分析 · 风险闸门 · 行动清单                    │
            └───────────────────────────┬──────────────────────────┘
                                        ▼
   Web · 桌面 · API  ◀───────────────────┴───────────▶  企业微信 · 飞书 · Telegram · Discord · Slack · 邮件
```

## 🗺️ 现状

今天已经在跑的：

- ✅ Claude-CLI harness 是**默认大脑** —— Web 工作台 + `astock-*` 定时节律，无需模型 key
- ✅ 五个市场 · 七个数据源，带优先级降级
- ✅ 六个推送渠道（企业微信 / 飞书 / Telegram / Discord / Slack / 邮件）
- ✅ Web + Electron 桌面工作台（分析、回测、模拟盘、告警、配置）
- ✅ 旧版 LLM 服务商管线保留给 headless / CI（GitHub Actions 零成本每日流程）
- 🧪 **InkSift 墨筛** 全市场选股 —— 实验中，持续打磨
- 🔭 探索中：更精细的日韩校准、更广的催化分类

## 🤝 参与贡献

欢迎 Issue 与 PR。保持改动聚焦、可验证、并与现有契约一致；若改动涉及报告格式或 Web UI，请在 PR 描述里附
前后对比截图。协作规则见 [`AGENTS.md`](../AGENTS.md)，版本变更见[更新日志](CHANGELOG.md)。

## ⭐ 给个 Star

如果 Smart Octopus 帮你省下了一下午接数据源、调 prompt 的功夫，**点个 Star** ——
这是项目持续前进、也是更多人发现它的信号。

[![Star History Chart](https://api.star-history.com/svg?repos=CortexReach/smart_octopus&type=Date)](https://star-history.com/#CortexReach/smart_octopus&Date)

## 📄 许可

[MIT License](../LICENSE) © 2026 chenjiyong。在衍生作品中保留对本仓库的署名将不胜感激。

## ⚠️ 免责声明

仅供学习研究使用。**本项目不构成任何投资建议。** 市场有风险，作者不对使用本项目产生的任何损失负责。

<div align="center">
<br>
<sub>咨询或合作 · <a href="mailto:cjy416940585@gmail.com">cjy416940585@gmail.com</a> · <a href="https://github.com/CortexReach/smart_octopus/issues">Issues</a></sub>
</div>
