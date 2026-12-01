from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    ship_accrual_enabled = fields.Boolean(
        string="Accrue Freight Costs",
        help="Post the carrier cost as an expense when a label is bought, against an accrual "
             "account that is cleared by the carrier's invoice.")
    ship_expense_account_id = fields.Many2one(
        "account.account", string="Freight Expense Account",
        domain="[('account_type', 'in', ('expense', 'expense_direct_cost'))]")
    ship_accrual_account_id = fields.Many2one(
        "account.account", string="Freight Accrual Account",
        domain="[('account_type', 'in', ('liability_current', 'liability_payable'))]",
        help="Usually a current liability such as 'Accrued freight'. Cleared by carrier bills.")
    ship_journal_id = fields.Many2one(
        "account.journal", string="Freight Accrual Journal", domain="[('type', '=', 'general')]")
