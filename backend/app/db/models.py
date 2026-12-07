"""Database models for market data, fundamentals, macro, news, and monitoring."""

from datetime import date, datetime
import uuid
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy models."""


class Stock(Base):
    """Master table for listed equities (IDX primary, extensible to global)."""

    __tablename__ = "stocks"

    ticker: Mapped[str] = mapped_column(String(16), primary_key=True)
    exchange: Mapped[str] = mapped_column(String(10), default="IDX", nullable=False)
    company_name: Mapped[str] = mapped_column(Text, nullable=False)
    sector: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subsector: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lot_size: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    listed_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class MarketOHLCV(Base):
    """Time-series OHLCV candles with explicit adjusted/unadjusted & data_mode flags."""

    __tablename__ = "market_ohlcv"

    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    ticker: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ticker"), primary_key=True)
    timeframe: Mapped[str] = mapped_column(String(8), primary_key=True)

    open: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    high: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    low: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    close: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    adj_close: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    volume: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    value: Mapped[float | None] = mapped_column(Numeric(20, 2), nullable=True)
    frequency: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vwap: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)

    is_adjusted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    data_mode: Mapped[str] = mapped_column(String(16), default="DELAYED", nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_market_ohlcv_ticker_tf_ts", "ticker", "timeframe", "timestamp"),
    )


class SystemMonitoringLog(Base):
    """Audit log for provider health, feed latency, and data quality checks."""

    __tablename__ = "system_monitoring_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_name: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    latency_ms: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    missing_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FundamentalRecord(Base):
    """Quarterly/Annual financial statement metrics with explicit published_at timestamp."""

    __tablename__ = "fundamentals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ticker"), nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_type: Mapped[str] = mapped_column(String(8), default="FY", nullable=False)

    revenue: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)
    net_income: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)
    operating_income: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)
    gross_profit: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)
    ebitda: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)
    total_assets: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)
    total_liabilities: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)
    total_equity: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)
    ocf: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)
    fcf: Mapped[float | None] = mapped_column(Numeric(22, 2), nullable=True)

    eps: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    roe: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    roa: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    der: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    current_ratio: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    per: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    pbv: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    dividend_yield: Mapped[float | None] = mapped_column(Numeric(12, 4), nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="yfinance", nullable=False)

    __table_args__ = (
        Index("ix_fundamentals_ticker_pub", "ticker", "published_at"),
    )


class CorporateAction(Base):
    """Corporate actions such as dividends, stock splits, rights issues, and suspensions."""

    __tablename__ = "corporate_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ticker"), nullable=False)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False)
    announcement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    ratio_or_amount: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_corp_actions_ticker_ex", "ticker", "ex_date"),
    )


class MacroIndicator(Base):
    """Macroeconomic & commodity series with publication timestamp to avoid look-ahead bias."""

    __tablename__ = "macro_indicators"

    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    indicator_code: Mapped[str] = mapped_column(String(32), primary_key=True)
    value: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    data_mode: Mapped[str] = mapped_column(String(16), default="DELAYED", nullable=False)


class NewsArticle(Base):
    """Deduplicated news articles with NLP sentiment, event classification, and viral flag."""

    __tablename__ = "news_articles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    url_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    sentiment_label: Mapped[str] = mapped_column(String(16), nullable=False)
    sentiment_score: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    confidence: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), default="GENERAL", nullable=False)
    impact_score: Mapped[float] = mapped_column(Numeric(6, 4), default=0.0, nullable=False)
    is_viral_repost: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        Index("ix_news_pub_at", "published_at"),
        Index("ix_news_content_hash", "content_hash"),
    )


class NewsTickerMap(Base):
    """Many-to-many mapping between news articles and identified IDX tickers with relevance."""

    __tablename__ = "news_ticker_map"

    news_id: Mapped[str] = mapped_column(String(36), ForeignKey("news_articles.id"), primary_key=True)
    ticker: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ticker"), primary_key=True)
    relevance_score: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)


class MLModelEvaluation(Base):
    """Out-of-sample walk-forward evaluation metrics and calibrated ensemble weights."""

    __tablename__ = "ml_model_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ticker"), nullable=False)
    horizon: Mapped[str] = mapped_column(String(8), nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)

    accuracy: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    precision_macro: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    recall_macro: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    f1_macro: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    roc_auc_ovr: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    brier_score: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    mae: Mapped[float] = mapped_column(Numeric(10, 6), nullable=False)
    rmse: Mapped[float] = mapped_column(Numeric(10, 6), nullable=False)
    directional_accuracy: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)

    ensemble_weight: Mapped[float] = mapped_column(Numeric(6, 4), default=0.0, nullable=False)
    is_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_ml_eval_ticker_horizon", "ticker", "horizon", "trained_at"),
    )


class MLPrediction(Base):
    """Multi-horizon stock movement predictions generated by calibrated ensemble."""

    __tablename__ = "ml_predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ticker: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ticker"), nullable=False)
    prediction_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    horizon: Mapped[str] = mapped_column(String(8), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)

    prob_bullish: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    prob_neutral: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    prob_bearish: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    expected_return: Mapped[float] = mapped_column(Numeric(10, 6), nullable=False)
    predicted_volatility: Mapped[float] = mapped_column(Numeric(10, 6), nullable=False)
    signal_label: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    top_factors_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    data_mode: Mapped[str] = mapped_column(String(16), default="HISTORICAL", nullable=False)

    __table_args__ = (
        Index("ix_ml_pred_ticker_h_time", "ticker", "horizon", "prediction_time"),
    )


class StockScore(Base):
    """Comprehensive 10-category calibrated stock analysis score."""

    __tablename__ = "stock_scores"

    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    ticker: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ticker"), primary_key=True)

    technical_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    momentum_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    volume_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    liquidity_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    orderflow_score: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    fundamental_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    sentiment_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    market_condition_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    volatility_risk_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    ai_prediction_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)

    total_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    confidence_level: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    bullish_probability: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    bearish_probability: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    risk_classification: Mapped[str] = mapped_column(String(16), nullable=False)
    data_quality_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    explanations_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)


class AlertEvent(Base):
    """Automated market, anomaly, sentiment, AI, and stale-data alerts."""

    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ticker: Mapped[str] = mapped_column(String(16), nullable=False)
    alert_type: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dispatched_channels: Mapped[str] = mapped_column(String(64), default="DASHBOARD", nullable=False)

    __table_args__ = (
        Index("ix_alerts_ticker_time", "ticker", "triggered_at"),
    )


class BacktestRun(Base):
    """Persisted backtest simulation summary with IDX transaction costs & PBO overfitting metric."""

    __tablename__ = "backtest_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ticker: Mapped[str] = mapped_column(String(16), ForeignKey("stocks.ticker"), nullable=False)
    strategy_name: Mapped[str] = mapped_column(String(64), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    initial_capital: Mapped[float] = mapped_column(Numeric(20, 2), nullable=False)
    final_equity: Mapped[float] = mapped_column(Numeric(20, 2), nullable=False)

    total_return_pct: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    cagr_pct: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    max_drawdown_pct: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    sharpe_ratio: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    sortino_ratio: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    calmar_ratio: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    win_rate_pct: Mapped[float] = mapped_column(Numeric(8, 4), nullable=False)
    profit_factor: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    num_trades: Mapped[int] = mapped_column(Integer, nullable=False)
    total_tx_cost_idr: Mapped[float] = mapped_column(Numeric(18, 2), nullable=False)
    annual_turnover: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    pbo_score: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)

    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    equity_curve_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class BacktestTrade(Base):
    """Individual executed trade inside a backtest simulation."""

    __tablename__ = "backtest_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("backtest_runs.id"), nullable=False)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False)
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exit_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    entry_price: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    exit_price: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    lots: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_pnl_idr: Mapped[float] = mapped_column(Numeric(18, 2), nullable=False)
    transaction_cost_idr: Mapped[float] = mapped_column(Numeric(18, 2), nullable=False)
    net_pnl_idr: Mapped[float] = mapped_column(Numeric(18, 2), nullable=False)
    return_pct: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)

    __table_args__ = (
        Index("ix_bt_trades_run", "run_id"),
    )
