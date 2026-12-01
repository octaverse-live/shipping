from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    insurance_policy_id = fields.Many2one(
        "delivery.insurance.policy", string="Default Shipping Insurance")
