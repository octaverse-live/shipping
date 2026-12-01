from odoo import api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    rs_profile_id = fields.Many2one(
        "delivery.rate.shop.profile", string="Rate Shopping Profile",
        compute="_compute_rs_profile_id", store=True, readonly=False,
    )
    rs_quote_ids = fields.One2many("delivery.rate.quote", "order_id", string="Shipping Rates")
    rs_selected_quote_id = fields.Many2one(
        "delivery.rate.quote", string="Chosen Rate", copy=False, readonly=True)

    @api.depends("warehouse_id", "company_id")
    def _compute_rs_profile_id(self):
        for order in self:
            order.rs_profile_id = order.warehouse_id.rs_profile_id or order.company_id.rs_default_profile_id

    def _rs_deadline(self):
        self.ensure_one()
        return fields.Date.to_date(self.commitment_date) if self.commitment_date else None

    def _rs_shop(self):
        self.ensure_one()
        profile = self.rs_profile_id
        if not profile:
            raise UserError(self.env._("Choose a rate shopping profile first."))
        if not profile.carrier_ids:
            raise UserError(self.env._("The profile \"%s\" has no carriers.", profile.display_name))
        self.rs_quote_ids.filtered(lambda q: not q.is_selected).unlink()
        carriers = profile.carrier_ids.available_carriers(self.partner_shipping_id, self)
        if not carriers:
            raise UserError(self.env._("None of the profile's carriers can ship to this address."))
        return self.env["delivery.rate.quote"]._rs_run(
            profile, carriers, order=self, deadline=self._rs_deadline())

    def action_rs_shop(self):
        self.ensure_one()
        quotes = self._rs_shop()
        return quotes._rs_action_list(self.env._("Shipping rates for %s", self.name))

    def _rs_apply_quote(self, quote):
        self.ensure_one()
        (self.rs_quote_ids - quote).write({"is_selected": False})
        quote.is_selected = True
        self.rs_selected_quote_id = quote
        self.set_delivery_line(quote.carrier_id, quote.customer_price)
        return True
