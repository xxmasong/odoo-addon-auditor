from odoo import http
from odoo.http import request


class BadgeController(http.Controller):
    @http.route("/event/badge/<int:registration_id>", type="http", auth="public", website=True)
    def badge(self, registration_id, **kwargs):
        registration = request.env["event.registration"].sudo().browse(registration_id).exists()
        if not registration:
            raise request.not_found()
        event = registration.event_id
        return request.render(
            "website_event_badge.badge_page",
            {
                "registration": registration,
                "cost_centre": event.analytic_account_id.name,  # trap: removed-api
            },
        )
