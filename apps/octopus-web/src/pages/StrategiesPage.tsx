import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle2, Plus, RefreshCw, Save, ShieldAlert, Target, Trash2, XCircle } from 'lucide-react';
import { strategiesApi } from '../api/strategies';
import type { ParsedApiError } from '../api/error';
import type {
  StrategyItem,
  StrategyValidateResult,
  StrategyWritePayload,
} from '../types/strategies';
import { ApiErrorAlert, AppPage, Card, EmptyState, PageHeader } from '../components/common';
import { cn } from '../utils/cn';

const CATEGORY_OPTIONS = ['trend', 'pattern', 'reversal', 'framework'];
const USAGE_OPTIONS = ['analysis', 'selection', 'both'];

const EMPTY_FORM: StrategyWritePayload = {
  name: '',
  displayName: '',
  description: '',
  category: 'trend',
  usage: 'analysis',
  coreRules: [],
  requiredTools: [],
  aliases: [],
  marketRegimes: [],
  instructions: '',
};

const inputClass =
  'w-full rounded-lg border border-border/70 bg-card/70 px-3 py-2 text-sm text-foreground ' +
  'placeholder:text-secondary-text/70 focus:border-cyan focus:outline-none disabled:opacity-60';

function parseList(value: string): string[] {
  return value
    .split(',')
    .map((part) => part.trim())
    .filter(Boolean);
}

function toParsedError(err: unknown): ParsedApiError {
  const parsed = (err as { parsedError?: ParsedApiError })?.parsedError;
  if (parsed) {
    return parsed;
  }
  const message = err instanceof Error ? err.message : '请求失败，请稍后重试。';
  return { title: '请求失败', message, rawMessage: message, category: 'http_error' };
}

const StrategiesPage: React.FC = () => {
  const [strategies, setStrategies] = useState<StrategyItem[]>([]);
  const [selectedName, setSelectedName] = useState<string | null>(null);
  const [isNew, setIsNew] = useState(false);
  const [form, setForm] = useState<StrategyWritePayload>(EMPTY_FORM);
  const [requiredToolsText, setRequiredToolsText] = useState('');
  const [marketRegimesText, setMarketRegimesText] = useState('');
  const [aliasesText, setAliasesText] = useState('');
  const [builtin, setBuiltin] = useState(false);
  const [editable, setEditable] = useState(true);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<ParsedApiError | null>(null);
  const [formError, setFormError] = useState<ParsedApiError | null>(null);
  const [validateResult, setValidateResult] = useState<StrategyValidateResult | null>(null);
  const requestSeqRef = useRef(0);

  const readOnly = !isNew && (builtin || !editable);

  const applyDetail = useCallback(
    (item: { name: string; displayName: string; description: string; category: string; usage: string; coreRules: number[]; requiredTools: string[]; aliases: string[]; marketRegimes: string[]; instructions: string; builtin: boolean; editable: boolean }) => {
      setForm({
        name: item.name,
        displayName: item.displayName,
        description: item.description,
        category: item.category || 'trend',
        usage: item.usage || 'analysis',
        coreRules: item.coreRules ?? [],
        requiredTools: item.requiredTools ?? [],
        aliases: item.aliases ?? [],
        marketRegimes: item.marketRegimes ?? [],
        instructions: item.instructions ?? '',
      });
      setRequiredToolsText((item.requiredTools ?? []).join(', '));
      setMarketRegimesText((item.marketRegimes ?? []).join(', '));
      setAliasesText((item.aliases ?? []).join(', '));
      setBuiltin(item.builtin);
      setEditable(item.editable);
    },
    [],
  );

  const loadList = useCallback(async () => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    setLoading(true);
    setError(null);
    try {
      const list = await strategiesApi.list();
      if (requestSeq !== requestSeqRef.current) {
        return;
      }
      setStrategies(list);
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
    void loadList();
    return () => {
      requestSeqRef.current += 1;
    };
  }, [loadList]);

  const handleSelect = useCallback(
    async (name: string) => {
      setIsNew(false);
      setSelectedName(name);
      setFormError(null);
      setValidateResult(null);
      try {
        const detail = await strategiesApi.get(name);
        applyDetail(detail);
      } catch (err) {
        setFormError(toParsedError(err));
      }
    },
    [applyDetail],
  );

  const handleNew = useCallback(() => {
    setIsNew(true);
    setSelectedName(null);
    setForm(EMPTY_FORM);
    setRequiredToolsText('');
    setMarketRegimesText('');
    setAliasesText('');
    setBuiltin(false);
    setEditable(true);
    setFormError(null);
    setValidateResult(null);
  }, []);

  const buildPayload = useCallback((): StrategyWritePayload => {
    return {
      ...form,
      requiredTools: parseList(requiredToolsText),
      marketRegimes: parseList(marketRegimesText),
      aliases: parseList(aliasesText),
    };
  }, [form, requiredToolsText, marketRegimesText, aliasesText]);

  const handleSave = useCallback(async () => {
    setSaving(true);
    setFormError(null);
    setValidateResult(null);
    const payload = buildPayload();
    try {
      const detail = isNew
        ? await strategiesApi.create(payload)
        : await strategiesApi.update(payload.name, payload);
      applyDetail(detail);
      setIsNew(false);
      setSelectedName(detail.name);
      await loadList();
    } catch (err) {
      setFormError(toParsedError(err));
    } finally {
      setSaving(false);
    }
  }, [buildPayload, isNew, applyDetail, loadList]);

  const handleDelete = useCallback(async () => {
    if (isNew || !selectedName) {
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      await strategiesApi.remove(selectedName);
      setSelectedName(null);
      setForm(EMPTY_FORM);
      setRequiredToolsText('');
      setMarketRegimesText('');
      setAliasesText('');
      await loadList();
    } catch (err) {
      setFormError(toParsedError(err));
    } finally {
      setSaving(false);
    }
  }, [isNew, selectedName, loadList]);

  const handleValidate = useCallback(async () => {
    setFormError(null);
    try {
      const result = await strategiesApi.validate(buildPayload());
      setValidateResult(result);
    } catch (err) {
      setFormError(toParsedError(err));
    }
  }, [buildPayload]);

  const showEditor = isNew || selectedName !== null;

  return (
    <AppPage>
      <div className="space-y-5">
        <PageHeader
          eyebrow="A股 策略"
          title="自定义策略"
          description="管理 harness 使用的交易策略：内置策略只读，自定义策略可新建、编辑、删除与校验。"
          actions={(
            <div className="flex flex-wrap items-center gap-2">
              <button type="button" className="btn-secondary inline-flex items-center gap-2" onClick={() => void loadList()} disabled={loading}>
                <RefreshCw className={cn('h-4 w-4', loading ? 'animate-spin' : '')} />
                刷新
              </button>
              <button type="button" className="btn-primary inline-flex items-center gap-2" onClick={handleNew}>
                <Plus className="h-4 w-4" />
                新建
              </button>
            </div>
          )}
        />

        {error ? <ApiErrorAlert error={error} actionLabel="重试" onAction={() => void loadList()} /> : null}

        <div className="grid gap-5 lg:grid-cols-[minmax(280px,0.8fr)_minmax(0,1.6fr)] lg:items-start">
          <Card title="策略列表" subtitle={`共 ${strategies.length} 个`} className="rounded-lg">
            {loading && strategies.length === 0 ? (
              <div className="space-y-2">
                {Array.from({ length: 5 }).map((_, index) => (
                  <div key={index} className="h-14 animate-pulse rounded-xl border border-border/60 bg-card/60" />
                ))}
              </div>
            ) : strategies.length === 0 ? (
              <EmptyState title="暂无策略" description="点击右上角“新建”创建第一个自定义策略。" />
            ) : (
              <div className="space-y-2">
                {strategies.map((item) => {
                  const active = !isNew && item.name === selectedName;
                  return (
                    <button
                      key={item.name}
                      type="button"
                      onClick={() => void handleSelect(item.name)}
                      className={cn(
                        'w-full rounded-xl border px-3 py-3 text-left transition-colors',
                        active
                          ? 'border-cyan/40 bg-cyan/10'
                          : 'border-border/60 bg-card/60 hover:border-cyan/30 hover:bg-hover/60',
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-medium text-foreground">{item.displayName || item.name}</span>
                        <span
                          className={cn(
                            'shrink-0 rounded-full px-2 py-0.5 text-xs',
                            item.builtin
                              ? 'border border-border/70 bg-surface-2/70 text-secondary-text'
                              : 'border border-cyan/30 bg-cyan/10 text-cyan',
                          )}
                        >
                          {item.builtin ? '内置' : '自定义'}
                        </span>
                      </div>
                      <div className="mt-1 flex items-center gap-2 text-xs text-secondary-text">
                        <span className="rounded bg-surface-2/60 px-1.5 py-0.5">{item.usage}</span>
                        <span className="truncate">{item.category}</span>
                      </div>
                      {item.description ? (
                        <p className="mt-1 line-clamp-2 text-xs text-secondary-text">{item.description}</p>
                      ) : null}
                    </button>
                  );
                })}
              </div>
            )}
          </Card>

          <Card
            title={isNew ? '新建策略' : selectedName ? `编辑：${form.displayName || form.name}` : '策略编辑器'}
            subtitle={readOnly ? '内置策略只读' : undefined}
            className="rounded-lg lg:sticky lg:top-6"
          >
            {!showEditor ? (
              <EmptyState
                title="选择或新建策略"
                description="从左侧列表选择一个策略查看详情，或点击“新建”创建自定义策略。"
                icon={<Target className="h-6 w-6" />}
              />
            ) : (
              <div className="space-y-4">
                {formError ? <ApiErrorAlert error={formError} /> : null}

                {readOnly ? (
                  <div className="flex items-center gap-2 rounded-lg border border-border/70 bg-surface-2/60 px-3 py-2 text-xs text-secondary-text">
                    <ShieldAlert className="h-4 w-4" />
                    内置策略不可编辑或删除，仅供查看。
                  </div>
                ) : null}

                <div className="grid gap-4 md:grid-cols-2">
                  <label className="flex flex-col gap-1.5 text-sm">
                    <span className="font-medium text-foreground">name（唯一标识）</span>
                    <input
                      className={inputClass}
                      value={form.name}
                      disabled={!isNew || readOnly}
                      placeholder="例如 my_breakout"
                      onChange={(e) => setForm((prev) => ({ ...prev, name: e.target.value }))}
                    />
                  </label>
                  <label className="flex flex-col gap-1.5 text-sm">
                    <span className="font-medium text-foreground">显示名称</span>
                    <input
                      className={inputClass}
                      value={form.displayName}
                      disabled={readOnly}
                      onChange={(e) => setForm((prev) => ({ ...prev, displayName: e.target.value }))}
                    />
                  </label>
                </div>

                <label className="flex flex-col gap-1.5 text-sm">
                  <span className="font-medium text-foreground">描述</span>
                  <input
                    className={inputClass}
                    value={form.description}
                    disabled={readOnly}
                    onChange={(e) => setForm((prev) => ({ ...prev, description: e.target.value }))}
                  />
                </label>

                <div className="grid gap-4 md:grid-cols-2">
                  <label className="flex flex-col gap-1.5 text-sm">
                    <span className="font-medium text-foreground">类别</span>
                    <select
                      className={inputClass}
                      value={form.category}
                      disabled={readOnly}
                      onChange={(e) => setForm((prev) => ({ ...prev, category: e.target.value }))}
                    >
                      {CATEGORY_OPTIONS.map((option) => (
                        <option key={option} value={option}>{option}</option>
                      ))}
                    </select>
                  </label>
                  <label className="flex flex-col gap-1.5 text-sm">
                    <span className="font-medium text-foreground">用途</span>
                    <select
                      className={inputClass}
                      value={form.usage}
                      disabled={readOnly}
                      onChange={(e) => setForm((prev) => ({ ...prev, usage: e.target.value }))}
                    >
                      {USAGE_OPTIONS.map((option) => (
                        <option key={option} value={option}>{option}</option>
                      ))}
                    </select>
                  </label>
                </div>

                <div className="grid gap-4 md:grid-cols-2">
                  <label className="flex flex-col gap-1.5 text-sm">
                    <span className="font-medium text-foreground">所需工具（逗号分隔）</span>
                    <input
                      className={inputClass}
                      value={requiredToolsText}
                      disabled={readOnly}
                      placeholder="kline, news"
                      onChange={(e) => setRequiredToolsText(e.target.value)}
                    />
                  </label>
                  <label className="flex flex-col gap-1.5 text-sm">
                    <span className="font-medium text-foreground">适用行情（逗号分隔）</span>
                    <input
                      className={inputClass}
                      value={marketRegimesText}
                      disabled={readOnly}
                      placeholder="bull, range"
                      onChange={(e) => setMarketRegimesText(e.target.value)}
                    />
                  </label>
                </div>

                <label className="flex flex-col gap-1.5 text-sm">
                  <span className="font-medium text-foreground">别名（逗号分隔）</span>
                  <input
                    className={inputClass}
                    value={aliasesText}
                    disabled={readOnly}
                    placeholder="突破, breakout"
                    onChange={(e) => setAliasesText(e.target.value)}
                  />
                </label>

                <label className="flex flex-col gap-1.5 text-sm">
                  <span className="font-medium text-foreground">策略指令（instructions）</span>
                  <textarea
                    className={cn(inputClass, 'min-h-48 font-mono text-xs leading-relaxed')}
                    value={form.instructions}
                    disabled={readOnly}
                    onChange={(e) => setForm((prev) => ({ ...prev, instructions: e.target.value }))}
                  />
                </label>

                {validateResult ? (
                  <div
                    className={cn(
                      'rounded-lg border px-3 py-2 text-sm',
                      validateResult.valid
                        ? 'border-success/30 bg-success/10 text-success'
                        : 'border-danger/30 bg-danger/10 text-danger',
                    )}
                  >
                    <div className="flex items-center gap-2 font-medium">
                      {validateResult.valid ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}
                      {validateResult.valid ? '校验通过' : '校验未通过'}
                    </div>
                    {validateResult.errors.length > 0 ? (
                      <ul className="mt-2 list-disc space-y-1 pl-5 text-xs">
                        {validateResult.errors.map((msg, index) => (
                          <li key={index}>{msg}</li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                ) : null}

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <button
                    type="button"
                    className="btn-primary inline-flex items-center gap-2"
                    onClick={() => void handleSave()}
                    disabled={saving || readOnly}
                  >
                    <Save className="h-4 w-4" />
                    保存
                  </button>
                  <button
                    type="button"
                    className="btn-secondary inline-flex items-center gap-2"
                    onClick={() => void handleValidate()}
                    disabled={saving}
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    校验
                  </button>
                  {!isNew && !readOnly ? (
                    <button
                      type="button"
                      className="btn-secondary inline-flex items-center gap-2 text-danger"
                      onClick={() => void handleDelete()}
                      disabled={saving}
                    >
                      <Trash2 className="h-4 w-4" />
                      删除
                    </button>
                  ) : null}
                </div>
              </div>
            )}
          </Card>
        </div>
      </div>
    </AppPage>
  );
};

export default StrategiesPage;
