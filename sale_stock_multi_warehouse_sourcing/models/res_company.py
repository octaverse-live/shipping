from odoo import fields, models

SOURCING_STRATEGIES = [
    ("fewest_shipments", "Fewest shipments"),
    ("priority", "Warehouse priority"),
    ("most_stock", "Most stock first"),
    ("nearest", "Nearest to customer"),
]


class ResCompany(models.Model):
    _inherit = "res.company"

    mws_enabled = fields.Boolean(
        string="Multi-Warehouse Sourcing",
        help="Allow one sales order to be shipped from several warehouses.",
    )
    mws_strategy = fields.Selection(
        SOURCING_STRATEGIES, string="Default Sourcing Strategy",
        default="fewest_shipments", required=True,
    )
    mws_min_split_amount = fields.Monetary(
        string="Minimum Split Value",
        currency_field="currency_id",
        help="A part of a line worth less than this amount is never sent "
             "from a different warehouse: it stays with the order's main "
             "warehouse (and waits as a backorder if needed).",
    )
    mws_notify_customer = fields.Boolean(
        string="Show Shipment Plan to Customer", default=True,
        help="Print the planned shipments on quotations and order confirmations.",
    )
