# A clean addon full of look-alikes. Every "trap:" line resembles something a
# rule looks for but is correct.
from odoo import fields, models


class EventEvent(models.Model):
    _inherit = "event.event"

    # This addon's own field on event.event, not the one Odoo 18 removed
    # from sale and purchase lines.
    analytic_account_id = fields.Many2one("account.analytic.account", string="Cost centre")
    badge_color = fields.Char(default="#1f6feb")

    def copy(self, default=None):  # trap: missing-super
        default = dict(default or {}, badge_color=self.badge_color)
        return super().copy(default)
