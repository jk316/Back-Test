"""CLI 入口：运行回测，输出结果到文件"""

import matplotlib
matplotlib.use("Agg")  # 无 GUI 后端，直接写入文件

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np

from data import fetch_data, compute_indicators
from backtest import generate_signals, run_backtest

# ========== 参数配置 ==========
TICKER = "TSLA"
START = "2020-01-01"
END = "2024-12-31"
INITIAL_CAPITAL = 100_000
MAX_POSITION_PCT = 0.5
TAKE_PROFIT_PCT = 0.15
OBSERVE_DAYS = 2

# ========== 数据 & 回测 ==========
df = fetch_data(TICKER, START, END)
df = compute_indicators(df)
df = generate_signals(df)

result = run_backtest(
    df,
    initial_capital=INITIAL_CAPITAL,
    max_position_pct=MAX_POSITION_PCT,
    take_profit_pct=TAKE_PROFIT_PCT,
    observe_days=OBSERVE_DAYS,
)

trades = result["trades"]
equity = result["equity_curve"]

# ========== 输出 trades.csv ==========
records = []
for t in trades:
    entry_p = t.entry_price
    exit_p = t.exit_price if t.exit_price else float("nan")
    pnl_pct = (exit_p - entry_p) / entry_p * 100 if t.exit_price else float("nan")
    records.append({
        "buy_date": t.entry_date.strftime("%Y-%m-%d"),
        "sell_date": t.exit_date.strftime("%Y-%m-%d") if t.exit_date else "",
        "buy_price": round(entry_p, 2),
        "sell_price": round(exit_p, 2) if t.exit_price else "",
        "shares": t.shares,
        "signal": t.signal_type,
        "exit_reason": t.exit_reason,
        "pnl_pct": round(pnl_pct, 2),
    })

import pandas as pd
trades_df = pd.DataFrame(records)
trades_df.to_csv("trades.csv", index=False, encoding="utf-8-sig")
print(f"[OK] trades.csv 已生成，共 {len(trades)} 笔交易")

# ========== 输出 equity_curve.png ==========
fig, (ax1, ax2) = plt.subplots(2, 1, height_ratios=[3, 1], figsize=(14, 8), dpi=120)

ax1.plot(equity["Date"], equity["Equity"], color="#1f77b4", linewidth=1.2, label="Strategy Equity")
ax1.axhline(y=INITIAL_CAPITAL, color="gray", linestyle="--", alpha=0.5, label="Initial Capital")

for t in trades:
    mask = equity["Date"] == t.entry_date
    if mask.any():
        ax1.scatter(t.entry_date, equity.loc[mask, "Equity"].values[0],
                    marker="^", color="green", s=60, zorder=5)
    if t.exit_date and t.exit_reason != "end_of_period":
        mask_exit = equity["Date"] == t.exit_date
        if mask_exit.any():
            ax1.scatter(t.exit_date, equity.loc[mask_exit, "Equity"].values[0],
                        marker="v", color="red", s=60, zorder=5)

ax1.legend(loc="upper left")
ax1.set_ylabel("Equity ($)")
ax1.set_title(f"{TICKER} Volume-Price MA Strategy Backtest")
ax1.grid(True, alpha=0.3)

peak = equity["Equity"].expanding().max()
drawdown = (equity["Equity"] - peak) / peak * 100
ax2.fill_between(equity["Date"], drawdown, 0, color="red", alpha=0.3)
ax2.plot(equity["Date"], drawdown, color="red", linewidth=0.8)
ax2.set_ylabel("Drawdown (%)")
ax2.set_xlabel("Date")
ax2.grid(True, alpha=0.3)

fig.tight_layout()
fig.savefig("equity_curve.png", dpi=120, bbox_inches="tight")
plt.close(fig)
print(f"[OK] equity_curve.png 已生成")

# ========== 控制台绩效 ==========
print()
print(f"  Ticker:             {TICKER}")
print(f"  数据范围:           {df.index[0].date()} ~ {df.index[-1].date()}")
print(f"  初始资金:           ${result['initial_capital']:,.0f}")
print(f"  最终权益:           ${result['final_equity']:,.0f}")
print(f"  总收益率:           {result['total_return']:.2%}")
print(f"  基准收益 (B&H):     {result['benchmark_return']:.2%}")
print(f"  夏普比率:           {result['sharpe_ratio']:.2f}")
print(f"  最大回撤:           {result['max_drawdown']:.2%}")
print(f"  胜率:               {result['win_rate']:.2%}")
print(f"  交易次数:           {result['total_trades']}")
