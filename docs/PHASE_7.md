# Dokumentasi Phase 7 — Backtesting & Strategy Evaluation

## 1. Fungsi Modul
- `backend/app/backtesting/idx_rules.py`: Menerapkan fraksi harga resmi BEI (*tick size* Rp1/Rp2/Rp5/Rp10/Rp25), ukuran 1 lot = 100 lembar, biaya beli (0.15%), biaya jual + pajak PPh final BEI (0.25%), *half-spread*, *slippage*, *square-root market impact*, dan batas likuiditas (*partial fill* maksimal 10% volume bar).
- `backend/app/backtesting/engine.py`: Simulasi historis kronologis (*signal* di penutupan bar $t$, eksekusi di pembukaan bar $t+1$ — bebas *look-ahead bias*) dan melewati bar dengan volume 0 (suspensi). Mendukung strategi `TECHNICAL_CONSENSUS`, `MOMENTUM_BREAKOUT`, dan `ML_WALK_FORWARD` (*out-of-sample* murni). Menghitung Total Return, CAGR, Max Drawdown, Sharpe, Sortino, Calmar, Win Rate, Profit Factor, Turnover, dan total biaya transaksi.
- `backend/app/backtesting/overfitting.py`: Menghitung **Probability of Backtest Overfitting (PBO)** menggunakan metode **CSCV** (*Combinatorially Symmetric Cross-Validation*, Bailey et al. 2017) pada 6 blok kronologis (20 split) dan 8 varian parameter.
- `backend/app/api/v1/backtesting.py`: Endpoint REST `/api/v1/backtest/run`, `/runs`, dan `/runs/{run_id}`.
