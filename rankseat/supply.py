"""Project dated changes in customer guidance onto disclosed supplier links."""
import csv
from collections import defaultdict
from bisect import bisect_left
from pathlib import Path

from .data import calendar_date, finite_number, read_table, valid_symbol


def supplier_rows(
    links_path: Path | str,
    events_path: Path | str,
    driver: str = "volume",
    minimum_share: float = .10,
) -> list[tuple[str, str, float | None]]:
    if driver not in {"volume", "price", "cost"} or not 0 <= minimum_share <= 1:
        raise ValueError("choose volume, price or cost and a revenue share from 0 to 1")
    header, links, _ = read_table(links_path)
    if header != ["available_on", "customer", "product", "supplier", "revenue_share"]:
        raise ValueError("invalid links header, see examples/supply/links.csv")
    histories = defaultdict(dict)
    for stamp, customer, product, supplier, raw in links:
        day, share = calendar_date(stamp), finite_number(raw)
        key = customer, product, supplier
        if not all(key) or not valid_symbol(supplier) or not 0 <= share <= 1 or day in histories[key]:
            raise ValueError("invalid or duplicate dated supply link")
        histories[key][day] = share
    by_product = defaultdict(list)
    for (customer, product, supplier), values in histories.items():
        by_product[customer, product].append((supplier, sorted(values), values))

    header, events, _ = read_table(events_path)
    if header != ["available_on", "customer", "product", "driver", "revision"]:
        raise ValueError("invalid events header, see examples/supply/events.csv")
    seen = set()
    output: dict[tuple, float] = {}
    for stamp, customer, product, cause, raw in events:
        day, revision = calendar_date(stamp), finite_number(raw)
        key = day, customer, product
        if not customer or not product or key in seen or cause not in {"volume", "price", "cost", "mixed"}:
            raise ValueError("invalid or duplicate guidance event")
        seen.add(key)
        if cause != driver:
            continue
        for supplier, dates, shares in by_product[customer, product]:
            i = bisect_left(dates, day) - 1  # Relation must be public before the event date.
            if i >= 0:
                share = shares[dates[i]]
                if share > 0 and share >= minimum_share:
                    output[day, supplier] = output.get((day, supplier), 0.0) + share * revision
    return [(d.isoformat(), symbol, value if value > 0 else None)
            for (d, symbol), value in sorted(output.items())]


def write_scores(path: Path | str, rows: list[tuple[str, str, float | None]]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("available_on", "symbol", "score"))
        writer.writerows((d, s, "" if value is None else format(value, ".12g")) for d, s, value in rows)
