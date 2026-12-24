#!/usr/bin/env python3
"""Print the auditor's score on samples/ and optionally rewrite the results table.

    python scripts/measure.py            # print
    python scripts/measure.py --write    # also update docs/FALSE-POSITIVES.md
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from odoo_auditor.measure import score  # noqa: E402


def table(s) -> str:
    rows = [
        "| Measure | Count |",
        "| --- | --- |",
        f"| Planted defects reported (true positives) | {len(s.true_positives)} |",
        f"| Findings that were wrong (false positives) | {len(s.false_positives)} |",
        f"| Look-alike traps correctly left alone | {len(s.traps_passed)} |",
        f"| Known misses (defects the rules do not cover) | {len(s.known_misses)} |",
        f"| Unexpected misses | {len(s.unexpected_misses)} |",
        f"| Precision | {s.precision:.0%} |",
        f"| Recall on planted plus known defects | {s.recall:.0%} |",
        "",
        "False positives:",
        "",
    ]
    rows += [f"- `{p}:{line}` {rule} ({sev}, {why})" for p, line, rule, sev, why in s.false_positives]
    rows += ["", "Known misses:", ""]
    rows += [f"- `{p}:{line}` {rule}" for p, line, rule in s.known_misses]
    return "\n".join(rows)


def main() -> int:
    s = score(ROOT / "samples")
    text = table(s)
    print(text)
    if "--write" in sys.argv:
        doc = ROOT / "docs" / "FALSE-POSITIVES.md"
        body = doc.read_text(encoding="utf-8")
        new = re.sub(
            r"<!-- results -->.*<!-- /results -->",
            f"<!-- results -->\n{text}\n<!-- /results -->",
            body,
            flags=re.S,
        )
        doc.write_text(new, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
