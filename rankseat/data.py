"""Daily decimal total returns and date-stamped cross-sectional scores."""
import csv
import io
import math
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from pathlib import Path


def read_table(path):
    data = Path(path).read_bytes()
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    try:
        header = next(reader)
    except StopIteration:
        raise ValueError(f"{Path(path).name} is empty") from None
    if not all(header) or len(set(header)) != len(header):
        raise ValueError("CSV column names must be distinct and nonempty")
    rows = []
    for row in reader:
        if len(row) != len(header):
            raise ValueError(f"wrong column count on line {reader.line_num}")
        rows.append(tuple(row))
    return header, rows, sha256(data).hexdigest()


def calendar_date(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(f"use YYYY-MM-DD dates, got {value!r}")
    return parsed


def finite_number(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"expected a finite number, got {value!r}")
    return number


def month_id(day):
    return day.year * 12 + day.month - 1


def valid_symbol(symbol):
    return (bool(symbol) and symbol.strip() == symbol and symbol.isprintable()
            and symbol[0] not in '=+-@' and symbol not in {"cash", "benchmark", "date"})


@dataclass(frozen=True)
class Market:
    symbols: tuple[str, ...]
    dates: tuple[date, ...]
    returns: tuple[tuple[float | None, ...], ...]
    source_hash: str

    def prefix(self, stop: int) -> "Market":
        return Market(self.symbols, self.dates[:stop], self.returns[:stop], self.source_hash)


def load_market(path: Path | str) -> Market:
    headers, rows, digest = read_table(path)
    if headers[:3] != ["date", "cash", "benchmark"] or len(headers) < 4:
        raise ValueError("expected date,cash,benchmark,ASSET,...")
    symbols = tuple(headers[3:])
    if not all(valid_symbol(s) for s in symbols):
        raise ValueError("use printable asset names without outer spaces or formula prefixes")
    dates, returns = [], []
    started = [False] * len(symbols)
    for number, row in enumerate(rows, 2):
        day = calendar_date(row[0])
        if dates and (day <= dates[-1] or month_id(day) - month_id(dates[-1]) > 1):
            raise ValueError(f"line {number}: expected increasing sessions with consecutive months")
        values = []
        for j, item in enumerate(row[1:]):
            if item == "" and j >= 2 and not started[j-2]:
                values.append(None)
                continue
            if not item:
                raise ValueError(f"line {number}: missing return for {headers[j+1]}")
            r = finite_number(item)
            if r <= -1:
                raise ValueError(f"line {number}: gross returns must be strictly positive")
            values.append(r)
            if j >= 2:
                started[j-2] = True
        dates.append(day)
        returns.append(tuple(values))
    if not dates or not all(started):
        raise ValueError("every asset needs at least one observation")
    return Market(symbols, tuple(dates), tuple(returns), digest)


@dataclass(frozen=True)
class Scores:
    series: dict[str, tuple[tuple[date, ...], tuple[float | None, ...]]]
    source_hash: str

    def asof(self, symbol: str, cutoff: date, max_age: int) -> float | None:
        dates, values = self.series.get(symbol, ((), ()))
        index = bisect_right(dates, cutoff) - 1
        if index < 0 or values[index] is None or (cutoff - dates[index]).days > max_age:
            return None
        return values[index]

    def through(self, cutoff: date) -> "Scores":
        filtered = {}
        for name, (days, values) in self.series.items():
            n = bisect_right(days, cutoff)
            filtered[name] = (days[:n], values[:n])
        return Scores(filtered, self.source_hash)


def load_scores(path: Path | str, symbols: tuple[str, ...] | list[str]) -> Scores:
    header, rows, digest = read_table(path)
    if header != ["available_on", "symbol", "score"]:
        raise ValueError("expected available_on,symbol,score")
    known = set(symbols)
    histories: dict[str, dict[date, float | None]] = {}
    for stamp, symbol, value in rows:
        if symbol not in known:
            raise ValueError(f"unknown score symbol {symbol!r}")
        entries = histories.setdefault(symbol, {})
        day = calendar_date(stamp)
        if day in entries:
            raise ValueError(f"duplicate score for {symbol} on {day}")
        entries[day] = None if value == "" else finite_number(value)
    result = {}
    for symbol, entries in histories.items():
        days = tuple(sorted(entries))
        result[symbol] = (days, tuple(entries[d] for d in days))
    return Scores(result, digest)
