import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Bot } from 'lucide-react';
import { copilotApi } from '../api/copilot';
import type { ParsedApiError } from '../api/error';
import type { Calibration, CopilotReports, PaperPortfolio } from '../types/copilot';
import { ApiErrorAlert, AppPage, Card, EmptyState, PageHeader, StatCard } from '../components/common';
import { ReportMarkdownBody } from '../components/report/ReportMarkdownBody';
import { cn } from '../utils/cn';

type CopilotTab = 'reports' | 'portfolio' | 'calibration';

const TABS: { key: CopilotTab; label: string }[] = [
  { key: 'reports', label: '今日清单' },
  { key: 'portfolio', label: '模拟盘' },
  { key: 'calibration', label: '校准' },
];

function toParsedError(err: unknown): ParsedApiError {
  const parsed = (err as { parsedError?: ParsedApiError })?.parsedError;
  if (parsed) {
    return parsed;
  }
  const message = err instanceof Error ? err.message : '请求失败，请稍后重试。';
  return { title: '请求失败', message, rawMessage: message, category: 'http_error' };
}

function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '-';
  }
  return new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 }).format(value);
}

function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return '-';
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toLocaleString('zh-CN', { hour12: false });
}

const ReportsTab: React.FC = () => {
  // dates 列表与“某一天的报告内容”来自两个不同形状的响应，必须分开存放：
  // 无 date 请求只返回 dates（无 reports），带 date 请求只返回 reports（无 dates）。
  const [dates, setDates] = useState<string[]>([]);
  const [reports, setReports] = useState<CopilotReports['reports']>([]);
  const [activeDate, setActiveDate] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ParsedApiError | null>(null);
  const requestSeqRef = useRef(0);

  const loadDate = useCallback(async (date: string) => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError(null);
    try {
      const result = await copilotApi.getReports(date);
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      setReports(result.reports ?? []);
      setActiveDate(date);
    } catch (err) {
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      setError(toParsedError(err));
    } finally {
      if (requestSeq === requestSeqRef.current) {
        setLoading(false);
      }
    }
  }, []);

  const loadIndex = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError(null);
    try {
      const result = await copilotApi.getReports();
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      const list = result.dates ?? [];
      setDates(list);
      if (list.length > 0) {
        // 列表已是倒序（最新在前），首屏自动展示最新一天的报告。
        await loadDate(list[0]);
      } else {
        setReports([]);
        setActiveDate(undefined);
        setLoading(false);
      }
    } catch (err) {
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      setError(toParsedError(err));
      setLoading(false);
    }
  }, [loadDate]);

  useEffect(() => {
    void loadIndex();
    return () => {
      requestSeqRef.current += 1;
    };
  }, [loadIndex]);

  if (error) {
    return <ApiErrorAlert error={error} actionLabel="重试" onAction={() => void loadIndex()} />;
  }

  if (loading && dates.length === 0) {
    return <div className="h-40 animate-pulse rounded-2xl border border-border/70 bg-card/60" />;
  }

  return (
    <div className="space-y-4">
      {dates.length > 0 ? (
        <div className="flex items-center gap-2">
          <label htmlFor="copilot-report-date" className="text-sm text-secondary-text">日期</label>
          <select
            id="copilot-report-date"
            className="rounded-lg border border-border/70 bg-card/70 px-3 py-2 text-sm text-foreground focus:border-cyan focus:outline-none"
            value={activeDate ?? ''}
            onChange={(e) => void loadDate(e.target.value)}
          >
            {dates.map((date) => (
              <option key={date} value={date}>{date}</option>
            ))}
          </select>
        </div>
      ) : null}

      {reports.length === 0 ? (
        <EmptyState title="暂无清单" description="还没有生成今日清单或复盘报告。" icon={<Bot className="h-6 w-6" />} />
      ) : (
        <div className="space-y-4">
          {reports.map((report) => (
            <Card key={report.name} title={report.name} className="rounded-lg">
              <ReportMarkdownBody content={report.content} />
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

const PortfolioTab: React.FC = () => {
  const [data, setData] = useState<PaperPortfolio | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ParsedApiError | null>(null);
  const requestSeqRef = useRef(0);

  const load = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError(null);
    try {
      const result = await copilotApi.getPortfolio();
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      setData(result);
    } catch (err) {
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      setError(toParsedError(err));
    } finally {
      if (requestSeq === requestSeqRef.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    void load();
    return () => {
      requestSeqRef.current += 1;
    };
  }, [load]);

  if (error) {
    return <ApiErrorAlert error={error} actionLabel="重试" onAction={() => void load()} />;
  }

  if (loading && !data) {
    return <div className="h-40 animate-pulse rounded-2xl border border-border/70 bg-card/60" />;
  }

  const positions = data?.positions ?? [];
  const unrealizedTone = (data?.totalUnrealized ?? 0) >= 0 ? 'success' : 'danger';

  return (
    <div className="space-y-5">
      <div className="grid gap-4 md:grid-cols-3">
        <StatCard label="可用现金" value={formatNumber(data?.cash)} tone="primary" />
        <StatCard label="初始资金" value={formatNumber(data?.initialCash)} />
        <StatCard
          label="浮动盈亏"
          value={data?.totalUnrealized === null || data?.totalUnrealized === undefined ? '-' : formatNumber(data.totalUnrealized)}
          tone={data?.totalUnrealized === null || data?.totalUnrealized === undefined ? 'default' : unrealizedTone}
        />
      </div>

      <Card
        title="持仓"
        subtitle={data?.markedAt ? `共 ${positions.length} 个 · 最近标记 ${formatTimestamp(data.markedAt)}` : `共 ${positions.length} 个`}
        className="rounded-lg"
      >
        {positions.length === 0 ? (
          <EmptyState title="暂无持仓" description="模拟盘当前没有任何持仓。" />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-border/70 text-sm">
              <thead className="bg-surface-2/70 text-left text-xs uppercase tracking-[0.16em] text-secondary-text">
                <tr>
                  <th className="px-4 py-3 font-medium">代码</th>
                  <th className="px-4 py-3 text-right font-medium">数量</th>
                  <th className="px-4 py-3 text-right font-medium">成本价</th>
                  <th className="px-4 py-3 text-right font-medium">现价</th>
                  <th className="px-4 py-3 text-right font-medium">浮动盈亏</th>
                  <th className="px-4 py-3 font-medium">策略</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {positions.map((position) => {
                  const hasPnl = position.unrealized !== null && position.unrealized !== undefined;
                  const pnlTone = !hasPnl
                    ? 'text-secondary-text'
                    : (position.unrealized as number) >= 0
                      ? 'text-success'
                      : 'text-danger';
                  return (
                    <tr key={position.code} className="hover:bg-hover/60">
                      <td className="whitespace-nowrap px-4 py-3 font-medium text-foreground">{position.code}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-right text-secondary-text">{formatNumber(position.qty)}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-right text-secondary-text">{formatNumber(position.avgCost)}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-right text-secondary-text">{formatNumber(position.lastMark)}</td>
                      <td className={cn('whitespace-nowrap px-4 py-3 text-right font-medium', pnlTone)}>
                        {hasPnl ? formatNumber(position.unrealized) : '-'}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-secondary-text">{position.strategy || '-'}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};

const CalibrationTab: React.FC = () => {
  const [data, setData] = useState<Calibration | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ParsedApiError | null>(null);
  const requestSeqRef = useRef(0);

  const load = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError(null);
    try {
      const result = await copilotApi.getCalibration();
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      setData(result);
    } catch (err) {
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      setError(toParsedError(err));
    } finally {
      if (requestSeq === requestSeqRef.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    void load();
    return () => {
      requestSeqRef.current += 1;
    };
  }, [load]);

  if (error) {
    return <ApiErrorAlert error={error} actionLabel="重试" onAction={() => void load()} />;
  }

  if (loading && !data) {
    return <div className="h-40 animate-pulse rounded-2xl border border-border/70 bg-card/60" />;
  }

  const buckets = data?.buckets ?? [];
  const scored = Boolean(data?.scored);
  const chartData = buckets.map((bucket) => ({ label: bucket.label, count: bucket.count }));
  const formatHitRate = (rate: number | null): string =>
    rate === null || rate === undefined || Number.isNaN(rate)
      ? '-'
      : `${(rate * 100).toFixed(1)}%`;

  return (
    <div className="space-y-5">
      <div className="grid gap-4 md:grid-cols-2">
        <StatCard label="样本数" value={formatNumber(data?.count)} tone="primary" />
        <StatCard label="是否已评分" value={scored ? '是' : '否'} />
      </div>

      <Card title="预测校准分布" subtitle="按置信度分桶统计命中样本数" className="rounded-lg">
        {chartData.length === 0 ? (
          <EmptyState title="暂无校准数据" description="还没有足够的历史预测样本用于校准。" />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                <XAxis dataKey="label" stroke="currentColor" fontSize={12} tickLine={false} className="text-secondary-text" />
                <YAxis allowDecimals={false} stroke="currentColor" fontSize={12} tickLine={false} className="text-secondary-text" />
                <Tooltip cursor={{ fill: 'rgba(148, 163, 184, 0.1)' }} />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {chartData.map((entry, index) => (
                    <Cell key={entry.label} fill={index % 2 === 0 ? '#22d3ee' : '#0ea5b7'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>

      {scored ? (
        <Card title="各置信度桶命中率" subtitle="基于真实行情回测（journal score）" className="rounded-lg">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-border/70 text-sm">
              <thead className="bg-surface-2/70 text-left text-xs uppercase tracking-[0.16em] text-secondary-text">
                <tr>
                  <th className="px-4 py-3 font-medium">置信度桶</th>
                  <th className="px-4 py-3 text-right font-medium">样本数</th>
                  <th className="px-4 py-3 text-right font-medium">命中数</th>
                  <th className="px-4 py-3 text-right font-medium">命中率</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {buckets.map((bucket) => (
                  <tr key={bucket.label} className="hover:bg-hover/60">
                    <td className="whitespace-nowrap px-4 py-3 font-medium text-foreground">{bucket.label}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-right text-secondary-text">{formatNumber(bucket.count)}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-right text-secondary-text">
                      {bucket.hits === null || bucket.hits === undefined ? '-' : formatNumber(bucket.hits)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right font-medium text-foreground">
                      {formatHitRate(bucket.hitRate)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : null}
    </div>
  );
};

const CopilotPage: React.FC = () => {
  const [tab, setTab] = useState<CopilotTab>('reports');

  return (
    <AppPage>
      <div className="space-y-5">
        <PageHeader
          eyebrow="A股 Copilot"
          title="副驾"
          description="查看 harness 本地产物：今日清单 / 复盘报告、模拟盘持仓与历史预测校准。"
          actions={(
            <div className="inline-flex rounded-xl border border-border/70 bg-card/70 p-1">
              {TABS.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setTab(item.key)}
                  className={cn(
                    'rounded-lg px-3 py-1.5 text-sm transition-colors',
                    tab === item.key
                      ? 'bg-cyan text-background shadow-soft-card'
                      : 'text-secondary-text hover:bg-hover hover:text-foreground',
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>
          )}
        />

        {tab === 'reports' ? <ReportsTab /> : null}
        {tab === 'portfolio' ? <PortfolioTab /> : null}
        {tab === 'calibration' ? <CalibrationTab /> : null}
      </div>
    </AppPage>
  );
};

export default CopilotPage;
