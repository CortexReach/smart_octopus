import apiClient from './index';
import { toCamelCase } from './utils';
import type {
  StrategyDetail,
  StrategyItem,
  StrategyValidateResult,
  StrategyWritePayload,
} from '../types/strategies';

function toSnakeBody(payload: StrategyWritePayload): Record<string, unknown> {
  return {
    name: payload.name,
    display_name: payload.displayName,
    description: payload.description,
    category: payload.category,
    usage: payload.usage,
    core_rules: payload.coreRules,
    required_tools: payload.requiredTools,
    aliases: payload.aliases,
    market_regimes: payload.marketRegimes,
    instructions: payload.instructions,
  };
}

export const strategiesApi = {
  list: async (): Promise<StrategyItem[]> => {
    const response = await apiClient.get<Record<string, unknown>>('/api/v1/strategies');
    const data = toCamelCase<{ strategies?: StrategyItem[] }>(response.data);
    return data.strategies ?? [];
  },

  get: async (name: string): Promise<StrategyDetail> => {
    const response = await apiClient.get<Record<string, unknown>>(
      `/api/v1/strategies/${encodeURIComponent(name)}`,
    );
    return toCamelCase<StrategyDetail>(response.data);
  },

  create: async (payload: StrategyWritePayload): Promise<StrategyDetail> => {
    const response = await apiClient.post<Record<string, unknown>>(
      '/api/v1/strategies',
      toSnakeBody(payload),
    );
    return toCamelCase<StrategyDetail>(response.data);
  },

  update: async (name: string, payload: StrategyWritePayload): Promise<StrategyDetail> => {
    const response = await apiClient.put<Record<string, unknown>>(
      `/api/v1/strategies/${encodeURIComponent(name)}`,
      toSnakeBody(payload),
    );
    return toCamelCase<StrategyDetail>(response.data);
  },

  remove: async (name: string): Promise<{ deleted: string }> => {
    const response = await apiClient.delete<Record<string, unknown>>(
      `/api/v1/strategies/${encodeURIComponent(name)}`,
    );
    return toCamelCase<{ deleted: string }>(response.data);
  },

  validate: async (payload: StrategyWritePayload): Promise<StrategyValidateResult> => {
    const response = await apiClient.post<Record<string, unknown>>(
      '/api/v1/strategies/validate',
      toSnakeBody(payload),
    );
    return toCamelCase<StrategyValidateResult>(response.data);
  },
};
