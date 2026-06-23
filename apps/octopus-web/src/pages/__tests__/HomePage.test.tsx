import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import HomePage from '../HomePage';

const { run } = vi.hoisted(() => ({ run: vi.fn() }));
vi.mock('../../api/harness', () => ({ harnessApi: { run, getJob: vi.fn() } }));
vi.mock('../../api/copilot', () => ({ copilotApi: { getReports: vi.fn() } }));

describe('HomePage (harness analyze)', () => {
  beforeEach(() => run.mockReset());

  it('renders the analyze panel and triggers astock-analyze for an A-share code', async () => {
    run.mockResolvedValueOnce({ id: 'j', page: 'analyze', status: 'succeeded', reportDate: null, reportName: null });
    render(<HomePage />);
    expect(screen.getByText('个股分析')).toBeTruthy();
    fireEvent.change(screen.getByTestId('harness-input'), { target: { value: '600519' } });
    fireEvent.click(screen.getByTestId('harness-run'));
    await waitFor(() => expect(run).toHaveBeenCalledWith('analyze', '600519'));
  });
});
