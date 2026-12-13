# RankSeat

[简体中文](README.zh-CN.md) · [Methodology](docs/methodology.md) · [Historical case study](docs/us-industries.md)

How much of a rotation strategy's return came from picking assets, and how much came from moving into cash? RankSeat replays four portfolios on the same trading calendar and reconciles the difference down to each month.

![RankSeat offline report on fictional market data](docs/preview.png)

## Run the example

From the project directory, using Python 3.10 or newer:

```bash
python -m rankseat demo --split 2021-01 --out runs/demo
```

Open `runs/demo/report.html`. Switch between growth and drawdown, inspect a trading day with the arrow keys, and read the decisions behind the final portfolio. The example generates fictional, seeded daily returns locally. The runtime uses the Python standard library. To install the command in a Python environment, run `python -m pip install .` and use `rankseat --help`.

## What the four portfolios tell you

| Portfolio | Allocation at each monthly rebalance |
| --- | --- |
| Benchmark | Invest fully in the supplied benchmark. |
| Ranked, fully invested | Equal-weight the top K eligible assets. |
| Benchmark, matched exposure | Put the strategy's target risky fraction in the benchmark and the rest in cash. |
| Ranked, cash hurdle | Give each passing top-K asset a 1/K weight. Unfilled positions earn the daily cash return. |

The ranking defaults to trailing total return. Each selected asset must beat the compounded cash return over the same lookback to keep its seat in the cash-hurdle portfolio. All books use the same fees, return series and fill dates. Their equity weights drift between rebalances.

A US industry study illustrates the difference. From 1990 through 2025, the fully invested selection returned 13.87% annually with a 56.06% maximum drawdown. Adding the cash hurdle returned 13.82% with a 35.12% drawdown. From 2010 through 2025 the latter earned 12.81% versus 14.14% for the market. The complete case includes an additional month of signal delay, higher fees, a block interval and the source hashes. [Reproduce the industry study](docs/us-industries.md)

## Use your own data

Supply one row per trading session. Decimal values are close-to-close total returns. A value of `0.012` means 1.2%. The first three columns are fixed. Candidate asset columns follow.

```csv
date,cash,benchmark,Tech,Utilities
2023-01-03,0.00012,-0.003,0.005,-0.004
2023-01-04,0.00012,0.008,0.011,0.003
```

```bash
python -m rankseat run --returns private-data/returns.csv --seats 2 --lookback 12 --fee-bps 10 --out runs/my-study
```

Supply enough history for a lookback, the extra-month delay check, a calendar boundary and the evaluation period. Use `--start`, `--end` and `--split` with `YYYY-MM`. With `--scores scores.csv --score-age 90`, the latest score known by the signal cutoff sets the ranking (an empty `score` cell retires an active score). Returns still determine the cash hurdle by default, or pass `--hurdle score` / `--hurdle none` to change the seat filter. An optional adapter projects public customer guidance onto dated supplier relationships. [Supplier signal example](docs/supplier-example.md)

| Output | Contents |
| --- | --- |
| `report.html` | Standalone interactive report with four paths, subperiods and stress checks |
| `summary.json` | Parameters, input hashes, statistics, paired block interval, signal diagnostics and replay checks |
| `daily.csv` | Daily NAV, fees, traded notional and cash weight for each book |
| `decisions.csv` | Signal cutoff, fill date, ranked picks, cash hurdle and target weights |
| `attribution.csv` | Monthly additive selection, cash and interaction effects in natural log units |

## Development

```bash
python -m unittest discover -s tests -v
```

Regressions cover execution timing, future-data changes, dated relationships, fee accounting and attribution identities. The project draws on source-level reviews of Qlib, Freqtrade, Backtesting.py, QuantStats, VeighNa and Alphalens. [Source notes and pinned revisions](docs/design-sources.md)

Distributed under the [MIT License](LICENSE). Market data you supply remains subject to its provider's terms.
