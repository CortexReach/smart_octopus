import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { HarnessAnalysisPanel } from '../HarnessAnalysisPanel';

const { run, getJob, getReports } = vi.hoisted(() => ({
  run: vi.fn(),
  getJob: vi.fn(),
  getReports: vi.fn(),
}));

vi.mock('../../../api/harness', () => ({
  harnessApi: { run, getJob },
}));
vi.mock('../../../api/copilot', () => ({
  copilotApi: { getReports },
}));

const baseProps = {
  page: 'analyze' as const,
  eyebrow: 'A股 HARNESS',
  title: '个股分析',
  description: 'desc',
  inputMode: 'code' as const,
  inputLabel: 'A 股代码',
  inputPlaceholder: '如 600519',
  runLabel: '分析',
};

describe('HarnessAnalysisPanel', () => {
  beforeEach(() => {
    run.mockReset();
    getJob.mockReset();
    getReports.mockReset();
  });

  it('renders title and disables run until input given', () => {
    render(<HarnessAnalysisPanel {...baseProps} />);
    expect(screen.getByText('个股分析')).toBeTruthy();
    const btn = screen.getByTestId('harness-run') as HTMLButtonElement;
    expect(btn.disabled).toBe(true);
  });

  it('runs the mapped page skill and renders the produced report markdown', async () => {
    run.mockResolvedValueOnce({
      id: 'j1',
      page: 'analyze',
      status: 'succeeded',
      reportDate: '2026-06-22',
      reportName: 'analyze_600519.md',
    });
    getReports.mockResolvedValueOnce({
      date: '2026-06-22',
      reports: [{ name: 'analyze_600519.md', content: '# 招商南油\n现价 4.51' }],
    });

    render(<HarnessAnalysisPanel {...baseProps} />);
    fireEvent.change(screen.getByTestId('harness-input'), { target: { value: '600519' } });
    fireEvent.click(screen.getByTestId('harness-run'));

    await waitFor(() => expect(run).toHaveBeenCalledWith('analyze', '600519'));
    await waitFor(() => expect(screen.getByText('招商南油')).toBeTruthy());
  });

  it('shows an error when the job fails', async () => {
    run.mockResolvedValueOnce({ id: 'j2', page: 'analyze', status: 'failed', error: 'exit_1: boom' });
    render(<HarnessAnalysisPanel {...baseProps} />);
    fireEvent.change(screen.getByTestId('harness-input'), { target: { value: '600519' } });
    fireEvent.click(screen.getByTestId('harness-run'));
    await waitFor(() => expect(screen.getByTestId('harness-error')).toBeTruthy());
    expect(screen.getByText(/boom/)).toBeTruthy();
  });

  it('no-input pages trigger immediately on run', async () => {
    run.mockResolvedValueOnce({ id: 'j3', page: 'screen', status: 'succeeded', reportDate: null, reportName: null });
    render(
      <HarnessAnalysisPanel
        page="screen"
        eyebrow="A股 HARNESS"
        title="AI 选股建议"
        description="d"
        inputMode="none"
        runLabel="扫描"
      />,
    );
    expect(screen.queryByTestId('harness-input')).toBeNull();
    fireEvent.click(screen.getByTestId('harness-run'));
    await waitFor(() => expect(run).toHaveBeenCalledWith('screen', null));
  });
});
