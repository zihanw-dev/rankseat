# US industry rotation, 1990–2025

This case uses the daily value-weighted US industry portfolios and the daily US research factors from the Kenneth R. French Data Library. The market benchmark is Mkt−RF plus RF. Cash earns RF. There are 49 candidates. Industry assignment follows the library's historical methodology. These are research portfolios. An investor replicating them would also face constituent-level trading costs. [Industry construction](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_49_ind_port.html) · [Factor definitions](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/f-f_factors.html)

## Reproduce

Download the two daily CSV ZIP files to a private data directory. The original data remains with its provider. [49 industry portfolios, daily ZIP](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_Daily_CSV.zip) · [US factors, daily ZIP](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip)

```bash
python examples/convert_french.py --industries private-data/49_Industry_Portfolios_Daily_CSV.zip --factors private-data/F-F_Research_Data_Factors_daily_CSV.zip --since 1988 --until 2025 --out private-data/ff49.csv
python -m rankseat run --returns private-data/ff49.csv --seats 10 --lookback 12 --fee-bps 10 --stress-bps 30 --start 1990-01 --end 2025-12 --split 2010-01 --out runs/ff49
```

The adapter reads the value-weighted block, converts percentage returns to decimals and joins by trading date. The study uses 9,067 evaluation sessions, 432 monthly rebalances and a one-way cost of 10 basis points. Start and end dates describe the evaluation period. Earlier data supplies the lookback.

## Recorded results

| Portfolio | 1990–2025 CAGR | Maximum drawdown | Sharpe | 2010–2025 CAGR |
| --- | ---: | ---: | ---: | ---: |
| Benchmark | 10.85% | −54.57% | 0.51 | 14.14% |
| Ranked, fully invested | 13.87% | −56.06% | 0.63 | 13.30% |
| Benchmark, matched exposure | 10.32% | −49.23% | 0.52 | 13.49% |
| Ranked, cash hurdle | 13.82% | −35.12% | 0.65 | 12.81% |

The full-period net active growth was **+95.31 cumulative log points**. Selection contributed +96.85, cash exposure −17.16 and interaction +15.62 after rounding. The cash rule left at least one of the ten seats vacant in 26 months. Moving the benchmark alone to the same target exposure reduced its full-period return. Applying the hurdle to the ranked holdings reduced their deepest drawdown.

The strategy's mean one-holding-period rank IC was 0.046. The 95% paired block interval for annualized active log return was −0.62 to +6.01 log points. From 2010 through 2025 the market led the cash-hurdle strategy by 1.33 percentage points of CAGR.

| Cash-hurdle strategy assumption | CAGR | Maximum drawdown |
| --- | ---: | ---: |
| Zero trading cost | 14.43% | −35.03% |
| 10 bp per side | 13.82% | −35.12% |
| 30 bp per side | 12.61% | −35.30% |
| Signal delayed one more month, 10 bp per side | 12.40% | −50.19% |

The 12-month windows use the revised historical series. Publication timing and access to historical constituents affect real-world replication. The interval includes zero. These figures describe this historical experiment.

## Data fingerprints

The ZIP headers identify the October 2026 CRSP release. Later downloads can include historical revisions.

| Input | SHA-256 |
| --- | --- |
| Industry ZIP | `40f34cf571d1f6ae4aed9474ef4445adfdd06a34f6bd826b5830853d50d68353` |
| Factors ZIP | `22ddbe90cb8a14084074524f6c5c2b7d64f79ae31c7575143cefc0e68e0199fa` |
| Converted 1988–2025 CSV | `158af1904a1556299d45064c36deb60ca08387d00a036b314e272d0d80a04533` |
