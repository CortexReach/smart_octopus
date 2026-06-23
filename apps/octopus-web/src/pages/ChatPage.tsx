import type React from 'react';
import { HarnessAnalysisPanel } from '../components/harness/HarnessAnalysisPanel';

// 问股：自由提问，重接到 Claude CLI harness（对话式，挂载 astock 工具/技能）。
const ChatPage: React.FC = () => (
  <HarnessAnalysisPanel
    page="ask"
    eyebrow="A股 HARNESS"
    title="问股"
    description="向本机 claude 大脑自由提问（A 股研究）；它会按需调用 astock harness 工具检索行情与资料后作答。"
    inputMode="text"
    inputLabel="你的问题"
    inputPlaceholder="如：601975 招商南油现在估值贵吗？油运旺季逻辑还在吗？"
    runLabel="提问"
  />
);

export default ChatPage;
