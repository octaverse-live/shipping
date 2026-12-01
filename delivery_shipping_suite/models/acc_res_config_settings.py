from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    ship_accrual_enabled = fields.Boolean(related="company_id.ship_accrual_enabled", readonly=False)
    ship_expense_account_id = fields.Many2one(related="company_id.ship_expense_account_id", readonly=False)
    ship_accrual_account_id = fields.Many2one(related="company_id.ship_accrual_account_id", readonly=False)
    ship_journal_id = fields.Many2one(related="company_id.ship_journal_id", readonly=False)
