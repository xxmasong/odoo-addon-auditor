"""Score the auditor against hand-marked sample addons.

Each sample line can carry a comment marker:

* ``expect: <rule>``  a planted defect the rule should report on this line
* ``trap: <rule>``    a look-alike that is correct; a finding here is a false positive
* ``missed: <rule>``  a real defect the rule is known not to catch

Findings on unmarked lines also count as false positives.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from odoo_auditor.scanner import audit_path

_MARKER = re.compile(r"\b(expect|trap|missed):\s*([a-z-]+(?:\s*,\s*[a-z-]+)*)")


@dataclass
class Score:
    true_positives: list[tuple] = field(default_factory=list)
    false_positives: list[tuple] = field(default_factory=list)
    unexpected_misses: list[tuple] = field(default_factory=list)
    known_misses: list[tuple] = field(default_factory=list)
    traps_passed: list[tuple] = field(default_factory=list)

    @property
    def precision(self) -> float:
        found = len(self.true_positives) + len(self.false_positives)
        return len(self.true_positives) / found if found else 1.0

    @property
    def recall(self) -> float:
        real = len(self.true_positives) + len(self.unexpected_misses) + len(self.known_misses)
        return len(self.true_positives) / real if real else 1.0


def markers(root: Path) -> dict[tuple[str, int], list[tuple[str, str]]]:
    found: dict[tuple[str, int], list[tuple[str, str]]] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in {".py", ".xml", ".csv"}:
            continue
        rel = path.relative_to(root).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in _MARKER.finditer(line):
                for rule in match.group(2).split(","):
                    found.setdefault((rel, number), []).append((match.group(1), rule.strip()))
    return found


def score(root: Path) -> Score:
    marks = markers(root)
    result = Score()
    expected = Counter()
    for (path, line), items in marks.items():
        for kind, rule in items:
            if kind == "expect":
                expected[(path, line, rule)] += 1
            elif kind == "missed":
                result.known_misses.append((path, line, rule))

    triggered_traps = set()
    for report in audit_path(root):
        for f in report.findings:
            key = (f.path, f.line, f.rule)
            if expected[key] > 0:
                expected[key] -= 1
                result.true_positives.append((*key, f.severity.value))
                continue
            traps = [r for k, r in marks.get((f.path, f.line), []) if k == "trap"]
            why = "trap" if f.rule in traps else "unmarked"
            if why == "trap":
                triggered_traps.add(key)
            result.false_positives.append((*key, f.severity.value, why))

    for key, left in expected.items():
        result.unexpected_misses.extend([key] * left)
    for (path, line), items in marks.items():
        for kind, rule in items:
            if kind == "trap" and (path, line, rule) not in triggered_traps:
                result.traps_passed.append((path, line, rule))
    return result
