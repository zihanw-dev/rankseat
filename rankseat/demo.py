"""Deterministic, fictional daily returns for the offline example."""
import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path


def write_demo(path: Path | str) -> None:
    path = Path(path)
    rng = random.Random(703)
    names = ("Atlas", "Birch", "Cobalt", "Delta", "Ember", "Flint")
    day = date(2014, 1, 1)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("date", "cash", "benchmark", *names))
        session = 0
        while day <= date(2025, 12, 31):
            if day.weekday() < 5:
                common = .00029 + rng.gauss(0, .0071)
                if date(2018, 7, 1) <= day < date(2019, 5, 1):
                    common -= .0015
                if date(2020, 3, 1) <= day < date(2020, 4, 1):
                    common -= .008
                if date(2020, 4, 1) <= day < date(2020, 6, 1):
                    common += .004
                risky = [common + .00085*math.sin(session/180 + j)
                         + rng.gauss(0, .0048) for j in range(len(names))]
                cash = .00007 + .000035*math.sin(session/270)
                benchmark = sum(risky) / len(risky)
                writer.writerow([day.isoformat(), *(f"{v:.9f}" for v in (cash, benchmark, *risky))])
                session += 1
            day += timedelta(days=1)
