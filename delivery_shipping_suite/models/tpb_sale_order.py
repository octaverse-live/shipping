from odoo import api, fields, models

from .tpb_delivery_billing_account import PAYER_TYPES


class SaleOrder(models.Model):
    _inherit = "sale.order"

    shipping_payer = fields.Selection(
        PAYER_TYPES, string="Shipping Paid By",
        compute="_compute_shipping_payer", store=True, readonly=False)
    shipping_billing_account_id = fields.Many2one(
        "delivery.billing.account", string="Carrier Account",
        compute="_compute_shipping_billing_account_id", store=True, readonly=False)

    @api.depends("partner_shipping_id", "partner_id")
    def _compute_shipping_payer(self):
        for order in self:
            partner = (order.partner_shipping_id or order.partner_id).commercial_partner_id
            order.shipping_payer = partner.shipping_payer or "sender"

    @api.depends("shipping_payer", "carrier_id", "partner_id")
    def _compute_shipping_billing_account_id(self):
        for order in self:
            if order.shipping_payer in ("recipient", "third_party") and order.partner_id:
                order.shipping_billing_account_id = order.partner_id._shipping_billing_account(
                    order.shipping_payer, order.carrier_id)
            else:
                order.shipping_billing_account_id = False

    def _shipping_billed_elsewhere(self):
        self.ensure_one()
        return self.shipping_payer in ("recipient", "third_party")

    def _create_delivery_line(self, carrier, price_unit):
        if self._shipping_billed_elsewhere():
            line = super()._create_delivery_line(carrier, 0.0)
            account = self.shipping_billing_account_id
            note = self.env._("Freight billed to account %s", account.display_name) if account \
                else self.env._("Freight billed to the recipient")
            line.with_context(allow_delivery_cost_update=True).write({
                "price_unit": 0.0, "name": "%s\n%s" % (line.name, note)})
            return line
        return super()._create_delivery_line(carrier, price_unit)
