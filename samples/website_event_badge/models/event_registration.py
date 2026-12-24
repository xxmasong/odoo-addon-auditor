from odoo import api, fields, models

# from odoo.tools import html_escape  # trap: dead-import


class EventRegistration(models.Model):
    _inherit = "event.registration"

    badge_printed = fields.Boolean(copy=False)

    def action_confirm(self):  # trap: missing-super
        result = super().action_confirm()
        self.filtered(lambda reg: not reg.badge_printed).badge_printed = False
        return result

    @api.model
    def _badge_ready_ids(self, event_id):
        self.env.cr.execute(  # trap: raw-sql
            "SELECT id FROM event_registration WHERE event_id = %s AND state = 'open'",
            (event_id,),
        )
        return [row[0] for row in self.env.cr.fetchall()]
