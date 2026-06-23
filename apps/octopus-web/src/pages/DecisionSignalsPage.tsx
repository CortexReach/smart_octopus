import type React from 'react';
import { HarnessAnalysisPanel } from '../components/harness/HarnessAnalysisPanel';

// AI 建议：重接到 Claude CLI harness（astock-screen 技能）做全市场选股。
const DecisionSignalsPage: React.FC = () => (
  <HarnessAnalysisPanel
    page="screen"
    eyebrow="A股 HARNESS"
    title="AI 选股建议"
    description="由本机 claude 大脑执行 astock-screen 技能：全市场扫描，套用选股策略输出带理由的排序候选清单（仅研究参考）。"
    inputMode="none"
    runLabel="全市场扫描选股"
  />
);

export default DecisionSignalsPage;
