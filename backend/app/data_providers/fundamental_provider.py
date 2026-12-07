"""Free fundamental & corporate action provider using yfinance."""

import asyncio
from datetime import date, datetime, timedelta
import logging
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from app.data_providers.yfinance_adapter import YFinanceAdapter

logger = logging.getLogger("idx_intelligence.fundamental_provider")
JKT_TZ = ZoneInfo("Asia/Jakarta")


def _safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def _pick_row(df, candidates: List[str], col) -> Optional[float]:
    if df is None or df.empty or col not in df.columns:
        return None
    for name in candidates:
        if name in df.index:
            return _safe_float(df.loc[name, col])
    return None


class YFinanceFundamentalProvider:
    """Fetches annual/quarterly financial statements and corporate actions via yfinance."""

    def __init__(self) -> None:
        self._yf = YFinanceAdapter()

    def _fetch_sync(self, yf_symbol: str) -> Dict[str, Any]:
        import yfinance as yf

        t = yf.Ticker(yf_symbol)
        info = {}
        try:
            info = t.info or {}
        except Exception as exc:
            logger.debug("Info unavailable for %s: %s", yf_symbol, exc)

        return {
            "info": info,
            "income_stmt": getattr(t, "income_stmt", None),
            "balance_sheet": getattr(t, "balance_sheet", None),
            "cashflow": getattr(t, "cashflow", None),
            "dividends": getattr(t, "dividends", None),
            "splits": getattr(t, "splits", None),
        }

    async def fetch_fundamentals_and_actions(self, ticker: str) -> Dict[str, Any]:
        """Return parsed fundamental records and corporate actions for an IDX ticker."""
        clean = ticker.strip().upper()
        yf_symbol = self._yf.normalize_ticker(clean)
        raw = await asyncio.to_thread(self._fetch_sync, yf_symbol)

        info = raw["info"]
        inc = raw["income_stmt"]
        bs = raw["balance_sheet"]
        cf = raw["cashflow"]

        records: List[Dict[str, Any]] = []
        cols = list(inc.columns) if inc is not None and not inc.empty else []

        for idx, col in enumerate(cols[:4]):
            period_dt = col.date() if hasattr(col, "date") else date.today()
            # Conservative filing lag (+90 days after fiscal period end) when exact filing date is absent
            pub_dt = datetime.combine(period_dt + timedelta(days=90), datetime.min.time(), tzinfo=JKT_TZ)

            rev = _pick_row(inc, ["Total Revenue", "Operating Revenue", "Revenue"], col)
            ni = _pick_row(inc, ["Net Income", "Net Income Common Stockholders"], col)
            op_inc = _pick_row(inc, ["Operating Income", "Total Operating Income As Reported"], col)
            gp = _pick_row(inc, ["Gross Profit"], col)
            ebitda = _pick_row(inc, ["EBITDA", "Normalized EBITDA"], col)

            assets = _pick_row(bs, ["Total Assets"], col)
            liab = _pick_row(bs, ["Total Liabilities Net Minority Interest", "Total Debt"], col)
            equity = _pick_row(bs, ["Stockholders Equity", "Total Equity Gross Minority Interest"], col)
            curr_assets = _pick_row(bs, ["Current Assets"], col)
            curr_liab = _pick_row(bs, ["Current Liabilities"], col)

            ocf = _pick_row(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"], col)
            fcf = _pick_row(cf, ["Free Cash Flow"], col)

            roe = (ni / equity) if (ni is not None and equity and equity > 0) else None
            roa = (ni / assets) if (ni is not None and assets and assets > 0) else None
            der = (liab / equity) if (liab is not None and equity and equity > 0) else None
            curr_ratio = (curr_assets / curr_liab) if (curr_assets is not None and curr_liab and curr_liab > 0) else None

            records.append(
                {
                    "ticker": clean,
                    "period_end": period_dt,
                    "published_at": pub_dt,
                    "period_type": "FY",
                    "revenue": rev,
                    "net_income": ni,
                    "operating_income": op_inc,
                    "gross_profit": gp,
                    "ebitda": ebitda,
                    "total_assets": assets,
                    "total_liabilities": liab,
                    "total_equity": equity,
                    "ocf": ocf,
                    "fcf": fcf,
                    "eps": _safe_float(info.get("trailingEps")) if idx == 0 else None,
                    "roe": round(roe, 4) if roe is not None else _safe_float(info.get("returnOnEquity")) if idx == 0 else None,
                    "roa": round(roa, 4) if roa is not None else _safe_float(info.get("returnOnAssets")) if idx == 0 else None,
                    "der": round(der, 4) if der is not None else None,
                    "current_ratio": round(curr_ratio, 4) if curr_ratio is not None else None,
                    "per": _safe_float(info.get("trailingPE")) if idx == 0 else None,
                    "pbv": _safe_float(info.get("priceToBook")) if idx == 0 else None,
                    "dividend_yield": _safe_float(info.get("dividendYield")) if idx == 0 else None,
                    "source": "yfinance",
                }
            )

        actions: List[Dict[str, Any]] = []
        divs = raw["dividends"]
        if divs is not None and len(divs) > 0:
            for ts, amt in divs.tail(10).items():
                ex_dt = ts.date() if hasattr(ts, "date") else date.today()
                actions.append(
                    {
                        "ticker": clean,
                        "action_type": "DIVIDEND",
                        "announcement_date": None,
                        "ex_date": ex_dt,
                        "ratio_or_amount": float(amt),
                        "description": f"Cash dividend {float(amt):.2f}",
                    }
                )

        splits = raw["splits"]
        if splits is not None and len(splits) > 0:
            for ts, ratio in splits.tail(5).items():
                ex_dt = ts.date() if hasattr(ts, "date") else date.today()
                actions.append(
                    {
                        "ticker": clean,
                        "action_type": "SPLIT",
                        "announcement_date": None,
                        "ex_date": ex_dt,
                        "ratio_or_amount": float(ratio),
                        "description": f"Stock split ratio {float(ratio):.4f}",
                    }
                )

        return {"fundamentals": records, "corporate_actions": actions}
