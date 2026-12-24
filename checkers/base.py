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
    """A single flagged issue in the manuscript.

    `context` is the whole sentence with the match, because sentence_evolver rewrites
    that text. It stays empty for an issue about a paragraph or the whole manuscript.
    """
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


# From a "---" on the first line to the next line that is only "---" or "...".
_FRONTMATTER = re.compile(r"---[ \t]*\n(?:.*\n)*?(?:---|\.\.\.)[ \t]*(?:\n|$)")


def blank_frontmatter(text: str) -> str:
    """Blank out YAML frontmatter; its line breaks stay, so line numbers match the file."""
    header = _FRONTMATTER.match(text)
    if not header:
        return text
    return "\n" * header.group().count("\n") + text[header.end():]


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


# Lines that stand alone, and the marks that open a list item or a quote.
_ALONE = re.compile(r"\s*(?:$|#|\||!\[|\$\$|```|:::|\\(?:begin|end|(?:sub)*section)\b)")
_MARKS = re.compile(r"(?:\s*(?:>|[-*+]\s|\d+[.)]\s))+")


def _ends_sentence(line: str) -> bool:
    line = line.rstrip() + " "
    return _SENTENCE_END.search(line, max(len(line) - 2, 0)) is not None


def sentence_in(lines: list[str], line_num: int, start: int, end: int) -> str:
    """Return the sentence around columns start:end of line `line_num` (the first line is 1).

    A sentence that is wrapped over several lines keeps its line breaks, so it can be
    found and replaced in the source. The mark of a list item or a quote is left out.
    """
    first = last = line_num - 1
    if not _ALONE.match(lines[first]):
        while (first > 0 and not _MARKS.match(lines[first]) and not _ALONE.match(lines[first - 1])
               and not _ends_sentence(lines[first - 1])):
            first -= 1
        while (last + 1 < len(lines) and not _ends_sentence(lines[last])
               and not _MARKS.match(lines[last + 1]) and not _ALONE.match(lines[last + 1])):
            last += 1
    text = "\n".join(lines[first:last + 1])
    offset = sum(len(line) + 1 for line in lines[first:line_num - 1])
    marks = _MARKS.match(text)
    if marks and marks.end() <= start + offset:
        text, offset = text[marks.end():], offset - marks.end()
    return sentence_at(text, start + offset, end + offset)


class Checker(Protocol):
    """Protocol that all checkers must satisfy."""

    name: str
    description: str

    def check(self, text: str, *, lines: list[str] | None = None) -> CheckerResult:
        """Run the check on the given text. Return structured result."""
        ...
