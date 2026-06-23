export interface PaperPosition {
  code: string;
  qty: number;
  avgCost: number;
  strategy: string | null;
  lastMark: number | null;
  unrealized: number | null;
}

export interface PaperPortfolio {
  cash: number;
  initialCash: number;
  positions: PaperPosition[];
  trades: Record<string, unknown>[];
  totalUnrealized: number | null;
  markedAt: string | null;
}

export interface CalibrationBucket {
  label: string;
  low: number;
  high: number;
  count: number;
  hits: number | null;
  hitRate: number | null;
}

export interface Calibration {
  count: number;
  buckets: CalibrationBucket[];
  scored: boolean;
}

export interface CopilotReport {
  name: string;
  content: string;
}

export interface CopilotReports {
  dates: string[];
  date: string | null;
  reports: CopilotReport[];
}
