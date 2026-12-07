"""Fundamental analysis engine: growth, margins, financial health, and sector peer comparison."""

from typing import Any, Dict, List, Optional
import numpy as np


def _pct_growth(curr: Optional[float], prev: Optional[float]) -> Optional[float]:
    if curr is None or prev is None or prev == 0:
        return None
    return round((curr - prev) / abs(prev) * 100.0, 2)


def analyze_fundamentals(
    records: List[Dict[str, Any]],
    sector_peers: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Evaluate profitability, growth, leverage, cash flow quality, and sector peer rank."""
    if not records:
        return {
            "available": False,
            "fundamental_score": 50.0,
            "health_rating": "NO_DATA",
            "latest": None,
            "growth": {},
            "margins": {},
            "peer_comparison": None,
            "highlights": ["Belum ada data laporan keuangan tersimpan."],
        }

    # Sort descending by period_end
    ordered = sorted(records, key=lambda r: r["period_end"], reverse=True)
    latest = ordered[0]
    prev = ordered[1] if len(ordered) >= 2 else None

    rev = latest.get("revenue")
    ni = latest.get("net_income")
    op_inc = latest.get("operating_income")
    gp = latest.get("gross_profit")
    ocf = latest.get("ocf")
    fcf = latest.get("fcf")

    growth = {
        "revenue_yoy_pct": _pct_growth(rev, prev.get("revenue")) if prev else None,
        "net_income_yoy_pct": _pct_growth(ni, prev.get("net_income")) if prev else None,
    }

    margins = {
        "gross_margin_pct": round(gp / rev * 100.0, 2) if (gp is not None and rev and rev > 0) else None,
        "operating_margin_pct": round(op_inc / rev * 100.0, 2) if (op_inc is not None and rev and rev > 0) else None,
        "net_margin_pct": round(ni / rev * 100.0, 2) if (ni is not None and rev and rev > 0) else None,
    }

    score = 0.0
    max_pts = 0.0
    highlights: List[str] = []

    roe = latest.get("roe")
    if roe is not None:
        max_pts += 25.0
        if roe >= 0.15:
            score += 25.0
            highlights.append(f"ROE kuat ({roe * 100:.1f}%)")
        elif roe >= 0.08:
            score += 16.0
        elif roe > 0:
            score += 8.0

    der = latest.get("der")
    if der is not None:
        max_pts += 20.0
        if der <= 1.0:
            score += 20.0
            highlights.append(f"Struktur utang sehat (DER={der:.2f}x)")
        elif der <= 2.5:
            score += 12.0
        else:
            score += 4.0
            highlights.append(f"Leverage tinggi (DER={der:.2f}x)")

    if growth["revenue_yoy_pct"] is not None:
        max_pts += 15.0
        if growth["revenue_yoy_pct"] >= 10:
            score += 15.0
            highlights.append(f"Pertumbuhan pendapatan +{growth['revenue_yoy_pct']}%")
        elif growth["revenue_yoy_pct"] > 0:
            score += 10.0

    if growth["net_income_yoy_pct"] is not None:
        max_pts += 15.0
        if growth["net_income_yoy_pct"] >= 10:
            score += 15.0
            highlights.append(f"Pertumbuhan laba bersih +{growth['net_income_yoy_pct']}%")
        elif growth["net_income_yoy_pct"] > 0:
            score += 10.0

    if ocf is not None and ni is not None:
        max_pts += 15.0
        if ocf > 0 and (ni <= 0 or ocf >= 0.8 * ni):
            score += 15.0
            highlights.append("Arus kas operasi (OCF) mendukung laba")
        elif ocf > 0:
            score += 8.0

    if fcf is not None:
        max_pts += 10.0
        if fcf > 0:
            score += 10.0

    final_score = round((score / max_pts) * 100.0, 2) if max_pts > 0 else 50.0
    if final_score >= 75:
        rating = "STRONG"
    elif final_score >= 55:
        rating = "HEALTHY"
    elif final_score >= 35:
        rating = "MODERATE"
    else:
        rating = "WEAK"

    peer_comp = None
    if sector_peers:
        roes = [p["roe"] for p in sector_peers if p.get("roe") is not None]
        pers = [p["per"] for p in sector_peers if p.get("per") is not None and p["per"] > 0]
        pbvs = [p["pbv"] for p in sector_peers if p.get("pbv") is not None and p["pbv"] > 0]
        peer_comp = {
            "peers_count": len(sector_peers),
            "sector_median_roe": round(float(np.median(roes)), 4) if roes else None,
            "sector_median_per": round(float(np.median(pers)), 2) if pers else None,
            "sector_median_pbv": round(float(np.median(pbvs)), 2) if pbvs else None,
        }

    return {
        "available": True,
        "fundamental_score": final_score,
        "health_rating": rating,
        "latest": {
            "period_end": str(latest["period_end"]),
            "published_at": latest["published_at"].isoformat()
            if hasattr(latest["published_at"], "isoformat")
            else str(latest["published_at"]),
            "revenue": rev,
            "net_income": ni,
            "ebitda": latest.get("ebitda"),
            "ocf": ocf,
            "fcf": fcf,
            "eps": latest.get("eps"),
            "roe": roe,
            "roa": latest.get("roa"),
            "der": der,
            "current_ratio": latest.get("current_ratio"),
            "per": latest.get("per"),
            "pbv": latest.get("pbv"),
            "dividend_yield": latest.get("dividend_yield"),
        },
        "growth": growth,
        "margins": margins,
        "peer_comparison": peer_comp,
        "highlights": highlights,
    }
