import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { UiLanguageProvider } from '../../contexts/UiLanguageContext';
import TokenUsagePage from '../TokenUsagePage';

const { get } = vi.hoisted(() => ({
  get: vi.fn(),
}));

vi.mock('../../api/index', () => ({
  default: { get },
}));

// harness 作业列表（后端 snake_case，经 toCamelCase 转换）。
const jobsResponse = [
  {
    id: 'job-1',
    page: 'analyze',
    input: '600519',
    status: 'succeeded',
    created_at: '2026-06-22T09:30:00+08:00',
    started_at: '2026-06-22T09:30:01+08:00',
    finished_at: '2026-06-22T09:31:33+08:00',
    report_date: '2026-06-22',
    report_name: 'analyze_600519.md',
    result_text: null,
    error: null,
    log_tail: null,
  },
  {
    id: 'job-2',
    page: 'screen',
    input: null,
    status: 'failed',
    created_at: '2026-06-22T08:00:00+08:00',
    started_at: '2026-06-22T08:00:01+08:00',
    finished_at: '2026-06-22T08:00:20+08:00',
    report_date: null,
    report_name: null,
    result_text: null,
    error: '分析失败',
    log_tail: null,
  },
];

function renderPage() {
  return render(
    <UiLanguageProvider>
      <TokenUsagePage />
    </UiLanguageProvider>
  );
}

beforeEach(() => {
  window.localStorage.clear();
  window.localStorage.setItem('octopus.uiLanguage', 'zh');
  vi.clearAllMocks();
  get.mockResolvedValue({ data: jobsResponse });
});

describe('TokenUsagePage (harness 运行记录)', () => {
  it('从 /harness/jobs 渲染运行记录、技能分布与状态', async () => {
    renderPage();

    expect(await screen.findByRole('heading', { name: 'harness 活动' })).toBeInTheDocument();
    // 技能标签：analyze → 个股分析（表格 + 按技能分布各一处）。
    expect((await screen.findAllByText('个股分析')).length).toBeGreaterThanOrEqual(1);
    // 「成功」「失败」既是统计卡标签，也是状态徽章，故用 getAllByText。
    expect(screen.getAllByText('成功').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('失败').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('600519')).toBeInTheDocument();
    expect(screen.getByText('analyze_600519.md')).toBeInTheDocument();
    expect(get).toHaveBeenCalledWith('/api/v1/harness/jobs');
  });

  it('无作业时展示空状态', async () => {
    get.mockResolvedValue({ data: [] });
    renderPage();

    expect(await screen.findByText('暂无运行记录')).toBeInTheDocument();
  });

  it('点击刷新会重新拉取作业列表', async () => {
    renderPage();

    // 等首批数据落地（刷新按钮在初始加载期间会临时 disabled）。
    await screen.findAllByText('个股分析');
    expect(get).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole('button', { name: '刷新' }));

    await waitFor(() => {
      expect(get).toHaveBeenCalledTimes(2);
    });
    expect(get).toHaveBeenLastCalledWith('/api/v1/harness/jobs');
  });
});
