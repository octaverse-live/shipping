from odoo import fields, models

from .tpb_delivery_billing_account import PAYER_TYPES


class ResPartner(models.Model):
    _inherit = "res.partner"

    shipping_payer = fields.Selection(
        PAYER_TYPES, string="Shipping Paid By", default="sender",
        company_dependent=False,
        help="Who pays the carrier for parcels shipped to this customer.")
    shipping_billing_account_ids = fields.One2many(
        "delivery.billing.account", "partner_id", string="Carrier Accounts")
    shipping_third_party_id = fields.Many2one(
        "res.partner", string="Third Party Payer",
        help="Company whose carrier account pays for shipments to this customer.")

    def _shipping_billing_account(self, payer_type, carrier=None):
        """Best account for this customer and payer type."""
        self.ensure_one()
        commercial = self.commercial_partner_id
        holder = commercial.shipping_third_party_id if payer_type == "third_party" else commercial
        accounts = holder.shipping_billing_account_ids if holder else self.env["delivery.billing.account"]
        if carrier:
            accounts = accounts.filtered(lambda a: a._matches(carrier)) or accounts
        return accounts.sorted(lambda a: not a.is_default)[:1]
