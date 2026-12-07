/**
 * Strict TypeScript contracts matching FastAPI backend responses.
 */

import type { ChartPoint } from "@/components/CandlestickChart";
import type { EquityPoint } from "@/components/EquityCurveChart";

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  environment: string;
  timezone: string;
  server_time: string;
  data_mode: string;
  database: { status: string; dialect: string };
  cache: { status: string; backend: string };
}

export interface StockItem {
  ticker: string;
  exchange: string;
  company_name: string;
  sector: string | null;
  lot_size: number;
  is_active: boolean;
  is_suspended: boolean;
}

export interface StocksListResponse {
  count: number;
  stocks: StockItem[];
}

export interface QuoteTick {
  ticker: string;
  exchange_timestamp: string;
  received_at: string;
  latency_ms: number;
  last_price: number;
  open_price: number | null;
  high_price: number | null;
  low_price: number | null;
  prev_close: number | null;
  change: number | null;
  change_pct: number | null;
  volume: number;
  data_mode: string;
  provider_name: string;
  is_stale: boolean;
}

export interface TechnicalAnalysisResponse {
  ticker: string;
  timeframe: string;
  data_mode: string;
  bars_count: number;
  consensus: {
    signal: string;
    score: number;
    factors: string[];
    warnings: string[];
  };
  latest_indicators: Record<string, number | null>;
  volatility: {
    regime: string;
    percentile: number | null;
    hist_volatility: number | null;
    realized_volatility: number | null;
    garch_annualized_vol: number | null;
    atr: number | null;
    atr_pct: number | null;
    method?: string;
  };
  volume_anomaly: {
    latest_z_score: number | null;
    latest_rvol: number | null;
    volume_acceleration: number | null;
    current_flags: string[];
  };
  price_action: {
    support: number | null;
    resistance: number | null;
    breakout: boolean;
    breakdown: boolean;
    structure: string;
    patterns: string[];
    trend_reversal: string | null;
  };
  series: ChartPoint[];
}

export interface PredictionResponse {
  ticker: string;
  horizon: string;
  model_version: string;
  prediction_time: string;
  prob_bullish: number;
  prob_neutral: number;
  prob_bearish: number;
  expected_return: number;
  predicted_volatility: number;
  signal_label: string;
  confidence: number;
  top_factors: string[];
  data_mode: string;
}

export interface ScoreExplanation {
  factor: string;
  score: number;
  weight: number;
  impact_on_total: number;
}

export interface ScoreResponse {
  ticker: string;
  total_score: number;
  confidence_level: number;
  bullish_probability: number;
  bearish_probability: number;
  risk_classification: string;
  data_quality_score: number;
  category_scores: Record<string, number | null>;
  weights_used?: Record<string, number>;
  explanations: ScoreExplanation[];
}

export interface RiskResponse {
  ticker: string;
  estimated_risk_level: string;
  expected_downside_95_1d_pct: number;
  confidence_interval_1d_95_pct: [number, number];
  historical_max_drawdown_pct: number;
  current_drawdown_pct: number;
  atr_volatility_pct: number | null;
  overnight_gap_p95_pct: number;
  avg_daily_turnover_idr: number;
  data_uncertainty: string;
  dimensions: Record<string, string>;
  warnings: string[];
}

export interface ScreenerRow {
  ticker: string;
  company_name: string;
  sector: string | null;
  last_price: number;
  change_pct: number;
  volume: number;
  avg_turnover_idr: number;
  rvol: number;
  vol_z_score: number;
  hist_volatility: number;
  volatility_regime: string | null;
  excess_vs_ihsg_20d: number;
  breakout: boolean;
  breakdown: boolean;
  technical_signal: string;
  total_score: number;
  momentum_score: number;
  liquidity_score: number;
  risk_classification: string;
  data_mode: string;
}

export interface ScreenerResponse {
  category: string;
  exclude_illiquid: boolean;
  matched_count: number;
  excluded_count: number;
  results: ScreenerRow[];
}

export interface OverviewResponse {
  server_time_jkt: string;
  market_status: string;
  ihsg: { ticker: string; last_price: number; change_pct: number; data_mode: string } | null;
  market_breadth: {
    available: boolean;
    evaluated_stocks: number;
    advancing: number;
    declining: number;
    unchanged: number;
    advancing_ratio: number;
    above_sma20_count: number;
  };
  top_gainers: ScreenerRow[];
  top_losers: ScreenerRow[];
  most_active: ScreenerRow[];
}

export interface AlertItem {
  id: string;
  ticker: string;
  alert_type: string;
  severity: string;
  message: string;
  triggered_at: string;
  is_acknowledged: boolean;
  dispatched_channels: string;
}

export interface AlertsListResponse {
  count: number;
  alerts: AlertItem[];
}

export interface BacktestTradeItem {
  ticker?: string;
  entry_time: string;
  exit_time: string;
  entry_price: number;
  exit_price: number;
  lots: number;
  gross_pnl_idr?: number;
  transaction_cost_idr: number;
  net_pnl_idr: number;
  return_pct: number;
}

export interface BacktestResponse {
  run_id: string;
  ticker: string;
  strategy_name: string;
  start_date: string;
  end_date: string;
  initial_capital: number;
  final_equity: number;
  metrics: {
    total_return_pct: number;
    cagr_pct: number;
    max_drawdown_pct: number;
    sharpe_ratio: number;
    sortino_ratio: number;
    calmar_ratio: number;
    win_rate_pct: number;
    profit_factor: number;
    avg_profit_loss_idr: number;
    num_trades: number;
    total_tx_cost_idr: number;
    annual_turnover: number;
  };
  overfitting_analysis: {
    pbo_score: number | null;
    overfitting_risk: string;
    splits_evaluated?: number;
    oos_degradation_pct?: number | null;
  };
  equity_curve: (EquityPoint & { close?: number })[];
  trades: BacktestTradeItem[];
}

export interface SystemInfoResponse {
  app_name: string;
  version: string;
  default_exchange: string;
  default_currency: string;
  timezone: string;
  data_mode: string;
  supported_exchanges: string[];
  cost_tier: string;
}

export interface MonitoringLogItem {
  id: number;
  service_name: string;
  provider_name: string;
  status: string;
  latency_ms: number | null;
  missing_count: number;
  duplicate_count: number;
  error_message: string | null;
  logged_at: string;
}

export interface MonitoringLogsResponse {
  count: number;
  logs: MonitoringLogItem[];
}

export interface OrderFlowMetrics {
  best_bid: number;
  best_ask: number;
  mid_price: number;
  microprice: number;
  spread: number;
  spread_bps: number;
  total_bid_volume: number;
  total_ask_volume: number;
  order_book_imbalance: number;
  order_flow_imbalance: number | null;
  volume_delta: number;
  trade_intensity_per_sec: number;
  pressure_label: string;
}

export interface OrderFlowResponse {
  ticker: string;
  available: boolean;
  reason?: string;
  metrics: OrderFlowMetrics | null;
}

export interface RelativeStrengthResponse {
  ticker: string;
  sector: string | null;
  benchmark: string;
  stock_returns: Record<string, number | null>;
  benchmark_returns: Record<string, number | null>;
  excess_return_vs_ihsg: Record<string, number | null>;
  relative_strength_ratio: number | null;
  sector_peer_rank: {
    peers_count: number;
    sector_avg_20d_pct: number;
    excess_vs_sector_20d_pct: number;
    outperforms_peers_pct: number;
  } | null;
  historical_return_percentile_20d: number | null;
  driver_assessment: string;
}

export interface FundamentalResponse {
  ticker: string;
  sector: string | null;
  available: boolean;
  fundamental_score: number;
  health_rating: string;
  latest: {
    period_end: string;
    published_at: string;
    revenue: number | null;
    net_income: number | null;
    ebitda: number | null;
    ocf: number | null;
    fcf: number | null;
    eps: number | null;
    roe: number | null;
    roa: number | null;
    der: number | null;
    current_ratio: number | null;
    per: number | null;
    pbv: number | null;
    dividend_yield: number | null;
  } | null;
  growth: {
    revenue_yoy_pct: number | null;
    net_income_yoy_pct: number | null;
  };
  margins: {
    gross_margin_pct: number | null;
    operating_margin_pct: number | null;
    net_margin_pct: number | null;
  };
  peer_comparison: {
    peers_count: number;
    sector_median_roe: number | null;
    sector_median_per: number | null;
    sector_median_pbv: number | null;
  } | null;
  highlights: string[];
  corporate_actions: {
    action_type: string;
    ex_date: string;
    ratio_or_amount: number;
    description: string | null;
  }[];
}

export interface MacroIndicatorItem {
  indicator_code: string;
  value: number;
  timestamp: string;
  published_at: string;
  source: string;
  data_mode: string;
}

export interface MacroIndicatorsResponse {
  count: number;
  indicators: MacroIndicatorItem[];
}

export interface MacroSensitivityResponse {
  ticker: string;
  sector: string | null;
  available: boolean;
  sector_key_drivers: string[];
  sensitivities: {
    indicator: string;
    latest_value: number;
    correlation: number;
    beta: number;
    observations: number;
    direction: string;
  }[];
  note?: string;
}

export interface NewsArticleItem {
  id: string;
  published_at: string;
  source: string;
  title: string;
  url: string;
  sentiment_label: string;
  sentiment_score: number;
  confidence: number;
  event_type: string;
  impact_score: number;
  is_viral_repost: boolean;
  relevance_score: number | null;
  tickers: { ticker: string; relevance: number }[];
}

export interface NewsListResponse {
  count: number;
  articles: NewsArticleItem[];
}

export interface ModelEvaluationItem {
  model_name: string;
  accuracy: number;
  precision_macro: number;
  recall_macro: number;
  f1_macro: number;
  roc_auc_ovr: number | null;
  brier_score: number;
  mae: number;
  rmse: number;
  directional_accuracy: number;
  ensemble_weight: number;
  is_eligible: boolean;
  trained_at: string;
}

export interface ModelEvaluationsResponse {
  ticker: string;
  horizon: string;
  model_version: string | null;
  evaluations: ModelEvaluationItem[];
}
