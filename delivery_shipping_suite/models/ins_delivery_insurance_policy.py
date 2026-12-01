from odoo import api, fields, models


class DeliveryInsurancePolicy(models.Model):
    _name = "delivery.insurance.policy"
    _description = "Shipping Insurance Policy"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        "res.currency", required=True,
        default=lambda self: self.env.company.currency_id)
    provider_type = fields.Selection([
        ("carrier", "Carrier (declared value)"),
        ("third_party", "Third-party insurer"),
    ], default="carrier", required=True,
        help="Carrier: the declared value is sent with the label. Third party: "
             "the parcel is insured with an outside insurer and only recorded here.")
    provider_id = fields.Many2one("res.partner", string="Insurer")
    rate_type = fields.Selection([
        ("percent", "Percentage of value"),
        ("table", "Price table"),
    ], default="percent", required=True)
    rate_percent = fields.Float(string="Rate (%)", default=1.0)
    minimum_premium = fields.Monetary()
    rate_line_ids = fields.One2many("delivery.insurance.rate", "policy_id", string="Price Table")
    max_insured_value = fields.Monetary(help="Value above this amount is not covered. 0: no limit.")
    auto_insure_over = fields.Monetary(
        string="Insure Automatically Over",
        help="Parcels worth this amount or more are always insured. 0: only when asked.")
    value_basis = fields.Selection([
        ("sale", "Sale price"),
        ("cost", "Product cost"),
    ], default="sale", required=True, string="Insured Value Based On")
    excluded_categ_ids = fields.Many2many(
        "product.category", string="Excluded Categories",
        help="Products in these categories are not counted in the insured value.")
    charge_customer = fields.Boolean(
        help="Add the premium to the sales order as a separate line.")
    product_id = fields.Many2one(
        "product.product", string="Insurance Product",
        domain="[('type', '=', 'service')]",
        help="Service product used for the insurance line on sales orders.")
    carrier_ids = fields.Many2many(
        "delivery.carrier", string="Delivery Methods",
        help="Limit this policy to these delivery methods. Empty: all.")

    def _covers(self, product):
        self.ensure_one()
        return not (self.excluded_categ_ids and product.categ_id in self.excluded_categ_ids)

    def _premium(self, value, currency=None, date=None):
        """Premium for an insured ``value`` given in ``currency``."""
        self.ensure_one()
        currency = currency or self.currency_id
        company = self.company_id or self.env.company
        date = date or fields.Date.context_today(self)
        value = currency._convert(value, self.currency_id, company, date)
        if self.max_insured_value:
            value = min(value, self.max_insured_value)
        if not value:
            return 0.0
        if self.rate_type == "table":
            line = self.rate_line_ids.filtered(
                lambda l: l.value_from <= value and (not l.value_to or value <= l.value_to))[:1]
            premium = line.premium if line else 0.0
        else:
            premium = value * self.rate_percent / 100.0
        premium = max(premium, self.minimum_premium)
        return self.currency_id._convert(premium, currency, company, date)

    def _insured_value(self, value, currency=None):
        self.ensure_one()
        if not self.max_insured_value:
            return value
        currency = currency or self.currency_id
        cap = self.currency_id._convert(
            self.max_insured_value, currency, self.company_id or self.env.company,
            fields.Date.context_today(self))
        return min(value, cap)


class DeliveryInsuranceRate(models.Model):
    _name = "delivery.insurance.rate"
    _description = "Shipping Insurance Price Table Line"
    _order = "value_from"

    policy_id = fields.Many2one("delivery.insurance.policy", required=True, ondelete="cascade")
    currency_id = fields.Many2one(related="policy_id.currency_id")
    value_from = fields.Monetary(required=True)
    value_to = fields.Monetary(help="0: no upper limit.")
    premium = fields.Monetary(required=True)
