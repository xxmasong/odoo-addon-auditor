# Mostly correct Odoo 18 code. One override has a branch that skips super(),
# which the auditor cannot see (marked "missed:").
from odoo import api, fields, models


class HrShiftSwap(models.Model):
    _name = "hr.shift.swap"  # trap: missing-access
    _description = "Shift swap request"
    _inherit = ["mail.thread"]

    employee_id = fields.Many2one("hr.employee", required=True, tracking=True)
    target_employee_id = fields.Many2one("hr.employee", required=True, tracking=True)
    shift_date = fields.Date(required=True)
    state = fields.Selection(
        [("draft", "Draft"), ("approved", "Approved"), ("cancel", "Cancelled")],
        default="draft",
        tracking=True,
    )

    @api.model_create_multi
    def create(self, vals_list):  # trap: missing-super
        records = super().create(vals_list)
        for record in records:
            record.message_subscribe(partner_ids=record.target_employee_id.work_contact_id.ids)
        return records

    def _count_open_on_date(self):
        self.ensure_one()
        self.env.cr.execute(  # trap: raw-sql
            "SELECT COUNT(*) FROM hr_shift_swap "
            + "WHERE shift_date = %s AND state = 'draft'",
            (self.shift_date,),
        )
        return self.env.cr.fetchone()[0]

    def action_approve(self):
        self.write({"state": "approved"})
