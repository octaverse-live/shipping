import math
from datetime import timedelta

from odoo import api, fields, models

SELECTION_RULES = [
    ("cheapest", "Cheapest"),
    ("fastest", "Fastest"),
    ("cheapest_on_time", "Cheapest that arrives on time"),
    ("best_value", "Best value (price + time)"),
]


class DeliveryRateShopProfile(models.Model):
    _name = "delivery.rate.shop.profile"
    _description = "Rate Shopping Profile"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        "res.currency", compute="_compute_currency_id")
    carrier_ids = fields.Many2many(
        "delivery.carrier", string="Carriers and Services",
        help="Every delivery method listed here is asked for a rate. API "
             "connectors that return several services (EasyPost) add one "
             "line per service.",
    )
    selection_rule = fields.Selection(
        SELECTION_RULES, default="cheapest", required=True,
        help="How the recommended rate is chosen.",
    )
    value_day_cost = fields.Monetary(
        string="Value of One Day",
        help="Best value: one extra day in transit counts as this amount.",
    )
    default_transit_days = fields.Integer(
        default=5, help="Used when a carrier does not say how long it takes.")
    max_transit_days = fields.Integer(
        help="Ignore rates slower than this. 0: no limit.")
    preferred_carrier_ids = fields.Many2many(
        "delivery.carrier", "delivery_rate_shop_profile_preferred_rel",
        string="Preferred Carriers",
        help="Win ties against other carriers.",
    )
    excluded_services = fields.Char(
        help="Comma separated carrier names, service codes or service names to ignore, e.g. "
             "\"Priority Overnight, FIRST_OVERNIGHT\".",
    )
    auto_select_on_ship = fields.Boolean(
        string="Pick Automatically When Shipping", default=True,
        help="When a delivery order is validated without a chosen rate, "
             "shop and use the recommended rate.",
    )
    quote_validity_hours = fields.Integer(default=24)

    customer_price_mode = fields.Selection([
        ("cost", "Carrier cost"),
        ("markup", "Carrier cost plus markup"),
        ("flat", "Flat amount"),
    ], default="markup", required=True, string="Customer Pays")
    markup_percent = fields.Float(string="Markup (%)")
    markup_fixed = fields.Monetary(string="Markup (fixed)")
    flat_amount = fields.Monetary()
    free_over_amount = fields.Monetary(
        string="Free Shipping Over",
        help="Orders with an untaxed total of this amount or more ship free. 0: never.",
    )
    round_up_to = fields.Float(
        default=0.0, help="Round the customer price up to a multiple of this, e.g. 0.5.")

    @api.depends("company_id")
    def _compute_currency_id(self):
        for profile in self:
            profile.currency_id = (profile.company_id or self.env.company).currency_id

    # ------------------------------------------------------------------
    def _rs_excluded(self, quote_vals):
        tokens = [t.strip().lower() for t in (self.excluded_services or "").split(",") if t.strip()]
        carrier = self.env["delivery.carrier"].browse(quote_vals.get("carrier_id"))
        values = {(quote_vals.get("service_code") or "").lower(),
                  (quote_vals.get("service_name") or "").lower(),
                  (carrier.name or "").lower()}
        return any(token in values for token in tokens)

    def _rs_customer_price(self, cost, order=None, currency=None):
        """Customer price for a carrier cost, in ``currency``."""
        self.ensure_one()
        currency = currency or self.currency_id
        if self.customer_price_mode == "flat":
            price = self.currency_id._convert(
                self.flat_amount, currency, self.company_id or self.env.company,
                fields.Date.context_today(self))
        else:
            price = cost
            if self.customer_price_mode == "markup":
                fixed = self.currency_id._convert(
                    self.markup_fixed, currency, self.company_id or self.env.company,
                    fields.Date.context_today(self))
                price = cost * (1 + self.markup_percent / 100.0) + fixed
        if order and self.free_over_amount:
            untaxed = order._compute_amount_total_without_delivery()
            threshold = self.currency_id._convert(
                self.free_over_amount, order.currency_id, order.company_id,
                fields.Date.context_today(self))
            if order.currency_id.compare_amounts(untaxed, threshold) >= 0:
                return 0.0
        if self.round_up_to > 0 and price:
            price = math.ceil(round(price / self.round_up_to, 6)) * self.round_up_to
        return currency.round(price)

    def _rs_rank(self, quotes, deadline=None):
        """Order quotes best first and flag the recommended one.

        :param quotes: delivery.rate.quote records
        :param deadline: date the parcel must arrive by, or None
        """
        self.ensure_one()
        valid = quotes.filtered(lambda q: q.state == "valid")
        today = fields.Date.context_today(self)
        if self.max_transit_days:
            slow = valid.filtered(lambda q: q._rs_days(self) > self.max_transit_days)
            slow.write({"state": "excluded", "error_message": self.env._("Too slow for this profile.")})
            valid -= slow

        def preferred(q):
            return 0 if q.carrier_id in self.preferred_carrier_ids else 1

        rule = self.selection_rule
        if rule == "fastest":
            key = lambda q: (q._rs_days(self), q.cost, preferred(q))
        elif rule == "best_value":
            key = lambda q: (q.cost + q._rs_days(self) * self.value_day_cost, preferred(q))
        elif rule == "cheapest_on_time" and deadline:
            def key(q):
                arrives = q.delivery_date or (today + timedelta(days=q._rs_days(self)))
                late = 1 if arrives > deadline else 0
                return (late, q.cost if not late else arrives, preferred(q))
        else:
            key = lambda q: (q.cost, q._rs_days(self), preferred(q))
        ordered = valid.sorted(key=key)
        quotes.write({"is_recommended": False})
        for rank, quote in enumerate(ordered, start=1):
            quote.rank = rank
        if ordered:
            ordered[0].is_recommended = True
        return ordered
