from odoo import api, fields, models

PAYER_TYPES = [
    ("sender", "Sender (us)"),
    ("recipient", "Recipient's account"),
    ("third_party", "Third-party account"),
]


class DeliveryBillingAccount(models.Model):
    _name = "delivery.billing.account"
    _description = "Carrier Billing Account"
    _order = "partner_id, is_default desc, id"

    partner_id = fields.Many2one(
        "res.partner", required=True, ondelete="cascade", index=True,
        string="Account Holder")
    carrier_name = fields.Char(
        required=True, string="Carrier", help="e.g. UPS, FedEx, DHL Express.")
    carrier_ids = fields.Many2many(
        "delivery.carrier", string="Delivery Methods",
        help="Use this account only with these delivery methods. Empty: any.")
    account_number = fields.Char(required=True)
    postal_code = fields.Char(help="Billing postal code registered with the carrier.")
    country_id = fields.Many2one("res.country", string="Billing Country")
    is_default = fields.Boolean(string="Default")
    active = fields.Boolean(default=True)

    @api.depends("carrier_name", "account_number")
    def _compute_display_name(self):
        for account in self:
            number = account.account_number or ""
            masked = ("*" * max(len(number) - 4, 0)) + number[-4:]
            account.display_name = "%s %s" % (account.carrier_name or "", masked)

    def _matches(self, carrier):
        self.ensure_one()
        if self.carrier_ids:
            return carrier in self.carrier_ids
        if carrier and self.carrier_name:
            names = " ".join(filter(None, [
                carrier.name, carrier.delivery_type,
                getattr(carrier, "easypost_delivery_type", False) or ""])).lower()
            return self.carrier_name.lower() in names
        return True

    def _rs_payment_values(self, payer_type):
        """Payment values in the shape carrier APIs expect."""
        self.ensure_one()
        return {
            "type": {"recipient": "RECEIVER", "third_party": "THIRD_PARTY"}.get(payer_type, "SENDER"),
            "account": self.account_number,
            "postal_code": self.postal_code or self.partner_id.zip or "",
            "country": (self.country_id or self.partner_id.country_id).code or "",
        }
