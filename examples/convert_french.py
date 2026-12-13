"""Convert user-supplied Kenneth French daily ZIPs to RankSeat's returns CSV."""
import argparse
import csv
import io
import math
from pathlib import Path
import re
from zipfile import ZipFile


def lines(path):
    with ZipFile(path) as z:
        files = [n for n in z.namelist() if n.lower().endswith(".csv") and not n.startswith("__")]
        if len(files) != 1:
            raise ValueError(f"{path.name} must contain one CSV")
        with z.open(files[0]) as f:
            for line in io.TextIOWrapper(f, encoding="utf-8-sig"):
                yield line.rstrip("\r\n")


def block(path, column, heading=None):
    header = None
    found = heading is None
    for line in lines(path):
        if heading and line.strip().lower() == heading:
            found = True
            continue
        if not found:
            continue
        if header is None:
            if line.startswith(column):
                header = next(csv.reader([line]))
                yield [x.strip() for x in header]
        elif re.match(r"^\s*\d{8},", line):
            yield next(csv.reader([line]))
        elif line.strip() == "":
            break
    if header is None:
        raise ValueError(f"missing expected daily block in {path.name}")


def converted(industries, factors, since, until, out):
    if not 1900 <= since <= until <= 2100:
        raise ValueError("invalid start/end year")
    sectors = block(industries, ",Agric", "average value weighted returns -- daily")
    risk = block(factors, ",Mkt-RF")
    names = next(sectors)
    factors_header = next(risk)
    positions = [factors_header.index(k) for k in ("Mkt-RF", "RF")]
    table = {}
    for row in risk:
        if since <= int(row[0][:4]) <= until:
            market, cash = (float(row[i]) for i in positions)
            if not all(math.isfinite(x) and x > -99.99 for x in (market, cash)):
                raise ValueError(f"missing risk factor on {row[0]}")
            table[row[0]] = cash, market + cash
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["date", "cash", "benchmark", *names[1:]])
    count = 0
    for row in sectors:
        stamp = row[0].strip()
        if not since <= int(stamp[:4]) <= until:
            continue
        if len(row) != len(names) or stamp not in table:
            raise ValueError(f"inconsistent industry or factor row on {stamp}")
        values = [float(x) for x in row[1:]]
        if any(not math.isfinite(x) or x <= -99.99 for x in values):
            raise ValueError(f"missing industry return on {stamp}. Choose a window with complete observations")
        writer.writerow([f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:]}",
                         *(format(x/100, ".10g") for x in (*table.pop(stamp), *values))])
        count += 1
    if not count or table:
        raise ValueError("unmatched dates or empty input window")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--industries", required=True, type=Path)
    parser.add_argument("--factors", required=True, type=Path)
    parser.add_argument("--since", type=int, default=1988)
    parser.add_argument("--until", type=int, default=2025)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.exists():
        parser.error("output file exists. Select a fresh file")
    buffer = io.StringIO(newline="")
    count = converted(args.industries, args.factors, args.since, args.until, buffer)
    with args.out.open("x", encoding="utf-8", newline="") as out:
        try:
            out.write(buffer.getvalue())
        except OSError:
            out.close()
            args.out.unlink()
            raise
    print(f"{count} daily rows written to {args.out}")


if __name__ == "__main__":
    main()
