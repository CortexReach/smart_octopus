import type React from 'react';
import { HarnessAnalysisPanel } from '../components/harness/HarnessAnalysisPanel';

// 首页：个股深度分析，重接到 Claude CLI harness（astock-analyze 技能）。
const HomePage: React.FC = () => (
  <HarnessAnalysisPanel
    page="analyze"
    eyebrow="A股 HARNESS"
    title="个股分析"
    description="输入 A 股代码，由本机 claude 大脑执行 astock-analyze 技能，做多镜头深度分析并产出研究报告。"
    inputMode="code"
    inputLabel="A 股代码"
    inputPlaceholder="如 600519 / 000001 / 300750"
    runLabel="分析"
  />
);

export default HomePage;
