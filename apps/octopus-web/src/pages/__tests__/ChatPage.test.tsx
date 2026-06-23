import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ChatPage from '../ChatPage';

const { run } = vi.hoisted(() => ({ run: vi.fn() }));
vi.mock('../../api/harness', () => ({ harnessApi: { run, getJob: vi.fn() } }));
vi.mock('../../api/copilot', () => ({ copilotApi: { getReports: vi.fn() } }));

describe('ChatPage (harness ask)', () => {
  beforeEach(() => run.mockReset());

  it('renders the ask panel and forwards a free-form question', async () => {
    run.mockResolvedValueOnce({ id: 'j', page: 'ask', status: 'succeeded', reportDate: null, reportName: null });
    render(<ChatPage />);
    expect(screen.getByText('问股')).toBeTruthy();
    fireEvent.change(screen.getByTestId('harness-input'), { target: { value: '茅台贵吗' } });
    fireEvent.click(screen.getByTestId('harness-run'));
    await waitFor(() => expect(run).toHaveBeenCalledWith('ask', '茅台贵吗'));
  });
});
