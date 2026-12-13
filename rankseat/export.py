"""Publish a complete offline report and machine-readable accounting records."""
import csv
import html
import json
import re
from pathlib import Path

from .analysis import COMPONENTS
from .engine import BOOKS

LABELS = ("Benchmark", "Ranked, fully invested", "Benchmark, matched exposure", "Ranked, cash hurdle")
STRATEGY_LABELS = {
    "cash": "Ranked, cash hurdle",
    "score": "Ranked, score hurdle",
    "none": "Ranked, seat-sized",
}
EFFECTS = ("Selection", "Cash exposure", "Interaction", "Net active")


def percent(x: float) -> str:
    return f"{100*x:,.2f}%"


def metric_table(stats: dict, strategy_label: str = LABELS[3]) -> str:
    labels = (*LABELS[:3], strategy_label)
    rows = []
    for i, k in enumerate(BOOKS):
        item = stats["books"][k]
        sharpe = "—" if item["sharpe"] is None else f'{item["sharpe"]:.2f}'
        cells = (percent(item["cagr"]), percent(item["max_drawdown"]), sharpe,
                 f'{item["annual_traded_notional"]:.2f}×')
        rows.append("<tr><th scope='row'>" + labels[i] + "</th>" +
                    "".join(f"<td>{v}</td>" for v in cells) + "</tr>")
    return "".join(rows)


def metric_rows(result):
    base = result["parameters"]
    scenarios = [("Base case", result["full"]),
                 ("Zero cost", result["stress"]["zero_cost"]),
                 (f"One-way cost {base['stress_bps']:g} bp", result["stress"]["higher_cost"]),
                 ("One extra month of signal delay", result["stress"]["one_extra_month"])]
    for value in result["regimes"].values():
        scenarios.append((f"{value['from']} to {value['to']}", value))
    rows = []
    for name, stats in scenarios:
        strategy = stats["books"]["selected_cash"]
        bench = stats["books"]["benchmark"]
        rows.append(f"<tr><th scope='row'>{name}</th><td>{percent(strategy['cagr'])}</td>"
                    f"<td>{percent(bench['cagr'])}</td><td>{percent(strategy['max_drawdown'])}</td></tr>")
    return "".join(rows)


def render_report(run, result, symbols):
    facts = result["full"]
    att = facts["attribution"]
    base = result["parameters"]
    cards = []
    for key, label in zip(COMPONENTS, EFFECTS):
        cards.append(f"<div class='effect'><span>{label}</span><strong>{100*att[key]:+.2f}</strong></div>")
    interval = result["annual_active_interval"]
    ci = "Available with at least 24 evaluated calendar months."
    if interval:
        ci = f"95% interval {100*interval['lower']:+.2f} to {100*interval['upper']:+.2f} annual log points, paired 12-month blocks."
    last = run.decisions[-1]
    rows = []
    for i, asset in enumerate(last.picks):
        weight = last.targets[-1][asset]
        rows.append(f"<tr><th scope='row'>{html.escape(symbols[asset-2])}</th>"
                    f"<td>{last.scores[i]:.5f}</td><td>{percent(last.momentum[i])}</td>"
                    f"<td>{percent(weight)}</td></tr>")
    if not rows:
        rows = ["<tr><td colspan='4'>No eligible scores at this cutoff.</td></tr>"]
    diagnostics = result["rank_ic"]
    record = [[run.prior_close.isoformat(), 1, 1, 1, 1]]
    record.extend([entry.day.isoformat(), *(round(x, 10) for x in entry.nav)] for entry in run.days)
    hurdle_mode = base.get("hurdle", "cash")
    strategy_label = STRATEGY_LABELS[hurdle_mode]
    if hurdle_mode == "cash":
        hurdle_note = f"Cash hurdle {percent(last.cash_return)}."
    elif hurdle_mode == "score":
        hurdle_note = f"Score hurdle > 0 (trailing cash {percent(last.cash_return)})."
    else:
        hurdle_note = f"No return hurdle (trailing cash {percent(last.cash_return)})."
    terms = {
        "label": html.escape(result["label"]), "from": facts["from"], "to": facts["to"],
        "cards": "".join(cards), "metric_rows": metric_table(facts, strategy_label),
        "scenario_rows": metric_rows(result), "strategy_label": strategy_label,
        "seats": base["seats"], "months": base["lookback"], "fee": f"{base['fee_bps']:g}",
        "interval": ci, "cutoff": last.cutoff, "fill": last.day, "hurdle_note": hurdle_note,
        "last_rows": "".join(rows), "events": result["rebalance_count"],
        "idle": result["seats_below_capacity_months"], "prefix": len(result["prefix_replays"]),
        "ic": "—" if diagnostics["mean"] is None else f"{diagnostics['mean']:+.3f}",
        "ic_count": diagnostics["valid_windows"],
        "score_source": "external scores" if result["scores_sha256"] else "trailing log returns",
        "hash": result["returns_sha256"][:16],
        "points": json.dumps(record, separators=(",", ":"), allow_nan=False),
    }
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(terms[m[1]]), template)


def write_tables(folder: Path | str, run, result: dict, symbols: tuple[str, ...]) -> None:
    folder = Path(folder)
    (folder / "summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    (folder / "report.html").write_text(render_report(run, result, symbols), encoding="utf-8")
    with (folder / "daily.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "cash_return"] + [f"{book}_{kind}" for book in BOOKS
                   for kind in ("nav", "fee", "traded_notional", "cash_weight")])
        for d in run.days:
            fields = zip(d.nav, d.fees, d.volume, d.cash_weight)
            w.writerow([d.day.isoformat(), d.cash_return, *(v for group in fields for v in group)])
    with (folder / "decisions.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["fill_date", "signal_cutoff", "eligible", "rank", "symbol",
                    "score", "trailing_return", "cash_hurdle", "strategy_weight"])
        for order in run.decisions:
            for i, asset in enumerate(order.picks):
                w.writerow([order.day, order.cutoff, order.eligible, i+1, symbols[asset-2],
                            order.scores[i], order.momentum[i], order.cash_return, order.targets[-1][asset]])
            w.writerow([order.day, order.cutoff, order.eligible, "", "cash", "", "",
                        order.cash_return, order.targets[-1][0]])
    with (folder / "attribution.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["month", *COMPONENTS], lineterminator="\n")
        w.writeheader()
        w.writerows(result["monthly"])
