"""EvalSpindle public SDK."""

__version__ = "1.0.0rc3"

from .adapters.registry import Registry
from .benchmarks.catalog import builtin
from .core.analysis import Analysis, Scenario, analyze
from .core.definitions import dump_suite, load_suite, parse_suite
from .core.divergence import Divergence, first_difference
from .core.metrics import check_gate, compare
from .core.models import (
    AgentSpec,
    Call,
    Environment,
    Gate,
    Limits,
    Plan,
    Price,
    Reply,
    Rule,
    Suite,
    Task,
    Turn,
    Usage,
)
from .core.reliability import RepeatPolicy, StabilityReport, TaskStability, diagnose_stability
from .core.report import Report, compare_reports
from .core.workspace import Tool
from .runners.engine import Engine, Progress
from .storage.database import Store

__all__ = [
    "AgentSpec",
    "Analysis",
    "Call",
    "Divergence",
    "Engine",
    "Environment",
    "Gate",
    "Limits",
    "Plan",
    "Price",
    "Progress",
    "Registry",
    "RepeatPolicy",
    "Reply",
    "Report",
    "Rule",
    "Scenario",
    "StabilityReport",
    "Store",
    "Suite",
    "Task",
    "TaskStability",
    "Tool",
    "Turn",
    "Usage",
    "analyze",
    "builtin",
    "check_gate",
    "compare",
    "compare_reports",
    "diagnose_stability",
    "dump_suite",
    "first_difference",
    "load_suite",
    "parse_suite",
]
