# CLAUDE_CN.md

本文件为 Claude Code (claude.ai/code) 在此仓库中工作时提供指导。

## 常用命令

- 运行回测: `uv run python main.py`
- 验证导入: `python -c "from data import fetch_data, compute_indicators; from backtest import generate_signals, run_backtest"`

## 架构

基于量价均线策略的单股回测系统，由三个模块组成：

**`data.py`** — 数据层。`fetch_data()` 优先尝试 yfinance，将结果缓存为 CSV 至 `cache/` 目录，获取失败时回退到合成 OHLCV 数据进行离线测试。`compute_indicators()` 计算 MA20、MA60、换手率均线以及用于信号生成的偏移列。

**`backtest.py`** — 策略引擎。`generate_signals()` 生成两种买入信号：
- **放量突破**: 收盘价站上 MA20 且 MA20 ≥ MA60，换手率 > 2 倍均值，前一日收盘在均线下方
- **缩量回踩**: 收盘价在 MA20 的 0.5% 范围内，换手率 < 0.5 倍均值，收盘价远离日内最低点（留有下影线）

`run_backtest()` 执行逐日回测循环，包含仓位管理（单笔最多 50% 资金）、+15% 止盈，以及智能止损——通过观察期机制区分放量真跌破与缩量假摔。返回交易列表、权益曲线和绩效指标（夏普比率、最大回撤、胜率、基准收益）。

**`main.py`** — CLI 入口。在文件顶部配置股票代码、日期范围、资金和策略参数，运行完整流水线，输出 `trades.csv` 和 `equity_curve.png`。

## 关键细节

- Python 3.13，使用 `uv` 管理。依赖: pandas、numpy、matplotlib、yfinance。
- 换手率通过 `Volume / sharesOutstanding * 100` 计算（yfinance 提供流通股时），否则为 `NaN`（依赖换手率的信号将为 `False`）。
- 回测使用 `matplotlib.use("Agg")` 无头后端输出图表。
- 合成数据按股票代码使用固定随机种子，保证可复现。
