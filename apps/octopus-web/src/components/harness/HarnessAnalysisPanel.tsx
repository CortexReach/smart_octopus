import { useCallback, useEffect, useRef, useState } from 'react';
import { harnessApi } from '../../api/harness';
import { copilotApi } from '../../api/copilot';
import { getParsedApiError } from '../../api/error';
import { ReportMarkdownBody } from '../report/ReportMarkdownBody';
import { OctopusMascot } from '../brand/OctopusMascot';
import type { HarnessJob, HarnessPage } from '../../types/harness';

export interface HarnessAnalysisPanelProps {
  page: HarnessPage;
  eyebrow: string;
  title: string;
  description: string;
  /** code: A 股代码输入；text: 自由文本；none: 无输入直接触发 */
  inputMode: 'code' | 'text' | 'none';
  inputLabel?: string;
  inputPlaceholder?: string;
  runLabel: string;
}

const POLL_INTERVAL_MS = 2000;

const isTerminal = (status: string) => status === 'succeeded' || status === 'failed';

/**
 * 通用 harness 分析面板：输入 → 触发 claude CLI harness 技能 → 轮询作业 →
 * 渲染产出报告的 markdown。四个页面（首页/问股/持仓/AI建议）共用本组件，
 * 仅以 props 区分页面与技能。
 */
export function HarnessAnalysisPanel({
  page,
  eyebrow,
  title,
  description,
  inputMode,
  inputLabel,
  inputPlaceholder,
  runLabel,
}: HarnessAnalysisPanelProps) {
  const [input, setInput] = useState('');
  const [job, setJob] = useState<HarnessJob | null>(null);
  const [report, setReport] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const cancelledRef = useRef(false);

  useEffect(() => {
    cancelledRef.current = false;
    return () => {
      cancelledRef.current = true;
    };
  }, []);

  const loadReport = useCallback(async (finished: HarnessJob) => {
    if (!finished.reportDate || !finished.reportName) {
      setReport(null);
      return;
    }
    try {
      const result = await copilotApi.getReports(finished.reportDate);
      const match = result.reports.find((r) => r.name === finished.reportName);
      if (!cancelledRef.current) {
        setReport(match ? match.content : null);
      }
    } catch {
      if (!cancelledRef.current) setReport(null);
    }
  }, []);

  const handleRun = useCallback(async () => {
    if (busy) return;
    if (inputMode !== 'none' && !input.trim()) return;
    setBusy(true);
    setError(null);
    setReport(null);
    setJob(null);
    try {
      const started = await harnessApi.run(page, inputMode === 'none' ? null : input.trim());
      if (cancelledRef.current) return;
      setJob(started);

      // 轮询作业直到终态（扁平 async 循环，避免递归 setTimeout）。
      let current = started;
      while (!cancelledRef.current && !isTerminal(current.status)) {
        await new Promise((resolve) => window.setTimeout(resolve, POLL_INTERVAL_MS));
        if (cancelledRef.current) return;
        current = await harnessApi.getJob(started.id);
        setJob(current);
      }
      if (cancelledRef.current) return;
      setBusy(false);
      if (current.status === 'succeeded') {
        if (current.resultText) {
          // 对话式页面：claude 的答案直接来自作业结果文本。
          setReport(current.resultText);
        } else {
          await loadReport(current);
        }
      } else if (current.status === 'failed') {
        setError(current.error || '分析失败');
      }
    } catch (err) {
      if (cancelledRef.current) return;
      setBusy(false);
      setError(getParsedApiError(err).message);
    }
  }, [busy, input, inputMode, page, loadReport]);

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') handleRun();
  };

  const statusLabel = (() => {
    if (busy && (!job || job.status === 'pending')) return '已提交，等待 claude 启动…';
    if (job?.status === 'running') return 'claude 正在分析（多镜头工作流，可能需要数分钟）…';
    return null;
  })();

  // 空闲态：尚未触发任何作业，用章鱼吉祥物 + 引导文案填充，避免大片空白。
  const idle = !busy && !job && !report && !error;
  const idleHint =
    inputMode === 'none'
      ? `点击「${runLabel}」即可开始`
      : `在上方输入后点击「${runLabel}」开始`;

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-border/60 bg-card/40 p-6">
        <p className="text-xs font-semibold tracking-[0.2em] text-secondary-text">{eyebrow}</p>
        <h1 className="mt-1 font-display text-3xl font-bold text-foreground">{title}</h1>
        <p className="mt-2 text-sm text-secondary-text">{description}</p>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          {inputMode !== 'none' && (
            <label className="flex flex-1 min-w-[240px] flex-col gap-1">
              {inputLabel && <span className="text-xs text-secondary-text">{inputLabel}</span>}
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={onKeyDown}
                placeholder={inputPlaceholder}
                disabled={busy}
                className="rounded-lg border border-border/60 bg-background/60 px-3 py-2 text-sm text-foreground outline-none focus:border-primary disabled:opacity-60"
                data-testid="harness-input"
              />
            </label>
          )}
          <button
            type="button"
            onClick={handleRun}
            disabled={busy || (inputMode !== 'none' && !input.trim())}
            className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground transition disabled:cursor-not-allowed disabled:opacity-50"
            data-testid="harness-run"
          >
            {busy ? '分析中…' : runLabel}
          </button>
        </div>
        <p className="mt-3 text-xs text-secondary-text">
          由本机 claude CLI（A 股 harness 大脑）驱动 · 仅供研究学习，不构成投资建议。
        </p>
      </section>

      {idle && (
        <section
          className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-border/40 bg-card/20 px-6 py-16 text-center"
          data-testid="harness-idle"
        >
          <OctopusMascot className="h-28 w-28 opacity-90 drop-shadow-[0_16px_34px_hsl(var(--primary)/0.18)]" />
          <p className="mt-5 font-display text-lg font-semibold text-foreground">准备就绪</p>
          <p className="mt-1.5 max-w-sm text-sm text-secondary-text">{idleHint}</p>
        </section>
      )}

      {statusLabel && (
        <section className="rounded-2xl border border-border/60 bg-card/40 p-6" data-testid="harness-status">
          <div className="flex items-center gap-3 text-sm text-secondary-text">
            <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-primary" />
            {statusLabel}
          </div>
        </section>
      )}

      {error && (
        <section className="rounded-2xl border border-red-500/40 bg-red-500/5 p-6" data-testid="harness-error">
          <p className="text-sm font-semibold text-red-400">分析失败</p>
          <p className="mt-1 whitespace-pre-wrap break-words text-sm text-secondary-text">{error}</p>
          {job?.logTail && (
            <pre className="mt-3 max-h-48 overflow-auto rounded-lg bg-background/60 p-3 text-xs text-secondary-text">
              {job.logTail}
            </pre>
          )}
        </section>
      )}

      {job?.status === 'succeeded' && !report && (
        <section className="rounded-2xl border border-border/60 bg-card/40 p-6" data-testid="harness-noreport">
          <p className="text-sm text-secondary-text">已执行完成，但未找到报告产出文件。</p>
          {job.logTail && (
            <pre className="mt-3 max-h-48 overflow-auto rounded-lg bg-background/60 p-3 text-xs text-secondary-text">
              {job.logTail}
            </pre>
          )}
        </section>
      )}

      {report && (
        <section className="rounded-2xl border border-border/60 bg-card/40 p-6" data-testid="harness-report">
          {job?.reportName && (
            <h3 className="mb-3 text-sm font-semibold text-foreground">{job.reportName}</h3>
          )}
          <ReportMarkdownBody content={report} />
        </section>
      )}
    </div>
  );
}
