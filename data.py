"""数据获取与指标计算"""

import yfinance as yf
import pandas as pd
import numpy as np


def fetch_data(ticker: str, start: str, end: str) -> pd.DataFrame:
    """下载美股历史日线数据并计算换手率"""
    stock = yf.Ticker(ticker)
    df = stock.history(start=start, end=end)

    if df.empty:
        raise ValueError(f"未找到股票 {ticker} 的数据")

    try:
        shares_outstanding = stock.info.get("sharesOutstanding", None)
        if shares_outstanding and shares_outstanding > 0:
            df["Turnover_Rate"] = (df["Volume"] / shares_outstanding) * 100
        else:
            df["Turnover_Rate"] = np.nan
    except Exception:
        df["Turnover_Rate"] = np.nan

    return df


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """计算技术指标"""
    df = df.copy()

    df["MA20"] = df["Close"].rolling(window=20).mean()
    df["MA60"] = df["Close"].rolling(window=60).mean()
    df["Turnover_MA20"] = df["Turnover_Rate"].rolling(window=20).mean()
    df["Close_Shift1"] = df["Close"].shift(1)
    df["MA20_Shift1"] = df["MA20"].shift(1)

    return df
