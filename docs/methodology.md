# Methodology

## Inputs and clock

Each row is one observed trading session with decimal close-to-close total returns. The cash and benchmark series share that calendar with the candidates. The loader checks unique columns, finite returns above −100%, ascending dates, consecutive months, and continuous coverage after each candidate's first observation. Leading empty cells represent an asset before its history begins. Supply a complete common session calendar. Delistings with terminal losses, suspensions and changing membership after listing require a data model beyond this version.

The first observed month serves as a left boundary. At the first session of each new month, the default signal uses the preceding twelve complete calendar months. All candidates must have data from the first session of that window. `--lag-months 1` moves the entire signal window and external score cutoff one more month into the past. The comparison always evaluates the additional-month stress case on exactly the same performance dates, so its warmup requirement also applies to the base case.

The default score is the sum of daily log returns in that window. The default hurdle (`--hurdle cash`) compares its compounded return with compounded cash; `--hurdle score` requires a strictly positive score, and `--hurdle none` skips the return filter while still leaving unfilled seats in cash. With external scores, RankSeat ranks the latest record dated at or before the cutoff. An empty `score` cell retires any earlier score for that symbol. An observation expires when its age in calendar days exceeds `--score-age`. The supplied date must reflect actual availability to the strategy. Record after-close publications on the next session if they would have missed your decision cutoff.

## Four books

Let K denote the requested number of seats and m the number of top-K candidates whose total return strictly exceeded the cash return. Ties in score resolve in ascending symbol order.

| Key in the exported files | Target portfolio |
| --- | --- |
| `benchmark` | 100% benchmark |
| `selected` | Equal weights across all available top-K picks. If no score is eligible, hold the benchmark as a neutral selection control. |
| `benchmark_cash` | m/K in the benchmark, remaining fraction in cash |
| `selected_cash` | 1/K in each passing pick, remaining fraction in cash |

A lack of eligible candidates leaves seats vacant in the cash-hurdle strategy. Matching applies at each rebalance. Portfolio weights drift between these dates.

Every book starts with one unit of cash at the close preceding evaluation. The ledger applies the day's returns to existing holdings, then rebalances at the close. New risk positions begin earning returns on the following session. The reported NAV is after fees. Positions at the end of the evaluation stay marked at the last observed close.

The fee is charged on each unit of risky notional bought or sold. A complete switch from one security to another incurs costs on both legs. Cash earns its supplied return with zero dealing cost. Let H be asset values after marking to the close, w the target weights, c the one-way cost, and V the post-trade NAV. RankSeat solves this self-financing equation before assigning holdings:

```text
V + c × Σ |V × wᵢ − Hᵢ| = Σ Hⱼ
        risky i            all j
```

The closing price is an execution assumption. Fractional holdings, linear costs and unlimited liquidity approximate small portfolios. Users can stress the cost and timing assumptions. The model omits taxes, intraday slippage variation and market impact.

## Additive attribution

Let B, S, M and F be the natural log growth of the benchmark, fully invested selection, exposure-matched benchmark and final strategy over the same interval. Growth includes all modeled trading costs.

| Effect | Calculation | Reading |
| --- | --- | --- |
| Selection | S − B | Relative portfolio selection under full investment |
| Cash exposure | M − B | Moving the same target fraction of the benchmark into cash |
| Interaction | F − S − M + B | Effect of applying the cash rule to the ranked holdings, including constituent changes and differences in trading costs |
| Net active | F − B | Sum of the three effects |

These are portfolio comparisons. Correlated sector bets, the chosen benchmark and the hurdle all affect their economic interpretation. The exported numbers are natural log units. The report multiplies by 100 to show log points. Monthly terms add to full-period terms, including through subperiod splits.

## Metrics and diagnostics

- CAGR uses actual elapsed calendar days divided by 365.2425, beginning at the preceding close. Maximum drawdown uses post-cost daily NAV and includes that starting NAV in the initial high-water mark.
- Sharpe uses mean daily portfolio return in excess of the supplied daily cash return, divided by the sample standard deviation of excess returns, scaled by √252. Zero or effectively zero dispersion yields an empty metric.
- Annual traded notional sums daily gross purchases plus sales, as a fraction of pre-trade NAV, and divides by elapsed years. A value of 2× is two portfolio values of traded notional per year.
- Rank IC is the cross-sectional Spearman correlation between the score at the cutoff and the realized return from one fill close to the next. Ranks use averages for ties. Windows with fewer than three eligible assets or a constant series are excluded from the mean. The final incomplete holding window is omitted. Forward returns enter diagnostics after simulation.
- The uncertainty interval resamples the paired monthly log return differences using circular blocks of 12 months, 2,000 draws and seed 42. The statistic is 12 times the average monthly log difference. At least 24 observed months are required. A partial reporting month counts as an observation. The interval conditions on the strategies selected and does not correct for repeated strategy searches.
- A user-defined split evaluates the same fixed rules before and after a specified month with holdings carried across the boundary. Its interpretation depends on when the researcher chose the rule.
- Three prefix replays truncate both prices and score records, rebuild decisions and compare every prior daily ledger row at roughly one quarter, one half and three quarters of the history. Passing checks establish consistency at those cutoffs. Publication lags, revised data and survivor-biased universes still depend on the inputs.
