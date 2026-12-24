from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    shift_swap_ids = fields.One2many("hr.shift.swap", "employee_id")

    def write(self, vals):  # missed: missing-super
        if self.env.context.get("shift_swap_sync"):
            return super().write(vals)
        # Bug: outside the sync context nothing is saved, but super() appears
        # in the body, so the rule is satisfied.
        for employee in self:
            employee.message_post(body="Schedule change requested")
        return True
