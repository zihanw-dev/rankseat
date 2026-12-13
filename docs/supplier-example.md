# A customer-guidance signal

An increase in expected unit sales can affect a supplier differently from a higher sales price or a reduction in procurement costs. The adapter lets researchers test these event classifications in the monthly portfolio experiment. This example uses fictional companies, relationships and events.

## Run

```bash
python -m rankseat demo --split 2021-01 --out runs/demo
python -m rankseat supply --links examples/supply/links.csv --events examples/supply/events.csv --driver volume --out runs/volume-scores.csv
python -m rankseat run --returns runs/demo/demo-returns.csv --scores runs/volume-scores.csv --score-age 90 --seats 2 --out runs/volume
```

Run `supply` with `--driver price` or `--driver cost` and a different output filename to generate a control signal. Choose a minimum revenue share with `--minimum-share` (default 0.10).

## Dates and units

| Input | Meaning |
| --- | --- |
| Link `available_on` | Date the supplier, customer, product and revenue share were jointly available to the researcher |
| `revenue_share` | Fraction of supplier revenue from that customer and product. 0.20 means 20%. A zero update retires the link. |
| Event `available_on` | Date the classified revision and its source became usable |
| `revision` | Relative increase in the relevant guidance measure. For costs, use a positive magnitude for a cost reduction. |
| `driver` | Analyst-supplied category chosen from `volume`, `price`, `cost`, `mixed` |

Each revision of the selected driver receives the last known link share strictly before the event date. A link first disclosed on the event date cannot contribute to that event. For each affected supplier the daily contribution is the share times the revision, summed across same-day customers or products. Positive daily totals become new scores; zero or negative totals emit an empty `score` entry that retires any prior active score without selecting negatively revised suppliers. Each new record for a supplier replaces its prior score. Scores age from their event availability date. Link updates affect future events.

The example files include an expired relationship and a same-day disclosure. Both make it possible to check temporal alignment by hand. The monthly engine applies the same score cutoff, expiry, price-history requirement and cash hurdle to all drivers.

A research evaluation needs timestamped evidence for the classifications, a point-in-time universe, coverage of omitted customers, and comparable events across groups. The adapter accepts structured inputs. The distribution contains no calibrated supply-chain return estimate. Background on customer information diffusion is available in [Cohen & Frazzini (2008)](https://onlinelibrary.wiley.com/doi/10.1111/j.1540-6261.2008.01379.x).
