# Designs studied

Repository metadata checked on 2026-12-13. Star counts describe that snapshot. Source links below pin the exact revisions reviewed.

| Project | GitHub stars | Upstream license | Source inspected |
| --- | ---: | --- | --- |
| [Qlib](https://github.com/microsoft/qlib) | 51,026 | [MIT](https://github.com/microsoft/qlib/blob/8a165037314818e6d6b93dc165841e5582063a74/LICENSE) | [signal_strategy.py](https://github.com/microsoft/qlib/blob/8a165037314818e6d6b93dc165841e5582063a74/qlib/contrib/strategy/signal_strategy.py#L137-L151) |
| [Freqtrade](https://github.com/freqtrade/freqtrade) | 57,887 | [GPL-3.0](https://github.com/freqtrade/freqtrade/blob/d4da5d012d9b8110438ea995671c877f1c848b6e/LICENSE) | [lookahead.py](https://github.com/freqtrade/freqtrade/blob/d4da5d012d9b8110438ea995671c877f1c848b6e/freqtrade/optimize/analysis/lookahead.py#L66-L96) |
| [Backtesting.py](https://github.com/kernc/backtesting.py) | 9,397 | [AGPL-3.0](https://github.com/kernc/backtesting.py/blob/ca2e2611621e472542ba90f7243a1fa06a7d7108/LICENSE.md) | [backtesting.py](https://github.com/kernc/backtesting.py/blob/ca2e2611621e472542ba90f7243a1fa06a7d7108/backtesting/backtesting.py#L875-L928) |
| [QuantStats](https://github.com/ranaroussi/quantstats) | 8,013 | [Apache-2.0](https://github.com/ranaroussi/quantstats/blob/d1a214fb906e76f974f45cdccf923b601c67a756/LICENSE.txt) | [stats.py](https://github.com/ranaroussi/quantstats/blob/d1a214fb906e76f974f45cdccf923b601c67a756/quantstats/stats.py#L2677-L2727) |
| [VeighNa](https://github.com/vnpy/vnpy) | 46,724 | [MIT](https://github.com/vnpy/vnpy/blob/45710294136b82e006475ec0c245105a7655b3de/LICENSE) | [engine.py](https://github.com/vnpy/vnpy/blob/45710294136b82e006475ec0c245105a7655b3de/vnpy/event/engine.py#L57-L80) |
| [Alphalens](https://github.com/quantopian/alphalens) | 4,542 | [Apache-2.0](https://github.com/quantopian/alphalens/blob/77084f1e4c2c0be407e032d444fb19e4be4b0f37/LICENSE) | [performance.py](https://github.com/quantopian/alphalens/blob/77084f1e4c2c0be407e032d444fb19e4be4b0f37/alphalens/performance.py#L28-L75) |

- **Qlib**. The trading calendar uses a shifted interval for predictions. The portfolio layer converts target weights into orders. RankSeat records a cutoff and a later fill date for every decision.
- **Freqtrade**. The lookahead analysis compares indicators computed on the full history with indicators from shortened inputs. RankSeat replays three truncated histories and compares every preceding allocation and ledger row.
- **Backtesting.py**. The broker assigns each order a fill price and a bar. Entry and exit commissions change cash. RankSeat settles the old allocation before trading at the close and charges both sides on executed risky notional.
- **QuantStats**. The drawdown calculation establishes a starting baseline so an immediate loss counts. RankSeat includes the starting wealth in each interval peak and computes risk on net daily holdings.
- **VeighNa**. The event engine dispatches a record to its handlers. In RankSeat an immutable decision feeds both the accounting pass and the exported rebalance ledger.
- **Alphalens**. The factor analysis computes rank correlations by date. RankSeat matches each eligible asset’s score with its return between consecutive fill closes and reports the mean of the measurable windows.

## RankSeat's experiment

A common clock and four self-financing portfolios make the comparison reproducible. Replaying the broad benchmark at the strategy's target equity exposure estimates how much of the result could come from moving into cash. A fully invested ranked control measures relative selection. The remaining interaction reconciles the two decisions, including their transaction costs. All implementation and example data in this repository were authored for RankSeat. The upstream projects retain their own licenses.
