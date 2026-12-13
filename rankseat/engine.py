"""Monthly ranking and a self-financing close-to-close portfolio ledger."""
import math
from dataclasses import dataclass
from datetime import date

from .data import Market, month_id

BOOKS = ("benchmark", "selected", "benchmark_cash", "selected_cash")
HURDLES = ("cash", "score", "none")


@dataclass(frozen=True)
class Rule:
    seats: int = 2
    lookback: int = 12
    lag: int = 0
    score_age: int = 90
    hurdle: str = "cash"

    def __post_init__(self) -> None:
        if min(self.seats, self.lookback) < 1 or min(self.lag, self.score_age) < 0:
            raise ValueError("use positive seats/lookback and nonnegative lag/score age")
        if self.hurdle not in HURDLES:
            raise ValueError("hurdle must be 'cash', 'score' or 'none'")


@dataclass(frozen=True)
class Decision:
    row: int
    day: date
    cutoff: date
    eligible: int
    picks: tuple
    passed: tuple
    scores: tuple
    momentum: tuple
    cash_return: float
    targets: tuple
    ranked_scores: tuple


class History:
    """Accumulate one log-return snapshot per month boundary."""
    def __init__(self, market):
        self.market = market
        self.starts = []
        self.snapshots = []
        count = 2 + len(market.symbols)
        sums = [0.0] * count
        self.first = [len(market.dates)] * count
        for i, (day, row) in enumerate(zip(market.dates, market.returns)):
            if not i or month_id(day) != month_id(market.dates[i-1]):
                self.starts.append(i)
                self.snapshots.append(tuple(sums))
            for j, r in enumerate(row):
                if r is not None:
                    sums[j] += math.log1p(r)
                    if i < self.first[j]:
                        self.first[j] = i

    def first_month(self, lookback: int, lag: int) -> str:
        month = 1 + lookback + lag
        if month >= len(self.starts):
            raise ValueError(
                f"insufficient warmup: need >{month} observed calendar months "
                f"(1 boundary + {lookback} lookback + {lag} lag), got {len(self.starts)}"
            )
        return self.market.dates[self.starts[month]].strftime("%Y-%m")

    def decisions(self, rule: Rule, start: str, end: str, scores=None) -> list[Decision]:
        market = self.market
        if rule.seats > len(market.symbols):
            raise ValueError("seats exceeds the number of candidate assets")
        earliest = self.first_month(rule.lookback, rule.lag)
        if start < earliest:
            raise ValueError(
                f"history supports this rule from {earliest} "
                f"(1 boundary + {rule.lookback} lookback + {rule.lag} lag months)"
            )
        if start > end or end > market.dates[-1].strftime("%Y-%m"):
            raise ValueError("requested evaluation months are outside the data")
        orders = []
        for j, t in enumerate(self.starts):
            day = market.dates[t]
            if not start <= day.strftime("%Y-%m") <= end:
                continue
            right = j - rule.lag
            left = right - rule.lookback
            cutoff = market.dates[self.starts[right] - 1]
            moves = tuple(b-a for a, b in zip(self.snapshots[left], self.snapshots[right]))
            ranking = []
            for asset, symbol in enumerate(market.symbols, 2):
                if self.first[asset] > self.starts[left]:
                    continue
                score = moves[asset] if scores is None else scores.asof(symbol, cutoff, rule.score_age)
                if score is not None:
                    ranking.append((score, symbol, asset))
            ranking.sort(key=lambda x: (-x[0], x[1]))
            top = ranking[:rule.seats]
            picks = tuple(x[2] for x in top)
            if rule.hurdle == "cash":
                passed = tuple(i for i in picks if moves[i] > moves[0])
            elif rule.hurdle == "score":
                passed = tuple(x[2] for x in top if x[0] > 0)
            else:
                passed = picks
            targets = make_targets(len(moves), picks, passed, rule.seats)
            orders.append(Decision(t, day, cutoff, len(ranking), picks, passed,
                                   tuple(x[0] for x in top),
                                   tuple(math.expm1(moves[i]) for i in picks),
                                   math.expm1(moves[0]), targets,
                                   tuple((asset, score) for score, _, asset in ranking)))
        if not orders:
            raise ValueError("no eligible rebalance dates")
        return orders


def make_targets(width, picks, passed, seats):
    portfolios = [[0.0] * width for _ in BOOKS]
    broad, selected, matched, strategy = portfolios
    broad[1] = 1
    if picks:
        for i in picks:
            selected[i] = 1 / len(picks)
    else:
        selected[1] = 1  # Neutral selection control when no score exists.
    equity = len(passed) / seats
    matched[:2] = (1 - equity, equity)
    strategy[0] = 1 - equity
    for i in passed:
        strategy[i] = 1 / seats
    return tuple(tuple(w) for w in portfolios)


def rebalance(holdings, target, rate):
    """Solve V_after + rate * sum(|target_i * V_after - held_i|) = V_before."""
    before = sum(holdings)
    after = before
    for _ in range(24):
        traded = sum(abs(weight * after - held) for held, weight in zip(holdings[1:], target[1:]))
        new = before - rate * traded
        if abs(new - after) <= before * 1e-14:
            after = new
            break
        after = new
    updated = [w * after for w in target]
    traded = sum(abs(a-b) for a, b in zip(updated[1:], holdings[1:]))
    return updated, rate * traded, traded


@dataclass(frozen=True)
class Day:
    day: date
    nav: tuple
    fees: tuple
    volume: tuple
    cash_weight: tuple
    cash_return: float


@dataclass(frozen=True)
class Run:
    prior_close: date
    decisions: tuple
    days: tuple


def replay(market: Market, orders, end, fee_bps=10):
    """Mark old holdings, execute at the close, then carry new holdings forward."""
    if not math.isfinite(fee_bps) or not 0 <= fee_bps <= 1000:
        raise ValueError("one-way fee must be between 0 and 1000 bps")
    rate = fee_bps / 10000
    by_row = {o.row: o for o in orders}
    start = orders[0].row
    holdings = [[1.0] + [0.0] * (1 + len(market.symbols)) for _ in BOOKS]
    ledger = []
    for t in range(start, len(market.dates)):
        day = market.dates[t]
        if day.strftime("%Y-%m") > end:
            break
        returns = market.returns[t]
        growth = tuple(1 + r if r is not None else 1.0 for r in returns)
        nav, fees, volume, cash_weights = [], [], [], []
        for k, held in enumerate(holdings):
            updated = [v * g for v, g in zip(held, growth)]
            fee = traded = 0.0
            if t in by_row:
                updated, fee, traded = rebalance(updated, by_row[t].targets[k], rate)
            wealth = sum(updated)
            if not math.isfinite(wealth) or wealth <= 0:
                raise ValueError(f"portfolio value is outside the supported numeric range on {day}")
            holdings[k] = updated
            nav.append(wealth)
            fees.append(fee)
            volume.append(traded)
            cash_weights.append(updated[0] / wealth)
        ledger.append(Day(day, tuple(nav), tuple(fees), tuple(volume), tuple(cash_weights), returns[0]))
    return Run(market.dates[start-1], tuple(orders), tuple(ledger))
