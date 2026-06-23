import type React from 'react';
import { HarnessAnalysisPanel } from '../components/harness/HarnessAnalysisPanel';

// 持仓：重接到 Claude CLI harness（astock-review 技能）做复盘 + 明日计划。
const PortfolioPage: React.FC = () => (
  <HarnessAnalysisPanel
    page="review"
    eyebrow="A股 HARNESS"
    title="持仓复盘"
    description="由本机 claude 大脑执行 astock-review 技能：对自选与持仓做完整复盘、更新模拟盘、校准历史预测，并给出明日计划。"
    inputMode="none"
    runLabel="复盘持仓 + 自选"
  />
);

export default PortfolioPage;
