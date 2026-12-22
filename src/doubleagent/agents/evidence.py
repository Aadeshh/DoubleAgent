"""Evidence check: drop findings whose quote is not really at the place they cite.

A finding is valid when its (non-blank) quote is a substring of the text at its ref:
- trace `<run_id>:<line>`: the initial run or a successful follow-up in this attempt.
- source `<relpath>:<line>`: that line as `read_file` returns it (without its cut
  marker). A quote of several lines must start on that line; their indentation is not
  compared. With a line range (`:13-14`, at most MAX_RANGE_LINES) on either kind, a
  one-line quote may be on any line of it; a longer one starts on its first line.
- report `<field>[<i>]`: item i of a list field of the initial report; a string item as is, an
  object item (e.g. a `NetworkEvent`) as its JSON, any of its string fields, or any
  list-of-string field joined with spaces (a process's argv as a command line).
  report `<field>` with no index: a string field (`stdout_tail`).
"""

import re
from collections import Counter
from typing import Literal

from pydantic import BaseModel

from doubleagent.sandbox.base import (
    MAX_PATTERN_CHARS,
    MAX_READ_LINES,
    BadRequest,
    Sandbox,
    SandboxError,
)
from doubleagent.schemas import BehaviorReport, Finding, RunParams


class AttemptSandbox:
    """Restrict agent tools and citation checks to this attempt's observations."""

    def __init__(self, backend: Sandbox, initial: BehaviorReport):
        self.backend = backend
        self.reports = [initial]
        self.evidence_counts: Counter[str] = Counter()

    def _check_sample(self, sample_id: str) -> None:
        if sample_id != self.reports[0].sample_id:
            raise BadRequest("sample outside this attempt")

    def run_sample(self, sample_id: str, params: RunParams) -> BehaviorReport:
        self._check_sample(sample_id)
        report = self.backend.run_sample(sample_id, params)
        self._check_sample(report.sample_id)
        self.reports.append(report)
        return report

    def search_trace(self, run_id: str, pattern: str) -> list[str]:
        if not any(r.run_id == run_id for r in self.reports):
            raise BadRequest("run outside this attempt")
        return self.backend.search_trace(run_id, pattern)

    def list_files(self, sample_id: str) -> list[str]:
        self._check_sample(sample_id)
        return self.backend.list_files(sample_id)

    def read_file(
        self, sample_id: str, path: str, start: int = 1, end: int = MAX_READ_LINES
    ) -> str:
        self._check_sample(sample_id)
        return self.backend.read_file(sample_id, path, start, end)

    def search_source(self, sample_id: str, pattern: str) -> list[str]:
        self._check_sample(sample_id)
        return self.backend.search_source(sample_id, pattern)

    def mcp_tool_list(self, sample_id: str) -> str:
        self._check_sample(sample_id)
        return self.backend.mcp_tool_list(sample_id)


# Small models cite ranges (`index.js:13-14`): a one-line quote may be on any line of
# one, a longer quote starts on its first line.
_LINE_REF = re.compile(r"(.+):([1-9][0-9]*)(?:-([1-9][0-9]*))?")
MAX_RANGE_LINES = 50


def _lines(m: re.Match) -> range:
    """The lines a ref names: one, or its range (empty when reversed or too long)."""
    first = int(m[2])
    last = int(m[3]) if m[3] else first
    return range(first, last + 1) if last - first < MAX_RANGE_LINES else range(0)


_REPORT_REF = re.compile(r"([a-z_]+)(?:\[([0-9]+)\])?")


def validate_findings(
    findings: list[Finding],
    sandbox: Sandbox,
    reports: list[BehaviorReport],
    *,
    stage: Literal["analyst", "verdict"] = "verdict",
    recorded_runs: tuple[str, ...] = (),
) -> tuple[list[Finding], int]:
    """The valid findings, in order, and the number of invalid ones. Never raises on
    bad findings: a malformed ref or a sandbox refusal makes that finding invalid."""
    valid = []
    # The case viewer replays from an attempt's recorded IDs without raw reports.
    run_ids = set(recorded_runs)
    if reports:
        run_ids.update(r.run_id for r in reports if r.sample_id == reports[0].sample_id)
    for f in findings:
        reason = _rejection(f, sandbox, reports, run_ids)
        if isinstance(sandbox, AttemptSandbox):
            sandbox.evidence_counts[f"{stage}.{reason or 'accepted'}"] += 1
        if reason is None:
            valid.append(f)
    return valid, len(findings) - len(valid)


def _rejection(
    f: Finding, sandbox: Sandbox, reports: list[BehaviorReport], run_ids: set[str]
) -> str | None:
    if not f.quote.strip():
        return "empty_quote"
    if not reports:
        return "no_report"
    try:
        if f.ref_kind == "report":
            if not _REPORT_REF.fullmatch(f.ref):
                return "invalid_ref"
            found = _in_report(f, reports[:1])
        else:
            m = _LINE_REF.fullmatch(f.ref)
            if not m or not _lines(m):
                return "invalid_ref"
            if f.ref_kind == "trace":
                if m[1] not in run_ids:
                    return "outside_attempt"
                found = _in_trace(f, sandbox, m)
            else:
                sample_id = reports[0].sample_id
                path = m[1]
                if path.startswith("source:"):
                    # A colon is legal in a POSIX filename. Reject a collision.
                    stripped = path.removeprefix("source:")
                    if not stripped or ":" in stripped:
                        return "invalid_ref"
                    files = sandbox.list_files(sample_id)
                    if path in files and stripped in files:
                        return "ambiguous_ref"
                    if stripped in files:
                        path = stripped
                found = _in_source(f, sandbox, sample_id, path, _lines(m))
        return None if found else "quote_not_found"
    except SandboxError:
        return "sandbox_refusal"
    except ValueError:  # integer conversion of excessively long line or index
        return "invalid_ref"


def _in_trace(f: Finding, sandbox: Sandbox, m: re.Match) -> bool:
    run_id = m[1]
    # ponytail: search returns at most MAX_SEARCH_RESULTS lines, so a quote prefix that
    # matches 50+ earlier lines drops a true finding; add a by-line trace read if seen.
    hits = sandbox.search_trace(run_id, _escaped_prefix(f.quote))
    for line in _lines(m):
        prefix = f"{run_id}:{line}: "
        if any(h.startswith(prefix) and f.quote in h[len(prefix) :] for h in hits):
            return True
    return False


def _escaped_prefix(quote: str) -> str:
    """`re.escape` of the longest leading part of `quote` that fits the pattern limit."""
    pattern = ""
    for ch in quote:
        escaped = re.escape(ch)
        if len(pattern) + len(escaped) > MAX_PATTERN_CHARS:
            break
        pattern += escaped
    return pattern


def _in_source(
    f: Finding, sandbox: Sandbox, sample_id: str, path: str, lines: range
) -> bool:
    line = lines[0]
    whole = f.quote.rstrip("\n")  # a copied line often keeps its newline
    quote_lines = whole.split("\n")
    if len(quote_lines) == 1:
        listed = sandbox.read_file(sample_id, path, lines[0], lines[-1]).split("\n")
        for n, got in zip(lines, listed, strict=False):
            if (
                got.startswith(f"{n}: ")
                and whole in _uncut(got.removeprefix(f"{n}: "))[0]
            ):
                return True
        return False
    # A multi-line quote starts at `line`; indentation is not compared.
    end = line + len(quote_lines) - 1
    quote = "\n".join(q.strip() for q in quote_lines)
    listed = sandbox.read_file(sample_id, path, line, end).split("\n")
    shown = []
    for n, got in zip(range(line, end + 1), listed, strict=False):
        if not got.startswith(f"{n}: "):
            break
        text, cut = _uncut(got.removeprefix(f"{n}: "))
        shown.append(text.strip())
        if cut:
            break
    return bool(quote_lines[0].strip()) and _starts_on_first_line(
        quote, "\n".join(shown)
    )


_CUT_MARK = re.compile(r" \[cut: line has [0-9]+ chars\]$")


def _uncut(shown: str) -> tuple[str, bool]:
    """A line as `read_file` showed it without `text.cut_line`'s marker, and whether it
    was cut: the marker is the sandbox's, never file text."""
    text = _CUT_MARK.sub("", shown)
    return text, text != shown


def _starts_on_first_line(quote: str, text: str) -> bool:
    """`quote` is in `text` and begins on its first line."""
    at = text.find(quote)
    return at != -1 and "\n" not in text[:at]


def _in_report(f: Finding, reports: list[BehaviorReport]) -> bool:
    m = _REPORT_REF.fullmatch(f.ref)
    # sample_id is the package's name, not behavior; quoting it could carry the id.
    if not m or m[1] not in BehaviorReport.model_fields or m[1] == "sample_id":
        return False
    field, index = m[1], m[2]
    for report in reports:
        value = getattr(report, field)
        if index is None:
            texts = [value] if isinstance(value, str) else []
        elif isinstance(value, list) and int(index) < len(value):
            texts = _report_item_texts(value[int(index)])
        else:
            texts = []
        if any(f.quote in t for t in texts):
            return True
    return False


def _report_item_texts(item: object) -> list[str]:
    if isinstance(item, BaseModel):
        fields = []
        for v in item.model_dump().values():
            if isinstance(v, str):
                fields.append(v)
            elif isinstance(v, list) and all(isinstance(x, str) for x in v):
                fields.append(" ".join(v))  # argv as a command line: "node index.js"
        return [item.model_dump_json(), *fields]
    return [str(item)]
