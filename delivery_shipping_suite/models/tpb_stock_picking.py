from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError

from .tpb_delivery_billing_account import PAYER_TYPES


class StockPicking(models.Model):
    _inherit = "stock.picking"

    shipping_payer = fields.Selection(
        PAYER_TYPES, string="Shipping Paid By",
        compute="_compute_shipping_payer", store=True, readonly=False)
    shipping_billing_account_id = fields.Many2one(
        "delivery.billing.account", string="Carrier Account",
        compute="_compute_shipping_payer", store=True, readonly=False)

    @api.depends("sale_id.shipping_payer", "sale_id.shipping_billing_account_id", "partner_id")
    def _compute_shipping_payer(self):
        for picking in self:
            if picking.sale_id:
                picking.shipping_payer = picking.sale_id.shipping_payer or "sender"
                picking.shipping_billing_account_id = picking.sale_id.shipping_billing_account_id
            elif picking.partner_id:
                payer = picking.partner_id.commercial_partner_id.shipping_payer or "sender"
                picking.shipping_payer = payer
                picking.shipping_billing_account_id = picking.partner_id._shipping_billing_account(
                    payer, picking.carrier_id) if payer != "sender" else False
            else:
                picking.shipping_payer = "sender"
                picking.shipping_billing_account_id = False

    def _shipping_billed_elsewhere(self):
        self.ensure_one()
        return self.shipping_payer in ("recipient", "third_party")

    def _shipping_payment_values(self):
        """Payment values for carrier APIs, or None when we pay."""
        self.ensure_one()
        if not self._shipping_billed_elsewhere():
            return None
        account = self.shipping_billing_account_id
        if not account:
            raise UserError(self.env._(
                "%(picking)s: shipping is billed to %(payer)s but no carrier account is set.",
                picking=self.display_name,
                payer=dict(PAYER_TYPES)[self.shipping_payer]))
        return account._rs_payment_values(self.shipping_payer)

    def send_to_shipper(self):
        self.ensure_one()
        payment = self._shipping_payment_values()
        res = super(StockPicking, self.with_context(rs_payment=payment)).send_to_shipper()
        if payment:
            self.carrier_price = 0.0
            self.message_post(body=Markup("%s") % self.env._(
                "Freight billed to %(payer)s, account %(account)s.",
                payer=dict(PAYER_TYPES)[self.shipping_payer],
                account=self.shipping_billing_account_id.display_name))
        return res

    def _add_delivery_cost_to_so(self):
        self.ensure_one()
        if self._shipping_billed_elsewhere():
            return
        return super()._add_delivery_cost_to_so()
