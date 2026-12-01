from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    mws_enabled = fields.Boolean(related="company_id.mws_enabled", readonly=False)
    mws_strategy = fields.Selection(related="company_id.mws_strategy", readonly=False)
    mws_min_split_amount = fields.Monetary(
        related="company_id.mws_min_split_amount", readonly=False,
        currency_field="company_currency_id",
    )
    mws_notify_customer = fields.Boolean(
        related="company_id.mws_notify_customer", readonly=False)
