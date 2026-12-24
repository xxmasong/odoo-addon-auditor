# Manifest problems, an f-string query and two defects the rules do not cover
# (marked "missed:").
from odoo import models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def button_validate(self):  # missed: missing-super
        # button_validate is not in the rule's hook list, so this skipped
        # super() goes unreported even though it stops every transfer.
        self._print_labels()
        return True

    def _label_rows(self):
        ids = ",".join(str(i) for i in self.ids)
        self.env.cr.execute(  # expect: raw-sql
            f"SELECT id, product_id, quantity FROM stock_move WHERE picking_id IN ({ids})"
        )
        return self.env.cr.dictfetchall()

    def _print_labels(self):
        paper = self.env["ir.model.data"].get_object_reference("stock_label_print", "paper_a6")  # missed: removed-api
        return self.env.ref("stock_label_print.action_label_report").with_context(paper=paper).report_action(self)
