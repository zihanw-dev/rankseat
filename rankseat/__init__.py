"""RankSeat portfolio attribution."""
__version__ = "0.1.0"

from .analysis import COMPONENTS, active_interval, attribute, monthly_attribution, rank_correlation, summarize
from .data import Market, Scores, load_market, load_scores
from .demo import write_demo
from .engine import BOOKS, HURDLES, Day, Decision, History, Rule, Run, rebalance, replay
from .export import render_report, write_tables
from .study import investigate, prefix_audit, score_diagnostics
from .supply import supplier_rows, write_scores

__all__ = [
    "BOOKS",
    "COMPONENTS",
    "HURDLES",
    "Day",
    "Decision",
    "History",
    "Market",
    "Rule",
    "Run",
    "Scores",
    "__version__",
    "active_interval",
    "attribute",
    "investigate",
    "load_market",
    "load_scores",
    "monthly_attribution",
    "prefix_audit",
    "rank_correlation",
    "rebalance",
    "render_report",
    "replay",
    "score_diagnostics",
    "summarize",
    "supplier_rows",
    "write_demo",
    "write_scores",
    "write_tables",
]
