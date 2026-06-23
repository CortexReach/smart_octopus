import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import DecisionSignalsPage from '../DecisionSignalsPage';

const { run } = vi.hoisted(() => ({ run: vi.fn() }));
vi.mock('../../api/harness', () => ({ harnessApi: { run, getJob: vi.fn() } }));
vi.mock('../../api/copilot', () => ({ copilotApi: { getReports: vi.fn() } }));

describe('DecisionSignalsPage (harness screen)', () => {
  beforeEach(() => run.mockReset());

  it('renders the screen panel and triggers astock-screen with no input', async () => {
    run.mockResolvedValueOnce({ id: 'j', page: 'screen', status: 'succeeded', reportDate: null, reportName: null });
    render(<DecisionSignalsPage />);
    expect(screen.getByText('AI 选股建议')).toBeTruthy();
    expect(screen.queryByTestId('harness-input')).toBeNull();
    fireEvent.click(screen.getByTestId('harness-run'));
    await waitFor(() => expect(run).toHaveBeenCalledWith('screen', null));
  });
});
