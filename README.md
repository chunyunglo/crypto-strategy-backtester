# Crypto Backtester: Trading Strategy & Sharpe Ratio

Backtest a simple trading rule on a crypto price series that you supply and get honest, look-ahead-safe statistics, including the Probabilistic Sharpe Ratio (PSR) and the Deflated Sharpe Ratio (DSR) that corrects for how many strategy variants you tried before picking this one.

This tool does not fetch market data. You pass the closing prices, so the result is fully reproducible and works offline.

## What it does

- Strategies: `smaCross` (long when fast SMA is above slow SMA), `momentum` (long when price is above the price `lookback` bars ago), `buyAndHold` (benchmark). Otherwise the strategy is flat in cash.
- No look-ahead: a signal computed from the close of bar t is only traded on bar t+1.
- Fees: charged in basis points on every entry and exit.
- Metrics: total return, annualized return and volatility, annualized Sharpe ratio, max drawdown, number of trades, win rate, buy-and-hold return, PSR, DSR and a verdict.
- DSR follows Bailey and Lopez de Prado: the Sharpe benchmark is the expected maximum Sharpe of `numTrials` unskilled trials, and PSR accounts for skewness and kurtosis of the returns.

## Input example

```json
{"prices":[100,102,101,105,110,108,107,111,115,113,118,120,117,119,125,123,121,126,130,128],"strategy":"smaCross","fastWindow":3,"slowWindow":6,"feeBps":10,"periodsPerYear":365,"numTrials":20}
```

## Output example

```json
{"status":"ok","strategy":"smaCross","periods":19,"totalReturnPct":12.3456,"annualizedReturnPct":310.5,"annualizedVolatilityPct":25.1,"sharpeRatio":3.2,"maxDrawdownPct":3.1,"trades":1,"winRatePct":100.0,"buyAndHoldReturnPct":28.0,"probabilisticSharpeRatio":0.99,"deflatedSharpeRatio":0.62,"numTrials":20,"verdict":"not_significant","note":"trialSharpeVariance not given: assumed 1/T."}
```

(Values are illustrative.)

`status` is `ok`, or `no_trades` when the strategy never entered a position. Bad input fails with a clear error message. `verdict` is `significant` when DSR is at least 0.95, `not_significant` otherwise, and `insufficient_data` when it cannot be computed.

## For AI agents (MCP)

Copy-paste input:

```json
{"prices":[100,102,101,105,110,108,107,111,115,113,118,120,117,119,125,123,121,126,130,128],"strategy":"momentum","lookback":3,"feeBps":10,"numTrials":5}
```

One call runs one complete backtest and returns one row. Cost per call: US$0.01 (event: backtest). Check `status` first, then `verdict`. Field names are stable camelCase.

## Pricing

US$0.01 per completed backtest.

## Limits and assumptions

- 3 to 100,000 prices, all positive; long-only, one asset, no leverage, no shorting, no slippage model beyond the fee.
- Prices are treated as equally spaced bars. Set `periodsPerYear` to match (365 daily, 8760 hourly).
- PSR and DSR need at least 5 return periods and non-constant returns.
- If `numTrials` is above 1 and `trialSharpeVariance` is omitted, the variance of per-period Sharpe ratios across trials is assumed to be 1/T. Provide your real value for a more accurate DSR.
- Not financial advice. Past results do not predict future results.

## Credits

No third-party code is used; the implementation is original and uses only the Python standard library. The Deflated Sharpe Ratio method is from Bailey and Lopez de Prado, "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality" (2014). Upstream project: none.


---
**Hosted version:** [Apify Store](https://apify.com/chun_yung_lo/crypto-strategy-backtester) · **Docs:** [https://chunyunglo.github.io/afw-tools/crypto-strategy-backtester/](https://chunyunglo.github.io/afw-tools/crypto-strategy-backtester/)
