import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import PortfolioPage from '../PortfolioPage';

const { run } = vi.hoisted(() => ({ run: vi.fn() }));
vi.mock('../../api/harness', () => ({ harnessApi: { run, getJob: vi.fn() } }));
vi.mock('../../api/copilot', () => ({ copilotApi: { getReports: vi.fn() } }));

describe('PortfolioPage (harness review)', () => {
  beforeEach(() => run.mockReset());

  it('renders the review panel and triggers astock-review with no input', async () => {
    run.mockResolvedValueOnce({ id: 'j', page: 'review', status: 'succeeded', reportDate: null, reportName: null });
    render(<PortfolioPage />);
    expect(screen.getByText('持仓复盘')).toBeTruthy();
    expect(screen.queryByTestId('harness-input')).toBeNull();
    fireEvent.click(screen.getByTestId('harness-run'));
    await waitFor(() => expect(run).toHaveBeenCalledWith('review', null));
  });
});
