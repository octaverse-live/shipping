from odoo import fields, models


class DeliveryCarrier(models.Model):
    _inherit = "delivery.carrier"

    ship_vendor_id = fields.Many2one(
        "res.partner", string="Carrier Vendor",
        help="The company that sends the invoices for this delivery method.")

    def send_shipping(self, pickings):
        """Keep the carrier's own price (before margins) on every transfer."""
        results = super().send_shipping(pickings)
        for picking, res in zip(pickings, results):
            if not isinstance(res, dict):
                continue
            picking._ship_record_cost(res.get("exact_price", 0.0))
        return results
