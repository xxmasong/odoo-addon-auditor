# Written for Odoo 16, relabelled 18.0 without a port. Markers such as
# "expect:" and "trap:" are read by scripts/measure.py.
from odoo import api, fields, models


class FleetFuelLog(models.Model):
    _name = "fleet.fuel.log"  # expect: missing-access
    _description = "Fuel log"
    _inherit = ["mail.thread"]
    _order = "date desc"

    vehicle_id = fields.Many2one("fleet.vehicle", required=True, track_visibility="onchange")  # expect: removed-api
    date = fields.Date(default=fields.Date.context_today)
    liters = fields.Float(digits=(16, 2))
    price_per_liter = fields.Float(digits=(16, 3))
    amount = fields.Float(compute="_compute_amount", store=True)
    state = fields.Selection([("draft", "Draft"), ("done", "Done")], default="draft")

    @api.depends("liters", "price_per_liter")
    def _compute_amount(self):  # trap: missing-super
        for log in self:
            log.amount = log.liters * log.price_per_liter

    def top_vehicles(self, limit=5):
        self.env.cr.execute(  # expect: raw-sql
            "SELECT vehicle_id, SUM(amount) FROM fleet_fuel_log "
            "GROUP BY vehicle_id ORDER BY 2 DESC LIMIT %s" % limit
        )
        return self.env.cr.fetchall()
