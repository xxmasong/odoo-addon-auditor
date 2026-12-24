from odoo import api, fields, models


class FleetVehicle(models.Model):
    _inherit = "fleet.vehicle"

    fuel_log_ids = fields.One2many("fleet.fuel.log", "vehicle_id", string="Fuel logs")

    @api.multi  # expect: removed-api
    def write(self, vals):  # expect: missing-super
        # Closes draft logs when the odometer moves, but never calls super(),
        # so no vehicle can be edited once this addon is installed.
        if "odometer" in vals:
            self.fuel_log_ids.filtered(lambda log: log.state == "draft").write({"state": "done"})
        return True
