import apiClient from './index';
import { toCamelCase } from './utils';
import type { HarnessJob, HarnessPage } from '../types/harness';

// Web → Claude CLI harness 桥接 API 客户端。
export const harnessApi = {
  // 触发一次 harness 分析；返回作业（异步，需后续轮询 getJob）。
  run: async (page: HarnessPage, input?: string | null): Promise<HarnessJob> => {
    const response = await apiClient.post<Record<string, unknown>>('/api/v1/harness/run', {
      page,
      input: input ?? null,
    });
    return toCamelCase<HarnessJob>(response.data);
  },

  // 查询作业状态。
  getJob: async (jobId: string): Promise<HarnessJob> => {
    const response = await apiClient.get<Record<string, unknown>>(
      `/api/v1/harness/jobs/${encodeURIComponent(jobId)}`,
    );
    return toCamelCase<HarnessJob>(response.data);
  },

  // 最近作业列表。
  listJobs: async (): Promise<HarnessJob[]> => {
    const response = await apiClient.get<Record<string, unknown>[]>('/api/v1/harness/jobs');
    return (response.data ?? []).map((j) => toCamelCase<HarnessJob>(j));
  },
};
