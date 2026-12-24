from odoo import api, fields, models


class StockLabelWizard(models.TransientModel):
    _name = "stock.label.wizard"  # trap: missing-access
    _description = "Print labels"

    picking_id = fields.Many2one("stock.picking", required=True)
    copies = fields.Integer(default=1)

    @api.model
    def default_get(self, fields_list):  # expect: missing-super
        # Drops every default declared on the fields above.
        return {"picking_id": self.env.context.get("active_id")}

    def action_print(self):
        return self.picking_id.with_context(copies=self.copies)._print_labels()
