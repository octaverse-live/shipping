from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class DeliveryRateQuote(models.Model):
    _name = "delivery.rate.quote"
    _description = "Shipping Rate Quote"
    _order = "state_sequence, rank, cost, id"

    order_id = fields.Many2one("sale.order", ondelete="cascade", index=True)
    picking_id = fields.Many2one("stock.picking", ondelete="cascade", index=True)
    profile_id = fields.Many2one("delivery.rate.shop.profile", ondelete="set null")
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company)
    carrier_id = fields.Many2one("delivery.carrier", required=True, ondelete="cascade")
    delivery_type = fields.Selection(related="carrier_id.delivery_type")
    service_code = fields.Char(help="Carrier service code used to buy the label.")
    service_name = fields.Char(string="Service")
    currency_id = fields.Many2one("res.currency", required=True)
    cost = fields.Monetary(string="Carrier Cost")
    customer_price = fields.Monetary(string="Customer Price")
    transit_days = fields.Integer(string="Days in Transit")
    delivery_date = fields.Date(string="Estimated Delivery")
    state = fields.Selection([
        ("valid", "Valid"), ("excluded", "Excluded"), ("error", "Error"),
    ], default="valid", required=True)
    state_sequence = fields.Integer(compute="_compute_state_sequence", store=True)
    error_message = fields.Text()
    warning_message = fields.Text()
    rank = fields.Integer(help="1 is the recommended rate.")
    is_recommended = fields.Boolean(string="Recommended")
    is_selected = fields.Boolean(string="Selected")
    quoted_on = fields.Datetime(default=fields.Datetime.now)
    expires_on = fields.Datetime()
    is_expired = fields.Boolean(compute="_compute_is_expired")

    @api.depends("state")
    def _compute_state_sequence(self):
        order = {"valid": 0, "excluded": 1, "error": 2}
        for quote in self:
            quote.state_sequence = order.get(quote.state, 3)

    def _compute_is_expired(self):
        now = fields.Datetime.now()
        for quote in self:
            quote.is_expired = bool(quote.expires_on and quote.expires_on < now)

    @api.depends("carrier_id", "service_name")
    def _compute_display_name(self):
        for quote in self:
            label = quote.carrier_id.name or ""
            if quote.service_name and quote.service_name != label:
                label = "%s - %s" % (label, quote.service_name)
            quote.display_name = label

    def _rs_days(self, profile):
        self.ensure_one()
        if self.delivery_date:
            return max((self.delivery_date - fields.Date.context_today(self)).days, 0)
        return self.transit_days or self.carrier_id.rs_transit_days or profile.default_transit_days

    def action_select(self):
        self.ensure_one()
        if self.state != "valid":
            raise UserError(self.env._("This rate cannot be used: %s", self.error_message or self.state))
        if self.is_expired:
            raise UserError(self.env._("This rate has expired. Please shop rates again."))
        if self.picking_id:
            self.picking_id._rs_apply_quote(self)
        elif self.order_id:
            self.order_id._rs_apply_quote(self)
        return {"type": "ir.actions.act_window_close"}

    @api.model
    def _rs_prepare(self, profile, vals, currency, validity_hours):
        vals = dict(vals)
        vals.setdefault("currency_id", currency.id)
        vals["profile_id"] = profile.id
        vals["company_id"] = (profile.company_id or self.env.company).id
        if validity_hours:
            vals["expires_on"] = fields.Datetime.now() + timedelta(hours=validity_hours)
        if vals.get("state", "valid") == "valid" and profile._rs_excluded(vals):
            vals["state"] = "excluded"
            vals["error_message"] = self.env._("Service excluded by the profile.")
        return vals

    @api.model
    def _rs_run(self, profile, carriers, order=None, picking=None, deadline=None):
        """Ask every carrier for rates, store the quotes and rank them."""
        currency = (order or (picking and picking.sale_id) or self.env["sale.order"]).currency_id \
            or (picking.company_id.currency_id if picking else self.env.company.currency_id)
        vals_list = []
        for carrier in carriers:
            for vals in carrier._rs_get_rates(order=order, picking=picking):
                vals = self._rs_prepare(profile, vals, currency, profile.quote_validity_hours)
                if order:
                    vals["order_id"] = order.id
                if picking:
                    vals["picking_id"] = picking.id
                quote_currency = self.env["res.currency"].browse(vals["currency_id"])
                vals["customer_price"] = profile._rs_customer_price(
                    vals.get("cost", 0.0), order or (picking and picking.sale_id) or None,
                    quote_currency)
                vals_list.append(vals)
        quotes = self.create(vals_list)
        profile._rs_rank(quotes, deadline=deadline)
        return quotes

    def _rs_action_list(self, title):
        return {
            "type": "ir.actions.act_window",
            "name": title,
            "res_model": "delivery.rate.quote",
            "view_mode": "list",
            "views": [(self.env.ref("delivery_shipping_suite.view_delivery_rate_quote_select_list").id, "list")],
            "domain": [("id", "in", self.ids)],
            "target": "new",
            "context": {"create": False, "delete": False},
        }
