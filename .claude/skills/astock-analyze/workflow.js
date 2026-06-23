export const meta = {
  name: 'astock-analyze',
  description: '多策略镜头并行 + 对抗校验 + 裁决，输出客观个股决策',
  phases: [
    { title: '取数', detail: '抓取日线/趋势/资料/大盘环境/新闻，构建数据底座' },
    { title: '多镜头', detail: '缠论/均线/量能/情绪多策略并行独立分析' },
    { title: '校验', detail: '多名对抗校验员存疑复核，检测过度解读与一票否决' },
    { title: '裁决', detail: '综合镜头与校验结论，输出客观个股决策面板' }
  ]
};

// ---- JSON Schemas (plain JS object literals, valid JSON Schema) ----

const BUNDLE_SCHEMA = {
  type: 'object',
  properties: {
    daily_summary: { type: 'string' },
    trend: { type: 'string' },
    info: { type: 'string' },
    market_env: { type: 'string' },
    news: { type: 'string' }
  },
  required: ['daily_summary', 'trend', 'info', 'market_env', 'news']
};

const LENS_SCHEMA = {
  type: 'object',
  properties: {
    direction: { type: 'string' },
    score: { type: 'number' },
    levels: {
      type: 'object',
      properties: {
        buy: { type: 'string' },
        sell: { type: 'string' }
      }
    },
    confidence: { type: 'number' },
    evidence: {
      type: 'array',
      items: { type: 'string' }
    }
  },
  required: ['direction', 'score', 'levels', 'confidence', 'evidence']
};

const VERDICT_SCHEMA = {
  type: 'object',
  properties: {
    refuted: { type: 'boolean' },
    reason: { type: 'string' },
    confidence_adjust: { type: 'number' }
  },
  required: ['refuted', 'reason', 'confidence_adjust']
};

const DECISION_SCHEMA = {
  type: 'object',
  properties: {
    conclusion: { type: 'string' },
    score: { type: 'number' },
    position_advice: { type: 'string' },
    buy_levels: { type: 'array', items: { type: 'string' } },
    stop_loss: { type: 'string' },
    take_profit: { type: 'string' },
    risks: { type: 'array', items: { type: 'string' } },
    catalysts: { type: 'array', items: { type: 'string' } },
    confidence: { type: 'number' }
  },
  required: ['conclusion', 'score', 'position_advice', 'buy_levels', 'stop_loss', 'take_profit', 'risks', 'catalysts', 'confidence']
};

const LENSES = [
  { key: 'chan', file: 'strategies/chan_theory.yaml' },
  { key: 'ma', file: 'strategies/ma_golden_cross.yaml' },
  { key: 'volume', file: 'strategies/volume_breakout.yaml' },
  { key: 'emotion', file: 'strategies/emotion_cycle.yaml' }
];

// ---- Body ----

const code = (args && args.code) || '';

phase('取数');
log('抓取个股与大盘数据' + (code ? '：' + code : '（未指定代码）'));
const bundle = await agent(
  `你是数据采集员。目标个股代码：${code || '（未提供，请在 daily_summary 中说明缺代码并尽量给出大盘环境）'}。
请通过 Bash 在仓库根目录依次运行以下工具，每个命令都会打印 JSON 信封：
- python scripts/astock/fetch_stock.py get_daily_history --code ${code} --days 60
- python scripts/astock/fetch_stock.py analyze_trend --code ${code}
- python scripts/astock/fetch_stock.py get_stock_info --code ${code}
- python scripts/astock/fetch_market.py indices --n 5
- python scripts/astock/fetch_market.py breadth --n 5
- python scripts/astock/fetch_market.py sectors --n 5
- python scripts/astock/search_news.py search_stock_news --code ${code}
将结果整理为结构化 JSON：daily_summary（近60日走势与关键价位概要）、trend（趋势分析）、info（个股资料）、market_env（指数/广度/板块组成的大盘环境）、news（相关新闻要点）。
任一工具失败或无代码时，在对应字段如实写明缺失原因，不要编造数据。`,
  { label: 'gather', phase: '取数', schema: BUNDLE_SCHEMA }
);

phase('多镜头');
log('并行运行 ' + LENSES.length + ' 个策略镜头');
const lensResults = (await parallel(
  LENSES.map((L) => () =>
    agent(
      `你是${L.key}策略分析师。先用 Read 读取 ${L.file} 的 instructions 作为分析框架，再基于这份数据：${JSON.stringify(bundle)}。
给出方向/评分/买卖点/置信度/依据，标注[看图]或[数据]来源，缺数据如实说明，不要超出数据范围过度解读。`,
      { label: 'lens:' + L.key, phase: '多镜头', schema: LENS_SCHEMA }
    )
  )
)).filter(Boolean);

phase('校验');
log('启动对抗校验员复核镜头结论');
const skepticResults = (await parallel(
  [1, 2, 3].map((i) => () =>
    agent(
      `你是第${i}位对抗校验员，默认存疑。审视这些镜头结论是否过度解读数据、是否触发利空一票否决、分歧点在哪。
请独立判断（不同校验员可有不同侧重）。结论:${JSON.stringify(lensResults)}`,
      { label: 'skeptic:' + i, phase: '校验', schema: VERDICT_SCHEMA }
    )
  )
)).filter(Boolean);

phase('裁决');
log('综合镜头与校验结论生成决策面板');
const finalDecision = await agent(
  `你是首席裁决员。综合以下三部分给出客观的个股决策面板：
数据底座：${JSON.stringify(bundle)}
多镜头结论：${JSON.stringify(lensResults)}
对抗校验结论：${JSON.stringify(skepticResults)}
要求：若校验员触发利空一票否决（refuted=true 且理由充分），结论需相应保守；综合各镜头评分与置信度并参考 confidence_adjust 调整最终置信度。
输出结论、综合评分、仓位建议、买入价位、止损、止盈、风险点、催化剂、最终置信度。`,
  { label: 'adjudicate', phase: '裁决', schema: DECISION_SCHEMA }
);

return finalDecision;
