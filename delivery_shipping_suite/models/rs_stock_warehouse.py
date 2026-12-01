from odoo import fields, models


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    rs_profile_id = fields.Many2one(
        "delivery.rate.shop.profile", string="Rate Shopping Profile",
        help="Overrides the company's default profile for shipments leaving this warehouse.",
    )
