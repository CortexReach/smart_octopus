// Web → Claude CLI harness 桥接类型。

export type HarnessPage = 'analyze' | 'ask' | 'review' | 'screen';

export type HarnessJobStatus = 'pending' | 'running' | 'succeeded' | 'failed';

export interface HarnessJob {
  id: string;
  page: HarnessPage;
  input: string | null;
  status: HarnessJobStatus;
  createdAt: string | null;
  startedAt: string | null;
  finishedAt: string | null;
  reportDate: string | null;
  reportName: string | null;
  resultText: string | null;
  error: string | null;
  logTail: string | null;
}
