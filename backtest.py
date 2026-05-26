"""回测引擎：信号生成 + 逐日回测循环"""

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd


@dataclass
class Trade:
    entry_date: pd.Timestamp
    exit_date: Optional[pd.Timestamp] = None
    entry_price: float = 0.0
    exit_price: Optional[float] = None
    shares: int = 0
    signal_type: str = ""  # breakout / pullback
    exit_reason: str = ""  # take_profit / stop_loss / end_of_period


def generate_signals(df: pd.DataFrame) -> pd.DataFrame:
    """生成买入信号和止损子条件"""
    df = df.copy()

    # 场景一：低位放量突破
    df["Buy_Breakout"] = (
        (df["Close"] > df["MA20"])
        & (df["MA20"] >= df["MA60"])
        & (df["Turnover_Rate"] > df["Turnover_MA20"] * 1.5)
        & (
            (df["Close_Shift1"] <= df["MA20_Shift1"])
            | ((df["Close_Shift1"] > df["MA20_Shift1"]) & (df["Close_Shift1"] <= df["MA20_Shift1"] * 1.02))
        )
    )

    # 场景二：缩量回踩企稳
    df["Buy_Pullback"] = (
        (abs(df["Close"] - df["MA20"]) <= df["MA20"] * 0.005)
        & (df["Turnover_Rate"] < df["Turnover_MA20"] * 0.5)
        & (df["Close"] >= df["Low"] + (df["Close"] - df["Low"]) * 0.3)
    )

    df["Buy_Signal"] = df["Buy_Breakout"] | df["Buy_Pullback"]

    # 止损子条件
    df["Below_MA20_5pct"] = df["Close"] < df["MA20"] * 0.95
    df["Below_MA20_10pct"] = df["Close"] < df["MA20"] * 0.90
    df["Volume_Surge"] = df["Turnover_Rate"] > df["Turnover_MA20"] * 1.5

    return df


def run_backtest(
    df: pd.DataFrame,
    initial_capital: float = 100_000,
    max_position_pct: float = 0.5,
    take_profit_pct: float = 0.15,
    observe_days: int = 2,
) -> dict:
    """执行逐日回测"""

    cash = initial_capital
    shares = 0.0
    total_invested = 0.0
    max_investment = initial_capital * max_position_pct

    trades: list[Trade] = []
    equity: list[dict] = []

    in_position = False
    observing = False
    obs_count = 0
    current_trade: Optional[Trade] = None

    n = len(df)

    for i in range(n):
        row = df.iloc[i]
        date = df.index[i]
        close = float(row["Close"])
        ma20 = float(row["MA20"])

        total_value = cash + shares * close
        equity.append({"Date": date, "Equity": total_value})

        if pd.isna(ma20):
            continue

        # ─── 止损子条件 ───
        below_5 = bool(row["Below_MA20_5pct"])
        below_10 = bool(row["Below_MA20_10pct"])
        volume_surge = bool(row["Volume_Surge"])

        if in_position:
            avg_cost = total_invested / shares if shares > 0 else 0.0
            profit_pct = (close - avg_cost) / avg_cost if avg_cost > 0 else 0.0

            # 止盈
            if profit_pct >= take_profit_pct:
                cash += shares * close
                current_trade.exit_date = date
                current_trade.exit_price = close
                current_trade.exit_reason = "take_profit"
                trades.append(current_trade)
                shares, total_invested = 0.0, 0.0
                in_position, observing, obs_count = False, False, 0
                current_trade = None
                continue

            if observing:
                obs_count += 1
                # 观察期间：放量 or 极端破位 or 回升至5%以上 → 退出观察
                if below_10 or volume_surge:
                    cash += shares * close
                    current_trade.exit_date = date
                    current_trade.exit_price = close
                    current_trade.exit_reason = "stop_loss"
                    trades.append(current_trade)
                    shares, total_invested = 0.0, 0.0
                    in_position, observing, obs_count = False, False, 0
                    current_trade = None
                    continue
                elif not below_5:
                    # 价格回升至 MA20*0.95 上方，假摔确认，退出观察
                    observing, obs_count = False, 0
                elif obs_count >= observe_days:
                    # 观察期满，价格仍在5%下方但缩量 → 假摔，退出观察继续持有
                    observing, obs_count = False, 0
            else:
                # 极端破位 → 无条件止损
                if below_10:
                    cash += shares * close
                    current_trade.exit_date = date
                    current_trade.exit_price = close
                    current_trade.exit_reason = "stop_loss"
                    trades.append(current_trade)
                    shares, total_invested = 0.0, 0.0
                    in_position, observing, obs_count = False, False, 0
                    current_trade = None
                    continue

                # 放量跌破5% → 立即止损（场景A）
                if below_5 and volume_surge:
                    cash += shares * close
                    current_trade.exit_date = date
                    current_trade.exit_price = close
                    current_trade.exit_reason = "stop_loss"
                    trades.append(current_trade)
                    shares, total_invested = 0.0, 0.0
                    in_position, observing, obs_count = False, False, 0
                    current_trade = None
                    continue

                # 缩量跌破5% → 进入观察期（场景B）
                if below_5 and not volume_surge:
                    observing = True
                    obs_count = 0

        # ─── 买入信号 ───
        if bool(row["Buy_Signal"]):
            remaining = max_investment - total_invested
            if remaining > 0 and cash > 0:
                buy_amount = min(cash, remaining)
                new_shares = int(buy_amount / close)
                if new_shares > 0:
                    cost = new_shares * close
                    shares += new_shares
                    cash -= cost
                    total_invested += cost

                    sig = "breakout" if bool(row["Buy_Breakout"]) else "pullback"

                    if not in_position:
                        current_trade = Trade(
                            entry_date=date,
                            entry_price=close,
                            shares=new_shares,
                            signal_type=sig,
                        )
                        in_position = True
                    else:
                        current_trade.shares += new_shares

    # ─── 期末平仓 ───
    if in_position and current_trade is not None:
        last_close = float(df.iloc[-1]["Close"])
        cash += shares * last_close
        current_trade.exit_date = df.index[-1]
        current_trade.exit_price = last_close
        current_trade.exit_reason = "end_of_period"
        trades.append(current_trade)

    equity_df = pd.DataFrame(equity)
    final_equity = float(cash)
    total_return = (final_equity - initial_capital) / initial_capital

    # 计算基准收益（买入持有）
    benchmark_return = (
        float(df.iloc[-1]["Close"]) - float(df.iloc[0]["Close"])
    ) / float(df.iloc[0]["Close"])

    # 绩效指标
    returns = equity_df["Equity"].pct_change().dropna()
    sharpe = 0.0
    if len(returns) > 0 and returns.std() > 0:
        sharpe = float(np.sqrt(252) * returns.mean() / returns.std())

    peak = equity_df["Equity"].expanding().max()
    drawdown = (equity_df["Equity"] - peak) / peak
    max_drawdown = float(drawdown.min())

    win_trades = [t for t in trades if t.exit_reason not in ("end_of_period",)]
    wins = sum(
        1 for t in win_trades
        if t.exit_price and t.exit_price > t.entry_price
    )
    win_rate = wins / len(win_trades) if win_trades else 0.0

    return {
        "trades": trades,
        "equity_curve": equity_df,
        "initial_capital": initial_capital,
        "final_equity": final_equity,
        "total_return": total_return,
        "benchmark_return": benchmark_return,
        "sharpe_ratio": sharpe,
        "max_drawdown": max_drawdown,
        "win_rate": win_rate,
        "total_trades": len(trades),
    }
