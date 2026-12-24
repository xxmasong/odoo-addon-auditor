"""Turn audit results into JSON and SARIF documents.

The CLI and the browser playground both call these functions, so an export from
the page is byte-for-byte what ``odoo-audit --format ...`` writes in CI.
"""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath

from odoo_auditor import __version__
from odoo_auditor.catalogue import RULES
from odoo_auditor.findings import Finding, Severity
from odoo_auditor.scanner import AddonReport

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
INFO_URI = "https://odoo-auditor.xenitsystems.com/rules.html"

_LEVEL = {
    Severity.CRITICAL: "error",
    Severity.HIGH: "error",
    Severity.MEDIUM: "warning",
    Severity.INFO: "note",
}
# GitHub code scanning sorts by this 0-10 score.
_SECURITY_SEVERITY = {
    Severity.CRITICAL: "9.5",
    Severity.HIGH: "7.5",
    Severity.MEDIUM: "5.0",
    Severity.INFO: "2.0",
}


def _uri(report: AddonReport, finding: Finding, base: Path | None) -> str:
    """Path of the finding's file relative to ``base`` (the repository root)."""
    absolute = report.path.parent / finding.path
    if base is None:
        return PurePosixPath(*Path(finding.path).parts).as_posix()
    try:
        rel = os.path.relpath(absolute.resolve(), base.resolve())
    except ValueError:  # different drive on Windows
        rel = str(absolute)
    return Path(rel).as_posix()


def summary(reports: list[AddonReport]) -> dict:
    counts = {s.value: 0 for s in Severity}
    for report in reports:
        for finding in report.findings:
            counts[finding.severity.value] += 1
    return {
        "addons": len(reports),
        "findings": sum(counts.values()),
        "by_severity": counts,
        "blocking_addons": [r.name for r in reports if r.blocking],
    }


def to_json(reports: list[AddonReport], *, target_series: str = "18.0") -> dict:
    """A self-describing report: per addon findings plus the rule texts used."""
    used = sorted({f.rule for r in reports for f in r.findings})
    return {
        "tool": {"name": "odoo-audit", "version": __version__},
        "target_series": target_series,
        "summary": summary(reports),
        "addons": [
            {
                "addon": r.name,
                "path": str(r.path),
                "worst": r.worst.value if r.worst else None,
                "findings": [_with_help(f) for f in r.findings],
            }
            for r in reports
        ],
        "rules": {rid: _rule_dict(rid) for rid in used if rid in RULES},
    }


def _with_help(finding: Finding) -> dict:
    data = finding.as_dict()
    rule = RULES.get(finding.rule)
    data["title"] = rule.title if rule else finding.rule
    data["help_url"] = f"{INFO_URI}#{finding.rule}"
    return data


def _rule_dict(rule_id: str) -> dict:
    rule = RULES[rule_id]
    return {
        "title": rule.title,
        "summary": rule.summary,
        "why": rule.why,
        "fix": rule.fix,
        "limits": list(rule.limits),
    }


def to_sarif(
    reports: list[AddonReport], *, base: Path | None = None, target_series: str = "18.0"
) -> dict:
    """A SARIF 2.1.0 log that GitHub code scanning accepts."""
    rule_ids = list(RULES)
    rules = []
    for rid in rule_ids:
        rule = RULES[rid]
        worst = min((Severity(s) for s in rule.severities), key=lambda s: s.rank)
        rules.append(
            {
                "id": rid,
                "name": rule.title.replace(" ", ""),
                "shortDescription": {"text": rule.title},
                "fullDescription": {"text": rule.summary},
                "help": {
                    "text": f"{rule.why}\n\nFix: {rule.fix}",
                    "markdown": (
                        f"{rule.why}\n\n**Fix:** {rule.fix}\n\n"
                        f"```\n{rule.bad}\n```\n\nbecomes\n\n```\n{rule.good}\n```"
                    ),
                },
                "helpUri": f"{INFO_URI}#{rid}",
                "defaultConfiguration": {"level": _LEVEL[worst]},
                "properties": {
                    "tags": ["odoo", "correctness"] + (["security"] if rid == "raw-sql" else []),
                    "security-severity": _SECURITY_SEVERITY[worst],
                },
            }
        )

    results = []
    for report in reports:
        for f in report.findings:
            message = f.message + (f" Fix: {f.remedy}" if f.remedy else "")
            result = {
                "ruleId": f.rule,
                "ruleIndex": rule_ids.index(f.rule) if f.rule in RULES else -1,
                "level": _LEVEL[f.severity],
                "message": {"text": message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {
                                "uri": _uri(report, f, base),
                                "uriBaseId": "%SRCROOT%",
                            },
                            "region": {"startLine": max(f.line, 1)},
                        }
                    }
                ],
                "properties": {"severity": f.severity.value, "addon": report.name},
            }
            if f.snippet:
                result["locations"][0]["physicalLocation"]["region"]["snippet"] = {
                    "text": f.snippet
                }
            if result["ruleIndex"] < 0:
                del result["ruleIndex"]
            results.append(result)

    return {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "odoo-audit",
                        "version": __version__,
                        "informationUri": INFO_URI,
                        "rules": rules,
                    }
                },
                "properties": {"targetSeries": target_series},
                "results": results,
            }
        ],
    }
