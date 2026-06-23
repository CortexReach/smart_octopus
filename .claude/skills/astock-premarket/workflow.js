export const meta = {
  name: 'astock-premarket',
  description: '盘前选股：选股策略落地 → 候选复核 → 今日清单',
  phases: [
    { title: '选股', detail: '落地盘前催化等选股策略，扫描全市场生成候选' },
    { title: '复核', detail: '逐个候选独立复核趋势与资料，过滤伪信号' },
    { title: '裁决', detail: '综合保留候选，生成排序后的今日关注清单' }
  ]
};

// ---- JSON Schemas (plain JS object literals, valid JSON Schema) ----

const CANDIDATES_SCHEMA = {
  type: 'object',
  properties: {
    candidates: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          code: { type: 'string' },
          name: { type: 'string' },
          reason: { type: 'string' },
          catalyst: { type: 'string' },
          probability: { type: 'number' }
        },
        required: ['code', 'name', 'reason', 'catalyst', 'probability']
      }
    }
  },
  required: ['candidates']
};

const VET_SCHEMA = {
  type: 'object',
  properties: {
    code: { type: 'string' },
    keep: { type: 'boolean' },
    direction: { type: 'string' },
    confidence: { type: 'number' },
    plan: {
      type: 'object',
      properties: {
        buy: { type: 'string' },
        sell: { type: 'string' },
        stop: { type: 'string' }
      }
    }
  },
  required: ['code', 'keep', 'direction', 'confidence', 'plan']
};

const TODAY_SCHEMA = {
  type: 'object',
  properties: {
    list: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          rank: { type: 'number' },
          code: { type: 'string' },
          name: { type: 'string' },
          direction: { type: 'string' },
          confidence: { type: 'number' },
          reason: { type: 'string' },
          plan: { type: 'string' }
        },
        required: ['rank', 'code', 'name', 'direction', 'confidence', 'reason']
      }
    },
    note: { type: 'string' }
  },
  required: ['list', 'note']
};

// ---- Body ----

const date = (args && args.date) || '';

phase('选股');
log('落地选股策略，扫描候选' + (date ? '（日期：' + date + '）' : ''));
const candidates = await agent(
  `你是盘前选股员。${date ? '目标日期：' + date + '。' : ''}
先用 Read 读取 strategies/premarket_catalyst.yaml 的 instructions 作为选股框架；如有其它 usage 为 selection 或 both 的策略文件也一并参考。
再通过 Bash 在仓库根目录运行以下工具（均打印 JSON 信封）筛选当日候选：
- python scripts/astock/screen.py limit_up --n 20
- python scripts/astock/screen.py sector_leaders --n 5
- python scripts/astock/screen.py hot --n 10
- python scripts/astock/search_news.py search_stock_news --code <对感兴趣的候选逐个调用>
基于强事件/强催化，从筛选结果中给出候选列表，每项含 code/name/reason/catalyst/probability。
工具失败或无候选时如实说明，不要编造代码或名称。`,
  { label: 'select', phase: '选股', schema: CANDIDATES_SCHEMA }
);

phase('复核');
log('逐个复核 Top 候选');
const vetted = (await pipeline(
  (candidates.candidates || []).slice(0, 8),
  (c) =>
    agent(
      `复核候选 ${c.code} ${c.name}：通过 Bash 运行 python scripts/astock/fetch_stock.py analyze_trend --code ${c.code} 与 python scripts/astock/fetch_stock.py get_stock_info --code ${c.code}，
结合催化 ${c.reason}，判断是否值得今日关注，给方向/置信度/计划买卖点。
若趋势与催化背离或数据缺失，应保守判断 keep=false 并说明原因。`,
      { label: 'vet:' + c.code, phase: '复核', schema: VET_SCHEMA }
    )
)).filter(Boolean);

const kept = vetted.filter((v) => v && v.keep);

phase('裁决');
log('综合保留候选生成今日关注清单');
const todayList = await agent(
  `你是盘前裁决员。基于以下复核保留的候选，生成排序后的今日关注清单（按置信度与催化强度排序，rank 从 1 开始）：
保留候选：${JSON.stringify(kept)}
原始候选（供补充背景）：${JSON.stringify(candidates.candidates || [])}
要求：list 每项含 rank/code/name/direction/confidence/reason/plan；note 写明整体市场判断与风险提示。
若没有值得关注的候选，list 返回空数组并在 note 说明原因。`,
  { label: 'today-list', phase: '裁决', schema: TODAY_SCHEMA }
);

return todayList;
