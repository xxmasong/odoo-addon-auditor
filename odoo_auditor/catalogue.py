"""One entry per rule: what it checks, why, how to fix it, and where it is wrong.

The CLI, the SARIF export, the browser report and the rules page all read this,
so the explanation a reviewer sees is the same everywhere.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severities: tuple[str, ...]
    summary: str
    why: str
    fix: str
    bad: str
    good: str
    limits: tuple[str, ...] = field(default_factory=tuple)


RULES: dict[str, Rule] = {
    rule.id: rule
    for rule in (
        Rule(
            id="missing-super",
            title="Core method overridden without super()",
            severities=("critical", "medium", "info"),
            summary=(
                "An Odoo model overrides a core hook such as create, write, "
                "_prepare_invoice_line or action_post and never calls super()."
            ),
            why=(
                "Odoo builds each model from every installed addon. A method that does not "
                "delegate upward cuts every other addon's version of it out of the chain, "
                "and it runs for every record of the model, not only the ones the addon "
                "cares about. Critical when the class extends an existing model with "
                "_inherit; medium when it defines a new model."
            ),
            fix=(
                "Call super() and change its result, or guard the custom branch so records "
                "the addon does not own fall through to super()."
            ),
            bad=(
                "class SaleOrderLine(models.Model):\n"
                "    _inherit = 'sale.order.line'\n\n"
                "    def _prepare_invoice_line(self, **values):\n"
                "        return {'name': self.name}"
            ),
            good=(
                "    def _prepare_invoice_line(self, **values):\n"
                "        res = super()._prepare_invoice_line(**values)\n"
                "        res['name'] = self.name\n"
                "        return res"
            ),
            limits=(
                "A super() call anywhere in the body satisfies the rule, so a call in only "
                "one branch is not reported (a known miss).",
                "Only the hooks listed in rules/missing_super.py are checked.",
            ),
        ),
        Rule(
            id="removed-api",
            title="API removed in a newer Odoo series",
            severities=("critical", "high", "medium"),
            summary=(
                "Python or view XML uses something Odoo removed: attrs= and states= in "
                "views (17.0), @api.one / @api.multi, track_visibility, "
                "analytic_account_id on sales and purchase lines (18.0), and others."
            ),
            why=(
                "The manifest version is a claim, not a guarantee. Code written for an "
                "older series can be relabelled and installed, then fail when the view "
                "loads or when the field is read."
            ),
            fix=(
                "Use the replacement named in the finding, for example invisible=\"...\" "
                "instead of attrs, or analytic_distribution instead of analytic_account_id."
            ),
            bad='<field name="note" attrs="{\'invisible\': [(\'state\', \'=\', \'done\')]}"/>',
            good='<field name="note" invisible="state == \'done\'"/>',
            limits=(
                "analytic_account_id is reported on any object, so a model that still has "
                "that field (for example project.project in 17.0) is a false positive.",
                "QWeb lines that use t-att, t-if or t-esc are skipped, so a real attrs= on "
                "such a line is missed.",
            ),
        ),
        Rule(
            id="raw-sql",
            title="SQL built by string formatting",
            severities=("high",),
            summary=(
                "cr.execute() receives a query assembled with an f-string, % formatting, "
                ".format() or concatenation."
            ),
            why=(
                "Any value that reaches the query text from a record, a context key or a "
                "request becomes SQL. The ORM never does this, so the risk sits exactly in "
                "the hand-written queries that reviews tend to skim."
            ),
            fix=(
                "Pass values as parameters: cr.execute(query, (value,)). For table or "
                "column names use odoo.tools.SQL (17.0+) or psycopg2.sql.Identifier."
            ),
            bad="self.env.cr.execute(f\"SELECT id FROM fleet_log WHERE ref = '{ref}'\")",
            good="self.env.cr.execute('SELECT id FROM fleet_log WHERE ref = %s', (ref,))",
            limits=(
                "Interpolating a constant table name is reported too; the rule cannot tell "
                "a constant from input.",
                "A query built into a variable first and executed later is not traced.",
            ),
        ),
        Rule(
            id="missing-access",
            title="New model without access rules",
            severities=("medium",),
            summary="A new Model or TransientModel has no line in ir.model.access.csv.",
            why=(
                "Without an access rule only the superuser can read the model. Odoo logs a "
                "warning at install that is easy to miss, and normal users then hit an "
                "access error on the first screen that uses it."
            ),
            fix=(
                "Add a line for the model to security/ir.model.access.csv and list that file "
                "under 'data' in the manifest."
            ),
            bad="class FuelLog(models.Model):\n    _name = 'fleet.fuel.log'   # no CSV line",
            good=(
                "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
                "access_fleet_fuel_log_user,fuel log user,model_fleet_fuel_log,"
                "base.group_user,1,1,1,0"
            ),
            limits=(
                "Rules granted in XML (ir.model.access records) instead of the CSV are not "
                "read, so those models are reported anyway.",
            ),
        ),
        Rule(
            id="dead-import",
            title="Import swallowed by a comment",
            severities=("high",),
            summary=(
                "An import statement sits after other text on a comment line, so Python "
                "never runs it."
            ),
            why=(
                "In tests/__init__.py the missing name raises NameError while the registry "
                "loads, which Odoo reports as 'Failed to load registry' and which stops the "
                "test run for every module in the batch."
            ),
            fix="Move the import onto its own line, outside the comment.",
            bad="# shared fixtures from .common import ShiftCase",
            good="# shared fixtures\nfrom .common import ShiftCase",
            limits=(
                "A line that is only a commented-out import is treated as deliberate and "
                "not reported.",
            ),
        ),
        Rule(
            id="manifest",
            title="Manifest problems",
            severities=("critical", "high", "medium", "info"),
            summary=(
                "__manifest__.py is not a dict, lacks name, version or license, targets a "
                "different series, uses a licence Odoo does not know, or auto-installs."
            ),
            why=(
                "Every other tool trusts the manifest. A wrong series or licence is the "
                "first thing an app store or a migration script reads, and auto_install "
                "puts the addon into every database that has its dependencies."
            ),
            fix=(
                "Use <series>.<major>.<minor>.<patch> for the version, one of Odoo's licence "
                "names, and set auto_install only for true glue modules."
            ),
            bad="{'name': 'Labels', 'version': '1.0.2', 'license': 'MIT', 'auto_install': True}",
            good="{'name': 'Labels', 'version': '18.0.1.0.2', 'license': 'LGPL-3'}",
            limits=("Only literal values are read; a manifest built by code is not evaluated.",),
        ),
    )
}


def rule_help(rule_id: str) -> Rule | None:
    return RULES.get(rule_id)
