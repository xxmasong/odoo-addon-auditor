"""Flag new models that have no line in ``ir.model.access.csv``.

Since Odoo 12 a model with no access rule is readable by the superuser only.
Odoo logs a warning at install, which is easy to miss in a long log, and every
other user then gets an access error on the first menu that opens the model.
Transient models (wizards) need rules too since Odoo 14.

Abstract models and classes that only extend an existing model are skipped,
because their rules belong to the model's owner.
"""

from __future__ import annotations

import ast
import csv
import io
from dataclasses import dataclass
from pathlib import Path

from odoo_auditor.findings import Finding, Severity

RULE = "missing-access"


@dataclass(frozen=True)
class NewModel:
    name: str
    path: str
    line: int
    snippet: str


def _base_kind(cls: ast.ClassDef) -> str | None:
    for base in cls.bases:
        attr = base.attr if isinstance(base, ast.Attribute) else getattr(base, "id", None)
        if attr in {"Model", "TransientModel", "AbstractModel"}:
            return attr
    return None


def _string_assign(cls: ast.ClassDef, name: str) -> tuple[object, int] | None:
    for stmt in cls.body:
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    try:
                        return ast.literal_eval(stmt.value), stmt.lineno
                    except (ValueError, SyntaxError):
                        return None, stmt.lineno
    return None


def new_models(source: str, path: str) -> list[NewModel]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    lines = source.splitlines()
    found: list[NewModel] = []
    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef):
            continue
        kind = _base_kind(cls)
        if kind not in {"Model", "TransientModel"}:
            continue
        named = _string_assign(cls, "_name")
        if not named or not isinstance(named[0], str):
            continue
        name, line = named
        inherited = _string_assign(cls, "_inherit")
        if inherited:
            value = inherited[0]
            parents = [value] if isinstance(value, str) else list(value or [])
            if name in parents:
                continue  # extends an existing model in place
        found.append(NewModel(name, path, line, lines[line - 1].strip()))
    return found


def access_models(csv_text: str) -> set[str]:
    """Model xml ids referenced by an ir.model.access.csv, without module prefix."""
    refs: set[str] = set()
    reader = csv.DictReader(io.StringIO(csv_text))
    for row in reader:
        ref = (row.get("model_id:id") or row.get("model_id/id") or "").strip()
        if ref:
            refs.add(ref.split(".")[-1])
    return refs


def check_addon(addon: Path, python_files: list[Path], *, root: Path) -> list[Finding]:
    models: list[NewModel] = []
    for path in python_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        models.extend(new_models(text, str(path.relative_to(root))))
    if not models:
        return []

    covered: set[str] = set()
    for csv_path in addon.rglob("ir.model.access.csv"):
        covered |= access_models(csv_path.read_text(encoding="utf-8", errors="replace"))

    findings: list[Finding] = []
    for model in models:
        xml_id = "model_" + model.name.replace(".", "_")
        if xml_id in covered:
            continue
        findings.append(
            Finding(
                rule=RULE,
                severity=Severity.MEDIUM,
                path=model.path,
                line=model.line,
                message=f"model '{model.name}' has no entry in ir.model.access.csv",
                remedy=(
                    f"Add a line such as access_{xml_id[6:]}_user,{model.name} user,"
                    f"{xml_id},base.group_user,1,1,1,0 to security/ir.model.access.csv "
                    "and list the file under 'data' in the manifest."
                ),
                snippet=model.snippet,
            )
        )
    return findings
