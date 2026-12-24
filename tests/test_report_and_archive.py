import io
import json
import zipfile
from pathlib import Path

import pytest

from odoo_auditor.archive import ArchiveError, read_zip, write_tree
from odoo_auditor.catalogue import RULES
from odoo_auditor.cli import main
from odoo_auditor.measure import score
from odoo_auditor.report import to_json, to_sarif
from odoo_auditor.scanner import audit_path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"


def test_every_rule_that_fires_is_in_the_catalogue():
    rules = {f.rule for r in audit_path(ROOT / "samples") for f in r.findings}
    assert rules <= set(RULES)


def test_sarif_shape_and_relative_uris():
    reports = audit_path(FIXTURES / "broken_pack")
    log = to_sarif(reports, base=ROOT)
    assert log["version"] == "2.1.0"
    run = log["runs"][0]
    assert {r["id"] for r in run["tool"]["driver"]["rules"]} == set(RULES)
    result = run["results"][0]
    uri = result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
    assert uri.startswith("tests/fixtures/broken_pack/")
    assert (ROOT / uri).is_file()
    assert result["level"] in {"error", "warning", "note"}
    assert result["locations"][0]["physicalLocation"]["region"]["startLine"] >= 1


def test_json_report_includes_rule_texts():
    payload = to_json(audit_path(FIXTURES / "broken_pack"))
    assert payload["summary"]["blocking_addons"] == ["broken_pack"]
    assert "missing-super" in payload["rules"]


def test_cli_writes_sarif_to_a_file(tmp_path, capsys):
    out = tmp_path / "a.sarif"
    code = main([str(FIXTURES / "broken_pack"), "--format", "sarif", "-o", str(out)])
    assert code == 1
    assert json.loads(out.read_text())["runs"][0]["results"]


def _zip(entries: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in entries.items():
            z.writestr(name, text)
    return buf.getvalue()


def test_zip_keeps_only_source_files():
    files = read_zip(_zip({"a/__manifest__.py": "{}", "a/static/x.png": "x", "__MACOSX/a": ""}))
    assert files == {"a/__manifest__.py": "{}"}


def test_zip_slip_is_refused(tmp_path):
    with pytest.raises(ArchiveError):
        read_zip(_zip({"../evil.py": "x"}))
    with pytest.raises(ArchiveError):
        write_tree({"../../evil.py": "x"}, tmp_path)


def test_a_non_zip_is_refused():
    with pytest.raises(ArchiveError):
        read_zip(b"not a zip")


def test_cli_audits_a_zip(tmp_path, capsys):
    src = FIXTURES / "broken_pack"
    entries = {
        f"broken_pack/{p.relative_to(src).as_posix()}": p.read_text()
        for p in src.rglob("*")
        if p.is_file()
    }
    archive = tmp_path / "addon.zip"
    archive.write_bytes(_zip(entries))
    assert main([str(archive), "--no-colour"]) == 1
    assert "_prepare_invoice_line" in capsys.readouterr().out


def test_measured_score_on_samples_is_pinned():
    # docs/FALSE-POSITIVES.md reports these numbers; change both together.
    s = score(ROOT / "samples")
    assert len(s.true_positives) == 13
    assert len(s.false_positives) == 2
    assert len(s.unexpected_misses) == 0
    assert len(s.known_misses) == 3
