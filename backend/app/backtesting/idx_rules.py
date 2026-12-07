"""IDX (BEI) realistic execution rules: tick size, lot size, fees, tax, spread, slippage, and impact."""

import math
from pydantic import BaseModel, Field


IDX_LOT_SIZE = 100


class BacktestCostConfig(BaseModel):
    """Configurable transaction cost and execution constraints for IDX."""

    initial_capital_idr: float = Field(default=100_000_000.0, gt=0)
    buy_fee_rate: float = Field(default=0.0015, ge=0)          # 0.15% broker buy fee
    sell_fee_and_tax_rate: float = Field(default=0.0025, ge=0) # 0.15% broker + 0.10% PPh final
    half_spread_rate: float = Field(default=0.0010, ge=0)      # ~10 bps half-spread
    slippage_rate: float = Field(default=0.0010, ge=0)         # ~10 bps base slippage
    market_impact_coeff: float = Field(default=0.05, ge=0)     # sqrt(order_val / turnover) impact
    max_volume_participation: float = Field(default=0.10, gt=0, le=1.0)  # partial fill cap 10% bar vol
    position_size_pct: float = Field(default=0.95, gt=0, le=1.0)


def get_idx_tick_size(price: float) -> float:
    """Return official IDX price fraction (fraksi harga) based on price tier."""
    if price < 200:
        return 1.0
    if price < 500:
        return 2.0
    if price < 2000:
        return 5.0
    if price < 5000:
        return 10.0
    return 25.0


def snap_to_idx_tick(price: float, side: str = "BUY") -> float:
    """Snap execution price to valid IDX tick fraction (conservative against trader)."""
    tick = get_idx_tick_size(price)
    if side.upper() == "BUY":
        return math.ceil(price / tick) * tick
    return max(50.0, math.floor(price / tick) * tick)


def compute_execution_price(
    raw_price: float,
    side: str,
    order_value_idr: float,
    bar_turnover_idr: float,
    cfg: BacktestCostConfig,
) -> float:
    """Apply half-spread, slippage, square-root market impact, and snap to IDX tick."""
    participation_ratio = (order_value_idr / max(bar_turnover_idr, 1.0))
    impact_rate = cfg.market_impact_coeff * math.sqrt(max(0.0, participation_ratio))
    total_adverse_rate = cfg.half_spread_rate + cfg.slippage_rate + min(impact_rate, 0.02)

    if side.upper() == "BUY":
        eff = raw_price * (1.0 + total_adverse_rate)
    else:
        eff = raw_price * (1.0 - total_adverse_rate)
    return snap_to_idx_tick(eff, side=side)


def compute_affordable_lots(
    available_cash_idr: float,
    exec_buy_price: float,
    bar_volume_shares: int,
    cfg: BacktestCostConfig,
) -> int:
    """Calculate integer IDX lots (100 shares/lot) respecting cash, fees, and liquidity cap."""
    if exec_buy_price <= 0 or bar_volume_shares <= 0:
        return 0
    budget = available_cash_idr * cfg.position_size_pct
    cost_per_lot = exec_buy_price * IDX_LOT_SIZE * (1.0 + cfg.buy_fee_rate)
    lots_by_cash = int(budget // cost_per_lot)

    # Partial fill cap based on bar volume participation
    max_shares_liquid = int(bar_volume_shares * cfg.max_volume_participation)
    lots_by_liquidity = max_shares_liquid // IDX_LOT_SIZE
    return max(0, min(lots_by_cash, lots_by_liquidity))
