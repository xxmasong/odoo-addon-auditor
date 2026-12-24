"""Flag SQL built by string formatting and passed to ``cr.execute``.

Odoo's cursor takes parameters separately: ``cr.execute(query, params)``. When
the query itself is assembled with an f-string, ``%`` or ``.format()``, any value
that reaches it from a record or a request becomes part of the SQL text. The ORM
never does this, so the pattern only appears in hand-written queries, which is
where reviews most often miss it.

Constant table or column names are sometimes interpolated on purpose. The rule
cannot tell a constant from user input, so it reports those too; the remedy
explains how to use ``psycopg2.sql`` or ``odoo.tools.SQL`` instead.
"""

from __future__ import annotations

import ast
from pathlib import Path

from odoo_auditor.findings import Finding, Severity

RULE = "raw-sql"


def _is_execute(call: ast.Call) -> bool:
    func = call.func
    if not isinstance(func, ast.Attribute) or func.attr != "execute":
        return False
    # cr.execute, self._cr.execute, self.env.cr.execute, env.cr.execute
    value = func.value
    if isinstance(value, ast.Name):
        return value.id in {"cr", "cursor"}
    if isinstance(value, ast.Attribute):
        return value.attr in {"cr", "_cr", "cursor"}
    return False


def _formatting(node: ast.expr) -> str | None:
    """Name the kind of string building used, or None for a plain query."""
    if isinstance(node, ast.JoinedStr) and any(
        isinstance(v, ast.FormattedValue) for v in node.values
    ):
        return "an f-string"
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Mod) and _stringish(node.left):
            return "% formatting"
        if isinstance(node.op, ast.Add) and _stringish(node) and not _constant(node):
            return "string concatenation"
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "format"
        and _stringish(node.func.value)
    ):
        return ".format()"
    return None


def _constant(node: ast.expr) -> bool:
    """True if a + chain is made only of string literals, which is safe."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _constant(node.left) and _constant(node.right)
    return False


def _stringish(node: ast.expr) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return True
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp):
        return _stringish(node.left) or _stringish(node.right)
    return False


def check_source(source: str, path: str) -> list[Finding]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    lines = source.splitlines()
    findings: list[Finding] = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not _is_execute(node) or not node.args:
            continue
        kind = _formatting(node.args[0])
        if kind is None:
            continue
        findings.append(
            Finding(
                rule=RULE,
                severity=Severity.HIGH,
                path=path,
                line=node.lineno,
                message=f"SQL passed to execute() is built with {kind}",
                remedy=(
                    "Pass values as parameters: cr.execute('... WHERE id = %s', (value,)). "
                    "For identifiers use odoo.tools.SQL (17.0+) or psycopg2.sql.Identifier."
                ),
                snippet=lines[node.lineno - 1].strip() if node.lineno <= len(lines) else "",
            )
        )

    return findings


def check_file(path: Path, *, root: Path | None = None) -> list[Finding]:
    display = str(path.relative_to(root)) if root else str(path)
    return check_source(path.read_text(encoding="utf-8", errors="replace"), display)
