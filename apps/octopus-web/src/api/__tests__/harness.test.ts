import { beforeEach, describe, expect, it, vi } from 'vitest';
import { harnessApi } from '../harness';

const { get, post } = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
}));

vi.mock('../index', () => ({
  default: { get, post },
}));

describe('harnessApi', () => {
  beforeEach(() => {
    get.mockReset();
    post.mockReset();
  });

  it('posts page/input and camelCases the job response', async () => {
    post.mockResolvedValueOnce({
      data: {
        id: 'abc',
        page: 'analyze',
        input: '600519',
        status: 'pending',
        created_at: '2026-06-22T09:00:00+08:00',
        report_date: null,
        report_name: null,
        error: null,
      },
    });
    const job = await harnessApi.run('analyze', '600519');
    expect(post).toHaveBeenCalledWith('/api/v1/harness/run', { page: 'analyze', input: '600519' });
    expect(job.id).toBe('abc');
    expect(job.createdAt).toBe('2026-06-22T09:00:00+08:00');
    expect(job.reportName).toBeNull();
  });

  it('sends null input when omitted', async () => {
    post.mockResolvedValueOnce({ data: { id: 'x', page: 'screen', status: 'pending' } });
    await harnessApi.run('screen');
    expect(post).toHaveBeenCalledWith('/api/v1/harness/run', { page: 'screen', input: null });
  });

  it('fetches a job by id and camelCases report fields', async () => {
    get.mockResolvedValueOnce({
      data: { id: 'j1', page: 'analyze', status: 'succeeded', report_date: '2026-06-22', report_name: 'analyze_600519.md' },
    });
    const job = await harnessApi.getJob('j1');
    expect(get).toHaveBeenCalledWith('/api/v1/harness/jobs/j1');
    expect(job.status).toBe('succeeded');
    expect(job.reportDate).toBe('2026-06-22');
    expect(job.reportName).toBe('analyze_600519.md');
  });
});
