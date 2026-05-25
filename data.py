"""数据获取与指标计算"""

import os
import pandas as pd
import numpy as np

CACHE_DIR = "cache"


def _cache_path(ticker: str, start: str, end: str) -> str:
    os.makedirs(CACHE_DIR, exist_ok=True)
    return os.path.join(CACHE_DIR, f"{ticker}_{start}_{end}.csv")


def _generate_synthetic(ticker: str, start: str, end: str) -> pd.DataFrame:
    """生成模拟 OHLCV 数据用于离线测试"""
    dates = pd.bdate_range(start=start, end=end)
    n = len(dates)
    np.random.seed(hash(ticker) % 2**31)

    daily_ret = np.random.normal(0.0005, 0.025, n)
    price = 100 * np.exp(np.cumsum(daily_ret))

    df = pd.DataFrame({
        "Open": price * (1 + np.random.normal(0, 0.005, n)),
        "High": price * (1 + np.abs(np.random.normal(0.01, 0.008, n))),
        "Low": price * (1 - np.abs(np.random.normal(0.01, 0.008, n))),
        "Close": price,
        "Volume": np.random.randint(10_000_000, 100_000_000, n),
    }, index=dates)

    for col in ["Open", "Close"]:
        df["High"] = df[["High", col]].max(axis=1)
        df["Low"] = df[["Low", col]].min(axis=1)

    # 生成合理的换手率（0.5% ~ 5%），允许偶尔放量到 8-10%
    base_tr = np.random.uniform(1.0, 3.0, n)
    spike_mask = np.random.random(n) < 0.05
    base_tr[spike_mask] = np.random.uniform(5.0, 10.0, spike_mask.sum())
    df["Turnover_Rate"] = base_tr

    return df


def fetch_data(ticker: str, start: str, end: str) -> pd.DataFrame:
    """获取美股历史日线数据（优先缓存，其次 yfinance，最后模拟数据）"""
    cache_file = _cache_path(ticker, start, end)

    if os.path.exists(cache_file):
        df = pd.read_csv(cache_file, index_col=0, parse_dates=True)
        df.index = pd.to_datetime(df.index)
        return df

    # 尝试 yfinance
    try:
        import yfinance as yf
        stock = yf.Ticker(ticker)
        df = stock.history(start=start, end=end)
        if not df.empty:
            try:
                shares = stock.info.get("sharesOutstanding", None)
                if shares and shares > 0:
                    df["Turnover_Rate"] = (df["Volume"] / shares) * 100
                else:
                    df["Turnover_Rate"] = np.nan
            except Exception:
                df["Turnover_Rate"] = np.nan
            df.to_csv(cache_file, encoding="utf-8-sig")
            print(f"  数据来源: Yahoo Finance ({ticker}, {len(df)} 条)")
            return df
    except Exception:
        pass

    # 回退到模拟数据
    print(f"  无法获取 {ticker} 真实数据，使用模拟数据")
    df = _generate_synthetic(ticker, start, end)
    df.to_csv(cache_file, encoding="utf-8-sig")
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
