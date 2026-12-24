from pathlib import Path

from odoo_auditor.rules import missing_access, raw_sql


def test_f_string_query_is_flagged():
    src = 'def f(self, ref):\n    self.env.cr.execute(f"SELECT 1 WHERE r = {ref}")\n'
    [finding] = raw_sql.check_source(src, "m.py")
    assert finding.line == 2 and "f-string" in finding.message


def test_percent_and_format_and_concat_are_flagged():
    src = (
        "def f(self, x):\n"
        "    self._cr.execute('SELECT %s' % x)\n"
        "    cr.execute('SELECT {}'.format(x))\n"
        "    self.env.cr.execute('SELECT ' + x)\n"
    )
    assert [f.line for f in raw_sql.check_source(src, "m.py")] == [2, 3, 4]


def test_parameters_and_constant_concatenation_are_not_flagged():
    src = (
        "def f(self, x):\n"
        "    self.env.cr.execute('SELECT %s', (x,))\n"
        "    self.env.cr.execute('SELECT a ' + 'FROM b WHERE c = %s', (x,))\n"
        "    other.execute(f'{x}')\n"
    )
    assert raw_sql.check_source(src, "m.py") == []


def _addon(tmp_path: Path, model_src: str, csv: str | None) -> list:
    addon = tmp_path / "demo_addon"
    (addon / "models").mkdir(parents=True)
    (addon / "__manifest__.py").write_text("{'name': 'x'}")
    py = addon / "models" / "m.py"
    py.write_text(model_src)
    if csv is not None:
        (addon / "security").mkdir()
        (addon / "security" / "ir.model.access.csv").write_text(csv)
    return missing_access.check_addon(addon, [py], root=tmp_path)


NEW_MODEL = "from odoo import models\nclass A(models.Model):\n    _name = 'x.thing'\n"


def test_new_model_without_csv_is_flagged(tmp_path):
    [finding] = _addon(tmp_path, NEW_MODEL, None)
    assert finding.line == 3 and "x.thing" in finding.message


def test_csv_entry_satisfies_the_rule(tmp_path):
    csv = "id,name,model_id:id,group_id:id,perm_read\na,a,model_x_thing,base.group_user,1\n"
    assert _addon(tmp_path, NEW_MODEL, csv) == []


def test_extensions_and_abstract_models_are_skipped(tmp_path):
    src = (
        "from odoo import models\n"
        "class A(models.Model):\n    _inherit = 'sale.order'\n"
        "class B(models.Model):\n    _name = 'sale.order'\n    _inherit = 'sale.order'\n"
        "class C(models.AbstractModel):\n    _name = 'x.mixin'\n"
    )
    assert _addon(tmp_path, src, None) == []
