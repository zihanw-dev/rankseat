"""Portfolio statistics and additive log-return attribution."""
import math
import random
import statistics

from .engine import BOOKS

COMPONENTS = ("selection", "cash", "interaction", "total")


def attribute(log_returns):
    benchmark, selected, benchmark_cash, selected_cash = log_returns
    selection = selected - benchmark
    cash = benchmark_cash - benchmark
    total = selected_cash - benchmark
    return dict(zip(COMPONENTS, (selection, cash, total-selection-cash, total)))


def summarize(run, first=0, stop=None):
    days = run.days[first:stop]
    if not days:
        raise ValueError("empty performance interval")
    base = run.days[first-1].nav if first else (1.0,) * len(BOOKS)
    prior = run.days[first-1].day if first else run.prior_close
    years = (days[-1].day - prior).days / 365.2425
    result = {}
    active_logs = []
    for k, key in enumerate(BOOKS):
        peak = previous = base[k]
        drawdown = traded = 0.0
        excess = []
        for entry in days:
            value = entry.nav[k]
            excess.append(value / previous - 1 - entry.cash_return)
            peak = max(peak, value)
            drawdown = min(drawdown, value / peak - 1)
            traded += entry.volume[k] / (value + entry.fees[k])
            previous = value
        log_growth = math.log(previous / base[k])
        active_logs.append(log_growth)
        deviation = statistics.stdev(excess) if len(excess) > 1 else 0
        result[key] = {
            "growth": math.expm1(log_growth), "cagr": math.expm1(log_growth / years),
            "max_drawdown": drawdown,
            "sharpe": statistics.mean(excess) * math.sqrt(252) / deviation if deviation > 1e-14 else None,
            "annual_traded_notional": traded / years,
        }
    return {"from": days[0].day.isoformat(), "to": days[-1].day.isoformat(),
            "sessions": len(days), "books": result, "attribution": attribute(active_logs)}


def monthly_attribution(run):
    rows = []
    previous = (1.0,) * len(BOOKS)
    for i, entry in enumerate(run.days):
        month = entry.day.strftime("%Y-%m")
        if i + 1 < len(run.days) and run.days[i+1].day.strftime("%Y-%m") == month:
            continue
        logs = tuple(math.log(b/a) for a, b in zip(previous, entry.nav))
        rows.append({"month": month, **attribute(logs)})
        previous = entry.nav
    return rows


def active_interval(monthly, block=12, draws=2000, seed=42):
    """Percentile interval for annualized active log return, circular month blocks."""
    values = [r["total"] for r in monthly]
    count = len(values)
    if count < 2 * block:
        return None
    rng = random.Random(seed)
    multiples, remainder = divmod(count, block)
    wrapped = values + values[:block]
    blocks = [sum(wrapped[i:i+block]) for i in range(count)]
    tails = [sum(wrapped[i:i+remainder]) for i in range(count)]
    samples = []
    for _ in range(draws):
        sample = sum(blocks[rng.randrange(count)] for _ in range(multiples))
        if remainder:
            sample += tails[rng.randrange(count)]
        samples.append(12 * sample / count)
    samples.sort()
    return {"lower": samples[round(.025*(draws-1))], "upper": samples[round(.975*(draws-1))],
            "block_months": block, "draws": draws, "seed": seed,
            "unit": "annualized log return difference"}


def rank_correlation(x, y):
    """Spearman IC with average ranks for ties."""
    def ranks(values):
        order = sorted(range(len(values)), key=values.__getitem__)
        output = [0.0] * len(values)
        start = 0
        while start < len(order):
            end = start + 1
            while end < len(order) and values[order[end]] == values[order[start]]:
                end += 1
            for i in order[start:end]:
                output[i] = (start + end - 1) / 2
            start = end
        return output

    if len(x) < 3 or len(set(x)) < 2 or len(set(y)) < 2:
        return None
    return statistics.correlation(ranks(x), ranks(y))
