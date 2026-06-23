import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Activity, Brain, CheckCircle2, Clock3, Loader2, RefreshCw, XCircle } from 'lucide-react';
import { harnessApi } from '../api/harness';
import { getParsedApiError, type ParsedApiError } from '../api/error';
import { ApiErrorAlert, AppPage, Card, EmptyState, PageHeader, StatCard } from '../components/common';
import type { HarnessJob, HarnessPage, HarnessJobStatus } from '../types/harness';
import { cn } from '../utils/cn';

// 「用量」页在 harness 架构下重定义为「Claude 大脑运行记录」：
// 章鱼用触手（harness 技能）触达市场多少次、跑了哪些技能、结果如何。
// 数据源为内存态作业注册表（`/api/v1/harness/jobs`，最近 ~50 条），
// 不再按模型统计 token —— 因为本机 claude CLI 是唯一大脑，模型不可选。

const POLL_INTERVAL_MS = 4000;

const PAGE_LABELS: Record<HarnessPage, string> = {
  analyze: '个股分析',
  ask: '问股',
  review: '持仓复盘',
  screen: '全市场选股',
};

const STATUS_META: Record<HarnessJobStatus, { label: string; className: string; icon: React.ReactNode }> = {
  pending: { label: '排队中', className: 'border-border/70 bg-surface-2/70 text-secondary-text', icon: <Clock3 className="h-3.5 w-3.5" /> },
  running: { label: '运行中', className: 'border-cyan/30 bg-cyan/10 text-cyan', icon: <Loader2 className="h-3.5 w-3.5 animate-spin" /> },
  succeeded: { label: '成功', className: 'border-success/30 bg-success/10 text-success', icon: <CheckCircle2 className="h-3.5 w-3.5" /> },
  failed: { label: '失败', className: 'border-danger/30 bg-danger/10 text-danger', icon: <XCircle className="h-3.5 w-3.5" /> },
};

function pageLabel(page: HarnessPage): string {
  return PAGE_LABELS[page] ?? page;
}

function formatDateTime(value: string | null): string {
  if (!value) {
    return '—';
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

function isToday(value: string | null): boolean {
  if (!value) {
    return false;
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return false;
  }
  const now = new Date();
  return (
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate()
  );
}

function formatDuration(job: HarnessJob): string {
  if (!job.startedAt) {
    return '—';
  }
  const start = new Date(job.startedAt).getTime();
  const end = job.finishedAt ? new Date(job.finishedAt).getTime() : Date.now();
  if (Number.isNaN(start) || Number.isNaN(end) || end < start) {
    return '—';
  }
  const seconds = Math.round((end - start) / 1000);
  if (seconds < 60) {
    return `${seconds}秒`;
  }
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return rest ? `${minutes}分${rest}秒` : `${minutes}分`;
}

const TokenUsagePage: React.FC = () => {
  const [jobs, setJobs] = useState<HarnessJob[]>([]);
  const [error, setError] = useState<ParsedApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const requestSeqRef = useRef(0);

  const loadJobs = useCallback(async (mode: 'full' | 'silent' = 'full') => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    if (mode === 'full') {
      setRefreshing(true);
    }
    try {
      const data = await harnessApi.listJobs();
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      setJobs(data);
      setError(null);
    } catch (err) {
      if (requestSeq !== requestSeqRef.current || mode === 'silent') {
        return;
      }
      setError(getParsedApiError(err));
    } finally {
      if (requestSeq === requestSeqRef.current) {
        setLoading(false);
        setRefreshing(false);
      }
    }
  }, []);

  useEffect(() => {
    void loadJobs();
    return () => {
      requestSeqRef.current += 1;
    };
  }, [loadJobs]);

  // 有进行中的作业时静默轮询，让运行记录自动刷新。
  const hasActive = useMemo(
    () => jobs.some((job) => job.status === 'pending' || job.status === 'running'),
    [jobs],
  );

  useEffect(() => {
    if (!hasActive) {
      return undefined;
    }
    const timer = window.setInterval(() => {
      void loadJobs('silent');
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [hasActive, loadJobs]);

  const stats = useMemo(() => {
    const todayCount = jobs.filter((job) => isToday(job.createdAt)).length;
    const active = jobs.filter((job) => job.status === 'pending' || job.status === 'running').length;
    const succeeded = jobs.filter((job) => job.status === 'succeeded').length;
    const failed = jobs.filter((job) => job.status === 'failed').length;
    return { todayCount, active, succeeded, failed };
  }, [jobs]);

  const bySkill = useMemo(() => {
    const order: HarnessPage[] = ['analyze', 'ask', 'review', 'screen'];
    const map = new Map<HarnessPage, { total: number; succeeded: number; failed: number }>();
    for (const job of jobs) {
      const entry = map.get(job.page) ?? { total: 0, succeeded: 0, failed: 0 };
      entry.total += 1;
      if (job.status === 'succeeded') entry.succeeded += 1;
      if (job.status === 'failed') entry.failed += 1;
      map.set(job.page, entry);
    }
    return order
      .filter((page) => map.has(page))
      .map((page) => ({ page, ...(map.get(page) as { total: number; succeeded: number; failed: number }) }));
  }, [jobs]);

  const maxSkillTotal = useMemo(
    () => Math.max(1, ...bySkill.map((item) => item.total)),
    [bySkill],
  );

  return (
    <AppPage>
      <div className="space-y-5">
        <PageHeader
          eyebrow="Claude 大脑 · 运行记录"
          title="harness 活动"
          description="本机 claude CLI（A 股 harness 大脑）最近触达市场的运行记录：跑了哪些技能、结果如何、各用多久。仅供研究学习，不构成投资建议。"
          actions={(
            <button
              type="button"
              className="btn-secondary inline-flex items-center gap-2"
              onClick={() => void loadJobs()}
              disabled={refreshing}
            >
              <RefreshCw className={cn('h-4 w-4', refreshing ? 'animate-spin' : '')} />
              刷新
            </button>
          )}
        />

        {error ? <ApiErrorAlert error={error} actionLabel="重试" onAction={() => void loadJobs()} /> : null}

        {loading && jobs.length === 0 ? (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {Array.from({ length: 4 }).map((_, index) => (
              <div key={index} className="h-28 animate-pulse rounded-2xl border border-border/70 bg-card/60" />
            ))}
          </div>
        ) : (
          <>
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              <StatCard label="今日运行" value={stats.todayCount} hint="今日触发的 harness 作业数" icon={<Brain className="h-5 w-5" />} tone="primary" />
              <StatCard label="进行中" value={stats.active} hint="排队或运行中的作业" icon={<Loader2 className="h-5 w-5" />} tone={stats.active ? 'warning' : 'default'} />
              <StatCard label="成功" value={stats.succeeded} hint="已产出报告/答案" icon={<CheckCircle2 className="h-5 w-5" />} tone="success" />
              <StatCard label="失败" value={stats.failed} hint="执行出错的作业" icon={<XCircle className="h-5 w-5" />} tone={stats.failed ? 'danger' : 'default'} />
            </div>

            {jobs.length === 0 ? (
              <EmptyState
                title="暂无运行记录"
                description="在首页/问股/持仓/AI建议触发一次分析后，章鱼的触达记录会出现在这里。"
                icon={<Activity className="h-6 w-6" />}
              />
            ) : (
              <>
                <div className="grid gap-5 xl:grid-cols-[minmax(0,1.25fr)_minmax(320px,0.75fr)] xl:items-start">
                  <section className="space-y-3">
                    <div>
                      <h2 className="text-lg font-semibold text-foreground">最近运行记录</h2>
                      <p className="mt-1 text-sm text-secondary-text">内存态作业，重启服务后清空；CLI / 定时节律的运行不计入此处。</p>
                    </div>
                    <div className="overflow-hidden rounded-2xl border border-border/70 bg-card/75 shadow-soft-card">
                      <div className="overflow-x-auto">
                        <table className="min-w-full divide-y divide-border/70 text-sm">
                          <thead className="bg-surface-2/70 text-left text-xs uppercase tracking-[0.16em] text-secondary-text">
                            <tr>
                              <th className="px-4 py-3 font-medium">时间</th>
                              <th className="px-4 py-3 font-medium">技能</th>
                              <th className="px-4 py-3 font-medium">输入</th>
                              <th className="px-4 py-3 font-medium">状态</th>
                              <th className="px-4 py-3 text-right font-medium">耗时</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border/60">
                            {jobs.map((job) => {
                              const meta = STATUS_META[job.status];
                              return (
                                <tr key={job.id} className="hover:bg-hover/60">
                                  <td className="whitespace-nowrap px-4 py-3 text-secondary-text">{formatDateTime(job.createdAt)}</td>
                                  <td className="whitespace-nowrap px-4 py-3 font-medium text-foreground">{pageLabel(job.page)}</td>
                                  <td className="px-4 py-3">
                                    <div className="max-w-[16rem] truncate text-secondary-text">{job.input || '—'}</div>
                                    {job.reportName ? <div className="max-w-[16rem] truncate text-xs text-secondary-text/80">{job.reportName}</div> : null}
                                  </td>
                                  <td className="whitespace-nowrap px-4 py-3">
                                    <span className={cn('inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs', meta.className)}>
                                      {meta.icon}
                                      {meta.label}
                                    </span>
                                  </td>
                                  <td className="whitespace-nowrap px-4 py-3 text-right text-secondary-text">{formatDuration(job)}</td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </section>

                  <section className="space-y-4">
                    <Card title="按技能分布" subtitle="各 harness 技能的触发次数" className="rounded-lg">
                      <div className="space-y-4">
                        {bySkill.map((item) => (
                          <div key={item.page}>
                            <div className="flex items-center justify-between gap-3 text-sm">
                              <span className="font-medium text-foreground">{pageLabel(item.page)}</span>
                              <span className="text-secondary-text">{item.total} 次</span>
                            </div>
                            <div className="mt-2 h-2 overflow-hidden rounded-full bg-border/70">
                              <div
                                className="h-full rounded-full bg-cyan"
                                style={{ width: `${Math.max(6, (item.total / maxSkillTotal) * 100)}%` }}
                              />
                            </div>
                            <p className="mt-1 text-xs text-secondary-text">
                              成功 {item.succeeded} · 失败 {item.failed}
                            </p>
                          </div>
                        ))}
                      </div>
                    </Card>
                  </section>
                </div>
              </>
            )}
          </>
        )}
      </div>
    </AppPage>
  );
};

export default TokenUsagePage;
