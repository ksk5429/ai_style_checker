"""Base checker interface — all checkers implement this protocol."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class Severity(Enum):
    """Issue severity level."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass(frozen=True)
class Issue:
    """A single flagged issue in the manuscript."""
    checker: str
    severity: Severity
    line: int
    message: str
    match: str = ""
    context: str = ""
    suggestion: str = ""


@dataclass(frozen=True)
class CheckerResult:
    """Result from a single checker run."""
    checker_name: str
    issues: tuple[Issue, ...] = ()
    metrics: dict[str, float | int | str] = field(default_factory=dict)
    summary: str = ""


# The end of a sentence: a mark and a blank, but not after "et al.", "Fig.", "e.g." and the like.
_SENTENCE_END = re.compile(
    r"(?<!\bal)(?<!\bFig)(?<!\bFigs)(?<!\bEq)(?<!\bEqs)(?<!\bRef)(?<!\bRefs)(?<!\bSec)(?<!\bNo)"
    r"(?<!\bvs)(?<!\bcf)(?<!\bapprox)(?<!\be\.g)(?<!\bi\.e)[.?!]\s")


def sentence_at(line: str, start: int, end: int) -> str:
    """Return the sentence of `line` that contains line[start:end]."""
    ends = [m.end() for m in _SENTENCE_END.finditer(line)]
    begin = max((e for e in ends if e <= start), default=0)
    stop = min((e for e in ends if e > end), default=len(line))
    return line[begin:stop].strip()


class Checker(Protocol):
    """Protocol that all checkers must satisfy."""

    name: str
    description: str

    def check(self, text: str, *, lines: list[str] | None = None) -> CheckerResult:
        """Run the check on the given text. Return structured result."""
        ...
