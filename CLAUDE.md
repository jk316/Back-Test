# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

- Run backtest: `uv run python main.py`
- Verify imports: `python -c "from data import fetch_data, compute_indicators; from backtest import generate_signals, run_backtest"`

## Architecture

A single-stock backtesting system for a volume-price MA strategy, structured in three modules:

**`data.py`** — Data layer. `fetch_data()` tries yfinance first, caches results as CSV in `cache/`, falls back to synthetic OHLCV data for offline testing. `compute_indicators()` adds MA20, MA60, turnover MA20, and shifted columns used for signal generation.

**`backtest.py`** — Strategy engine. `generate_signals()` produces two boolean buy signals:
- **Breakout**: close crosses above MA20 with MA20 ≥ MA60, turnover > 2x average, previous close below MA20
- **Pullback**: close within 0.5% of MA20, turnover < 0.5x average, close well above daily low (lower shadow)

`run_backtest()` runs a day-by-day loop with position sizing (max 50% of capital per trade), a take-profit at +15%, and a smart stop-loss that distinguishes volume-confirmed breakdowns from low-volume "fake breakdowns" using an observation period. Returns trades list, equity curve, and performance metrics (Sharpe, max drawdown, win rate, benchmark return).

**`main.py`** — CLI entry point. Configures ticker, date range, capital, and strategy parameters at the top, runs the pipeline, outputs `trades.csv` and `equity_curve.png`.

## Key details

- Python 3.13, managed with `uv`. Dependencies: pandas, numpy, matplotlib, yfinance.
- Turnover rate (换手率) is computed from `Volume / sharesOutstanding * 100` when yfinance provides shares outstanding; otherwise falls back to `NaN` (signals depending on it will be `False`).
- The backtest uses `matplotlib.use("Agg")` for headless chart output.
- Synthetic data uses a fixed seed per ticker for reproducibility.
