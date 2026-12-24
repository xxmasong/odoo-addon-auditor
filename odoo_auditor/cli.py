"""Command line entry point.

    odoo-audit /opt/odoo/addons/some_module
    odoo-audit /opt/odoo/addons --json
    odoo-audit /opt/odoo/addons --fail-on high
    odoo-audit addons/ --format sarif --output audit.sarif   # GitHub code scanning
    odoo-audit my_addon.zip
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from odoo_auditor import __version__
from odoo_auditor.archive import ArchiveError, extract
from odoo_auditor.findings import Severity
from odoo_auditor.report import to_json, to_sarif
from odoo_auditor.scanner import AddonReport, audit_path

_COLOUR = {
    Severity.CRITICAL: "\033[1;31m",
    Severity.HIGH: "\033[31m",
    Severity.MEDIUM: "\033[33m",
    Severity.INFO: "\033[36m",
}
_RESET = "\033[0m"


def _render(reports: list[AddonReport], *, use_colour: bool, verbose: bool) -> str:
    out: list[str] = []

    for report in reports:
        if not report.findings:
            out.append(f"{report.name}: clean")
            continue

        counts = ", ".join(
            f"{report.count(s)} {s.value}" for s in Severity if report.count(s)
        )
        out.append(f"\n{report.name} ({counts})")

        for finding in report.findings:
            tint = _COLOUR[finding.severity] if use_colour else ""
            reset = _RESET if use_colour else ""
            label = f"{tint}{finding.severity.value:>8}{reset}"
            out.append(f"  {label}  {finding.path}:{finding.line}  {finding.message}")
            if finding.snippet:
                out.append(f"            │ {finding.snippet}")
            if verbose and finding.remedy:
                out.append(f"            └ {finding.remedy}")

    total = sum(len(r.findings) for r in reports)
    blocking = sum(1 for r in reports if r.blocking)
    out.append(
        f"\n{len(reports)} addon(s), {total} finding(s), "
        f"{blocking} with a critical finding"
    )
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="odoo-audit",
        description=(
            "Audit Odoo addons for version-compatibility defects before installing "
            "them, in particular overrides of core methods that never call super()."
        ),
    )
    parser.add_argument(
        "path", type=Path, help="an addon directory, a directory of addons, or a .zip of either"
    )
    parser.add_argument(
        "--target", default="18.0", metavar="SERIES", help="Odoo series to check against"
    )
    parser.add_argument(
        "--format",
        choices=["text", "json", "sarif"],
        default="text",
        help="output format (sarif is for GitHub code scanning)",
    )
    parser.add_argument("--json", action="store_true", help="shorthand for --format json")
    parser.add_argument(
        "-o", "--output", type=Path, metavar="FILE", help="write the report to FILE"
    )
    parser.add_argument("--version", action="version", version=f"odoo-audit {__version__}")
    parser.add_argument(
        "--fail-on",
        choices=[s.value for s in Severity],
        default="critical",
        help="exit non-zero when a finding of this severity or worse is present",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="include remedies")
    parser.add_argument("--no-colour", action="store_true", help="disable colour")
    args = parser.parse_args(argv)

    if not args.path.exists():
        print(f"odoo-audit: {args.path} does not exist", file=sys.stderr)
        return 2

    if args.path.is_file() and args.path.suffix == ".zip":
        with tempfile.TemporaryDirectory() as tmp:
            try:
                root = extract(args.path, Path(tmp))
            except ArchiveError as exc:
                print(f"odoo-audit: {exc}", file=sys.stderr)
                return 2
            return _run(root, args, base=root)
    return _run(args.path, args, base=Path.cwd())


def _run(root: Path, args: argparse.Namespace, *, base: Path) -> int:
    reports = audit_path(root, target_series=args.target)

    if not reports:
        print(f"odoo-audit: no addon found under {args.path}", file=sys.stderr)
        return 2

    fmt = "json" if args.json else args.format
    if fmt == "json":
        text = json.dumps(to_json(reports, target_series=args.target), indent=2)
    elif fmt == "sarif":
        text = json.dumps(to_sarif(reports, base=base, target_series=args.target), indent=2)
    else:
        use_colour = not args.no_colour and not args.output and sys.stdout.isatty()
        text = _render(reports, use_colour=use_colour, verbose=args.verbose)

    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"odoo-audit: wrote {fmt} report to {args.output}", file=sys.stderr)
    else:
        print(text)

    threshold = Severity(args.fail_on)
    worst = min(
        (f.severity for r in reports for f in r.findings),
        key=lambda s: s.rank,
        default=None,
    )
    if worst is not None and worst.rank <= threshold.rank:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
