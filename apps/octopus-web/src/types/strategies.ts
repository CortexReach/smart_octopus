export interface StrategyItem {
  name: string;
  displayName: string;
  description: string;
  category: string;
  usage: string;
  coreRules: number[];
  requiredTools: string[];
  aliases: string[];
  marketRegimes: string[];
  builtin: boolean;
  editable: boolean;
}

export interface StrategyDetail extends StrategyItem {
  instructions: string;
}

/** App-side editor payload using camelCase fields. */
export interface StrategyWritePayload {
  name: string;
  displayName: string;
  description: string;
  category: string;
  usage: string;
  coreRules: number[];
  requiredTools: string[];
  aliases: string[];
  marketRegimes: string[];
  instructions: string;
}

export interface StrategyValidateResult {
  valid: boolean;
  errors: string[];
}
