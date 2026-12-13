import csv
import io
import json
import math
import random
import shutil
import tempfile
import unittest
import uuid
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import rankseat
from rankseat.analysis import active_interval, attribute, monthly_attribution, rank_correlation, summarize
from rankseat.cli import main
from rankseat.data import Market, Scores, load_market, load_scores
from rankseat.engine import History, Rule, make_targets, rebalance, replay
from rankseat.study import investigate, prefix_audit
from rankseat.supply import supplier_rows, write_scores

ROOT = Path(__file__).resolve().parents[1]


def sample_market():
    rng = random.Random(31)
    day = date(2018, 1, 1)
    dates, returns = [], []
    while day < date(2022, 1, 1):
        if day.weekday() < 5:
            common = rng.uniform(-.012, .012)
            vals = [common+rng.uniform(-.01, .01) for _ in range(3)]
            dates.append(day)
            returns.append((.00008, common, *vals))
        day += timedelta(days=1)
    return Market(("A", "B", "C"), tuple(dates), tuple(returns), "fixture")


class AccountingTests(unittest.TestCase):
    def test_full_investment_after_entry_fee(self):
        amounts, fee, traded = rebalance([1, 0], [0, 1], .01)
        self.assertAlmostEqual(sum(amounts), 1/1.01)
        self.assertAlmostEqual(fee, traded * .01)

    def test_sell_pay_fees_on_sale_only(self):
        amounts, fee, traded = rebalance([0, 2], [1, 0], .01)
        self.assertEqual(amounts, [1.98, 0])
        self.assertEqual((fee, traded), (.02, 2))

    def test_self_financing_after_drift(self):
        old = [.1, .53, .68]
        new, fee, traded = rebalance(old, [.2, .4, .4], .1)
        self.assertAlmostEqual(sum(new) + fee, sum(old), places=12)
        self.assertAlmostEqual(traded, abs(new[1]-old[1]) + abs(new[2]-old[2]))

    def test_signal_cutoff_and_first_fill(self):
        m = sample_market()
        d = History(m).decisions(Rule(2, 2), "2019-01", "2019-02")
        self.assertEqual(d[0].cutoff.isoformat(), "2018-12-31")
        r = replay(m, d, "2019-02", 10)
        self.assertAlmostEqual(r.days[0].nav[0], (1+.00008)/1.001)
        self.assertEqual(r.days[1].volume, (0, 0, 0, 0))
        self.assertAlmostEqual(r.days[1].nav[0], r.days[0].nav[0]*(1+m.returns[d[0].row+1][1]))

    def test_target_controls_compare_same_rebalance_exposure(self):
        broad, ranked, matched, strategy = make_targets(5, (2, 3), (3,), 2)
        self.assertEqual((ranked[2], ranked[3]), (.5, .5))
        self.assertEqual(matched[:2], (.5, .5))
        self.assertEqual(strategy, (.5, 0, 0, .5, 0))
        self.assertEqual(sum(broad), 1)

    def test_implicit_cash_and_empty_selection_fallback(self):
        b, s, cash, out = make_targets(4, (), (), 2)
        self.assertEqual(b, s)
        self.assertEqual(cash, out)
        self.assertEqual(out[0], 1)
        self.assertEqual(make_targets(4, (2,), (2,), 2)[3][0], .5)


class DataTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.gettempdir()) / ("rankseat-test-" + uuid.uuid4().hex)
        self.folder.mkdir()
        self.addCleanup(shutil.rmtree, self.folder)

    def save(self, content, name="case.csv"):
        path = self.folder / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_accept_prelaunch_blank_reject_interior_gap(self):
        header = "date,cash,benchmark,A\n"
        start = header+"2020-01-02,0,0,\n2020-01-03,0,0,.01\n"
        self.assertIsNone(load_market(self.save(start)).returns[0][2])
        with self.assertRaisesRegex(ValueError, "missing return"):
            load_market(self.save(start+"2020-01-06,0,0,\n"))

    def test_invalid_dates_numbers_and_schema(self):
        for row in ("2020-01-02,0,0,nan", "2020-01-03,0,0,-1", "2020-04-01,0,0,.01",
                    "2020-01-01,0,0,.02", "2020-01-02,0,0,0", "2020-01-03,0,0,0,0"):
            with self.subTest(row=row), self.assertRaises(ValueError):
                load_market(self.save("date,cash,benchmark,A\n2020-01-02,0,0,0\n"+row+"\n"))
        for name in ("cash", "=ABC", "ABC "):
            with self.subTest(name=name), self.assertRaises(ValueError):
                load_market(self.save(f"date,cash,benchmark,{name}\n2020-01-02,0,0,.1\n"))

    def test_asof_scores_expire_and_retract(self):
        scores = load_scores(
            self.save("available_on,symbol,score\n2020-01-10,A,7\n2020-01-15,A,\n2020-01-20,A,11\n"),
            ["A"],
        )
        self.assertIsNone(scores.asof("A", date(2020,1,9), 100))
        self.assertEqual(scores.asof("A", date(2020,1,10), 0), 7)
        self.assertIsNone(scores.asof("A", date(2020,1,16), 100))
        self.assertIsNone(scores.asof("A", date(2020,1,29), 8))
        self.assertIsNone(scores.through(date(2020,1,19)).asof("A", date(2020,1,20), 100))
        self.assertEqual(scores.through(date(2020,1,14)).asof("A", date(2020,1,20), 100), 7)

    def test_duplicate_score_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate score"):
            load_scores(self.save("available_on,symbol,score\n2020-01-10,A,1\n2020-01-10,A,2\n"), ["A"])

    def test_disclosures_same_day_and_retractions(self):
        directory = ROOT / "examples" / "supply"
        values = {(d,s): v for d,s,v in supplier_rows(directory/"links.csv", directory/"events.csv")}
        self.assertNotIn(("2020-03-20","Ember"), values)
        self.assertNotIn(("2021-02-17","Delta"), values)
        self.assertAlmostEqual(values["2017-03-10","Atlas"], .32*.08)
        self.assertNotIn(("2018-04-12","Atlas"), values)
        controls = supplier_rows(directory/"links.csv", directory/"events.csv", "price")
        self.assertTrue(all(day=="2018-04-12" for day, _, _ in controls))
        self.assertEqual(len(controls), 2)

    def test_negative_guidance_retires_prior_score_and_nets_same_day(self):
        links = self.save(
            "available_on,customer,product,supplier,revenue_share\n"
            "2019-01-01,C1,chips,A,0.20\n"
            "2019-01-01,C2,chips,A,0.30\n",
            "links.csv",
        )
        events = self.save(
            "available_on,customer,product,driver,revision\n"
            "2020-01-10,C1,chips,volume,0.10\n"
            "2020-01-25,C1,chips,volume,-0.05\n"
            "2020-03-05,C1,chips,volume,0.10\n"
            "2020-03-05,C2,chips,volume,-0.10\n",
            "events.csv",
        )
        rows = supplier_rows(links, events)
        self.assertEqual(len(rows), 3)
        self.assertAlmostEqual(rows[0][2], 0.02)
        self.assertIsNone(rows[1][2])
        self.assertIsNone(rows[2][2])
        out = self.folder / "scores.csv"
        write_scores(out, rows)
        loaded = load_scores(out, ["A"])
        self.assertAlmostEqual(loaded.asof("A", date(2020, 1, 20), 90), 0.02)
        self.assertIsNone(loaded.asof("A", date(2020, 1, 31), 90))
        self.assertIsNone(loaded.asof("A", date(2020, 3, 10), 90))

    def test_cli_snapshot_rerun_and_conflict(self):
        sample = self.folder / "returns.csv"
        market = sample_market()
        with sample.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["date", "cash", "benchmark", *market.symbols])
            for d, row in zip(market.dates, market.returns):
                w.writerow([d, *row])
        dest = self.folder/"output"
        args = ["run", "--returns", str(sample), "--out", str(dest), "--lookback","2", "--label", "<Example>"]
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(args), 0)
            self.assertEqual(main(args), 0)
            content = (dest/"summary.json").read_bytes()
            self.assertEqual(main([*args, "--fee-bps", "45"]), 2)
        self.assertEqual((dest/"summary.json").read_bytes(), content)
        html_text = (dest/"report.html").read_text(encoding="utf-8")
        self.assertIn("&lt;Example&gt;", html_text)
        self.assertIn("#performance tbody tr:last-child", html_text)
        self.assertNotIn("}tbody tr:last-child{", html_text)
        self.assertEqual(len(json.loads(content)["prefix_replays"]), 3)
        self.assertFalse(any(self.folder.glob(".rankseat-*")))


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.market = sample_market()
        cls.rule = Rule(2, 3)
        cls.ledger, cls.result = investigate(cls.market, rule=cls.rule, start="2019-01",
                                         end="2021-12", split="2021-01")

    def test_attribution_telescopes_and_adds(self):
        monthly = monthly_attribution(self.ledger)
        full = self.result["full"]["attribution"]
        for name in full:
            self.assertAlmostEqual(sum(m[name] for m in monthly), full[name])
        self.assertAlmostEqual(full["selection"]+full["cash"]+full["interaction"], full["total"])
        self.assertAlmostEqual(full["total"], math.log(self.ledger.days[-1].nav[3]/self.ledger.days[-1].nav[0]))
        self.assertEqual(attribute([.2,.2,.2,.2])["total"], 0)

    def test_first_loss_counts_in_drawdown(self):
        first = replace(self.ledger.days[0], nav=(.9,)*4)
        only = replace(self.ledger, days=(first,))
        self.assertAlmostEqual(summarize(only)["books"]["benchmark"]["max_drawdown"], -.1)

    def test_lag_moves_cutoff_not_execution(self):
        original = self.ledger.decisions[0]
        delayed = History(self.market).decisions(Rule(2,3,1), "2019-01","2019-01")[0]
        self.assertEqual(original.day, delayed.day)
        self.assertEqual(delayed.cutoff, date(2018,11,30))

    def test_future_shock_cannot_change_past(self):
        stop = self.market.dates.index(date(2020,1,6))
        revised = tuple(tuple(v+.002 for v in row) for row in self.market.returns[stop:])
        changed = replace(self.market, returns=self.market.returns[:stop]+revised)
        other = History(changed).decisions(self.rule, "2019-01", "2021-12")
        self.assertEqual(tuple(other[:13]), self.ledger.decisions[:13])

    def test_prefix_audit_detects_corrupted_ledger(self):
        original = self.ledger
        wrong = replace(original.days[0], nav=(999.0,)*4)
        with self.assertRaisesRegex(ValueError, "prefix replay diverged"):
            prefix_audit(self.market, None, self.rule, replace(original, days=(wrong, *original.days[1:])), "2019-01", 10)

    def test_costs_and_period_split(self):
        base = self.result["full"]["books"]["selected_cash"]["growth"]
        stress = self.result["stress"]
        self.assertGreater(stress["zero_cost"]["books"]["selected_cash"]["growth"], base)
        self.assertLess(stress["higher_cost"]["books"]["selected_cash"]["growth"], base)
        left, right = self.result["regimes"].values()
        self.assertEqual(left["sessions"]+right["sessions"], len(self.ledger.days))
        self.assertAlmostEqual((1+left["books"]["selected_cash"]["growth"])*
                               (1+right["books"]["selected_cash"]["growth"]), 1+base)

    def test_ic_ties_and_constant_scores(self):
        self.assertAlmostEqual(rank_correlation([2,1,2], [1,2,1]), -1)
        self.assertIsNone(rank_correlation([1,1,1], [0,1,2]))
        self.assertEqual(len(self.result["rank_ic"]["windows"]), len(self.ledger.decisions)-1)

    def test_bootstrap_short_constant_and_deterministic(self):
        self.assertIsNone(active_interval([{"total":.01}]*23))
        b = active_interval([{"total":.01}]*26)
        self.assertAlmostEqual(b["lower"], .12)
        self.assertAlmostEqual(b["upper"], .12)
        self.assertEqual(b,active_interval([{"total":.01}]*26))

    def test_hurdle_modes_and_public_api(self):
        for symbol in rankseat.__all__:
            self.assertTrue(hasattr(rankseat, symbol))
        with self.assertRaises(ValueError):
            Rule(2, 3, hurdle="invalid")
        scores = Scores({
            "A": ((date(2018, 12, 20),), (2.0,)),
            "B": ((date(2018, 12, 20),), (-0.5,)),
        }, "fixture")
        none_dec = History(self.market).decisions(Rule(2, 3, hurdle="none"), "2019-01", "2019-01", scores)[0]
        score_dec = History(self.market).decisions(Rule(2, 3, hurdle="score"), "2019-01", "2019-01", scores)[0]
        self.assertEqual(len(none_dec.passed), 2)
        self.assertEqual(len(score_dec.passed), 1)
        self.assertAlmostEqual(score_dec.targets[-1][0], 0.5)
        with self.assertRaisesRegex(ValueError, "1 boundary"):
            investigate(self.market, rule=Rule(2, 12), start="2019-01", end="2019-06")
