"""Command-line interface for offline research."""
import argparse
import csv
import filecmp
import shutil
import sys
import uuid
from pathlib import Path

from . import __version__
from .data import load_market, load_scores
from .demo import write_demo
from .engine import HURDLES, Rule
from .export import write_tables
from .study import investigate
from .supply import supplier_rows, write_scores


def parser():
    p = argparse.ArgumentParser(prog="rankseat", description="Attribute a ranked portfolio's net performance.")
    p.add_argument("--version", action="version", version=__version__)
    commands = p.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="run the deterministic fictional example")
    run = commands.add_parser("run", help="study your own adjusted daily returns")
    for cmd in (demo, run):
        cmd.add_argument("--out", type=Path, default=Path("runs/demo" if cmd is demo else "runs/study"))
        cmd.add_argument("--seats", type=int, default=2, help="maximum positions (default 2)")
        cmd.add_argument("--lookback", type=int, default=12, help="full calendar months in the trailing window")
        cmd.add_argument("--lag-months", type=int, default=0, help="additional complete months to lag inputs")
        cmd.add_argument("--hurdle", choices=HURDLES, default="cash",
                         help="seat filter for the final book: cash (default), score (>0) or none")
        cmd.add_argument("--fee-bps", type=float, default=10)
        cmd.add_argument("--stress-bps", type=float)
        cmd.add_argument("--start", help="evaluation start month, YYYY-MM")
        cmd.add_argument("--end", help="evaluation end month, YYYY-MM")
        cmd.add_argument("--split", help="also report the periods before and from this YYYY-MM")
        cmd.add_argument("--scores", type=Path, help="optional dated signal scores")
        cmd.add_argument("--score-age", type=int, default=90, help="maximum calendar days since a score update")
    run.add_argument("--returns", type=Path, required=True)
    run.add_argument("--label", default="User data", help="display name in the report")
    supply = commands.add_parser("supply", help="project classified customer guidance onto suppliers")
    supply.add_argument("--links", type=Path, required=True)
    supply.add_argument("--events", type=Path, required=True)
    supply.add_argument("--out", type=Path, required=True)
    supply.add_argument("--driver", choices=["volume", "price", "cost"], default="volume")
    supply.add_argument("--minimum-share", type=float, default=.10)
    return p


def publish(stage, target):
    if not target.exists():
        try:
            stage.rename(target)
            return
        except OSError:
            if not target.exists():
                raise
    if not target.is_dir():
        raise ValueError("output path is a file")
    expected = sorted(p.name for p in stage.iterdir())
    if expected == sorted(p.name for p in target.iterdir()) and all(
        (target / name).is_file() and filecmp.cmp(stage / name, target / name, shallow=False)
        for name in expected
    ):
        return
    raise ValueError("output already exists with different content. Choose another --out directory")


def run_command(args):
    dest = args.out.resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Keep the same filesystem and inherited permissions as the final report.
    stage = dest.parent / (".rankseat-" + uuid.uuid4().hex)
    stage.mkdir()
    try:
        if args.command == "demo":
            source = stage / "demo-returns.csv"
            write_demo(source)
            label = "Fictional market · offline example"
        else:
            source = args.returns
            label = args.label
        market = load_market(source)
        scores = load_scores(args.scores, market.symbols) if args.scores else None
        rule = Rule(args.seats, args.lookback, args.lag_months, args.score_age, args.hurdle)
        ledger, result = investigate(market, rule=rule, scores=scores, start=args.start,
                                     end=args.end, split=args.split, fee_bps=args.fee_bps,
                                     stress_bps=args.stress_bps, label=label)
        write_tables(stage, ledger, result, market.symbols)
        publish(stage, dest)
    finally:
        if stage.is_dir():
            shutil.rmtree(stage)
    active = result["full"]["attribution"]["total"] * 100
    print(f"{result['full']['sessions']} sessions | {len(ledger.decisions)} rebalances | "
          f"net active {active:+.2f} log points")
    print(dest / "report.html")


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "supply":
            rows = supplier_rows(args.links, args.events, args.driver, args.minimum_share)
            write_scores(args.out, rows)
            print(f"{len(rows)} dated supplier scores written to {args.out}")
        else:
            run_command(args)
    except (OSError, ValueError, csv.Error, OverflowError) as exc:
        print(f"rankseat: {exc}", file=sys.stderr)
        return 2
    return 0
