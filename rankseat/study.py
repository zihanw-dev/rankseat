"""Run a fixed comparison and replay prefix histories to test timing invariance."""
from dataclasses import asdict, replace
from datetime import date
import math
import statistics

from . import __version__
from .analysis import active_interval, monthly_attribution, rank_correlation, summarize
from .data import Market, Scores
from .engine import History, Rule, Run, replay


def valid_month(value: str | None) -> str | None:
    if value is None:
        return None
    parsed = date.fromisoformat(value + "-01")
    if parsed.strftime("%Y-%m") != value:
        raise ValueError("use YYYY-MM for month arguments")
    return value


def prefix_audit(market, scores, rule, recorded, start, fee):
    checks = []
    index = {day: i for i, day in enumerate(market.dates)}
    for location in sorted({(len(recorded.days)-1)*n//4 for n in (1, 2, 3)}):
        cutoff = recorded.days[location].day
        stop = index[cutoff] + 1
        shorter = market.prefix(stop)
        known = scores.through(cutoff) if scores is not None else None
        end = cutoff.strftime("%Y-%m")
        decisions = History(shorter).decisions(rule, start, end, known)
        repeat = replay(shorter, decisions, end, fee)
        expected = tuple(d for d in recorded.decisions if d.day <= cutoff)
        if repeat.decisions != expected or repeat.days != recorded.days[:location+1]:
            raise ValueError(f"prefix replay diverged at or before {cutoff}")
        checks.append({"through": cutoff.isoformat(), "sessions": location+1,
                       "decisions": len(expected), "matched": True})
    return checks


def score_diagnostics(market, decisions):
    """Compare each score to returns from its fill close to the next fill close."""
    intervals = []
    for left, right in zip(decisions, decisions[1:]):
        window = market.returns[left.row+1:right.row+1]
        forecast, realized = [], []
        for asset, score in left.ranked_scores:
            forecast.append(score)
            realized.append(math.fsum(math.log1p(row[asset]) for row in window))
        intervals.append({"from": left.day.isoformat(), "to": right.day.isoformat(),
                          "assets": len(forecast), "ic": rank_correlation(forecast, realized)})
    valid = [v["ic"] for v in intervals if v["ic"] is not None]
    return {"mean": statistics.mean(valid) if valid else None, "valid_windows": len(valid),
            "windows": intervals}


def investigate(
    market: Market,
    *,
    rule: Rule | None = None,
    scores: Scores | None = None,
    start: str | None = None,
    end: str | None = None,
    split: str | None = None,
    fee_bps: float = 10,
    stress_bps: float | None = None,
    label: str = "User data",
) -> tuple[Run, dict]:
    rule = rule or Rule()
    history = History(market)
    start = valid_month(start) or history.first_month(rule.lookback, rule.lag + 1)
    end = valid_month(end) or market.dates[-1].strftime("%Y-%m")
    split = valid_month(split)
    if split and not start < split <= end:
        raise ValueError("split must be later than start and within the evaluation window")
    stress_bps = min(1000, max(30.0, fee_bps * 2)) if stress_bps is None else stress_bps
    if stress_bps < fee_bps:
        raise ValueError("stress cost must be at least the base cost")
    decisions = history.decisions(rule, start, end, scores)
    run = replay(market, decisions, end, fee_bps)
    common_lag_start = history.first_month(rule.lookback, rule.lag + 1)
    if start < common_lag_start:
        raise ValueError(
            f"the extra-lag comparison needs a common start of {common_lag_start} or later "
            f"(1 boundary + {rule.lookback} lookback + {rule.lag + 1} lag months)"
        )
    delayed = history.decisions(replace(rule, lag=rule.lag+1), start, end, scores)
    audit = prefix_audit(market, scores, rule, run, start, fee_bps)
    monthly = monthly_attribution(run)
    result = {
        "version": __version__, "label": label, "returns_sha256": market.source_hash,
        "scores_sha256": scores.source_hash if scores is not None else None,
        "parameters": {**asdict(rule), "start": start, "end": end, "split": split,
                       "fee_bps": fee_bps, "stress_bps": stress_bps},
        "full": summarize(run), "regimes": {}, "monthly": monthly,
        "annual_active_interval": active_interval(monthly), "prefix_replays": audit,
        "rank_ic": score_diagnostics(market, decisions),
        "stress": {}, "seats_below_capacity_months": sum(len(d.passed) < rule.seats for d in decisions),
        "rebalance_count": len(decisions),
    }
    for name, schedule, fee in [("zero_cost", decisions, 0), ("higher_cost", decisions, stress_bps),
                                ("one_extra_month", delayed, fee_bps)]:
        result["stress"][name] = summarize(replay(market, schedule, end, fee))
    if split:
        boundary = next(i for i, day in enumerate(run.days) if day.day.strftime("%Y-%m") >= split)
        result["regimes"]["before_split"] = summarize(run, stop=boundary)
        result["regimes"]["after_split"] = summarize(run, first=boundary)
    return run, result
