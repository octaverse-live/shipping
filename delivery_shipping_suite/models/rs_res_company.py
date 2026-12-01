from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    rs_default_profile_id = fields.Many2one(
        "delivery.rate.shop.profile", string="Default Rate Shopping Profile",
        domain="[('company_id', 'in', (id, False))]",
    )
