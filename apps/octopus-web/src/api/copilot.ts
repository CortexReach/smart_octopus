import apiClient from './index';
import { toCamelCase } from './utils';
import type { Calibration, CopilotReports, PaperPortfolio } from '../types/copilot';

export const copilotApi = {
  getPortfolio: async (): Promise<PaperPortfolio> => {
    const response = await apiClient.get<Record<string, unknown>>('/api/v1/copilot/portfolio');
    return toCamelCase<PaperPortfolio>(response.data);
  },

  getCalibration: async (): Promise<Calibration> => {
    const response = await apiClient.get<Record<string, unknown>>(
      '/api/v1/copilot/journal/calibration',
    );
    return toCamelCase<Calibration>(response.data);
  },

  getReports: async (date?: string): Promise<CopilotReports> => {
    const response = await apiClient.get<Record<string, unknown>>('/api/v1/copilot/reports', {
      params: date ? { date } : {},
    });
    return toCamelCase<CopilotReports>(response.data);
  },
};
