from odoo import api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    insure_shipment = fields.Boolean(string="Insure Shipment")
    insurance_policy_id = fields.Many2one(
        "delivery.insurance.policy", string="Insurance Policy",
        compute="_compute_insurance_policy_id", store=True, readonly=False)
    insurance_value = fields.Monetary(compute="_compute_insurance_amounts", string="Insured Value")
    insurance_premium = fields.Monetary(compute="_compute_insurance_amounts", string="Insurance Premium")
    insurance_line_present = fields.Boolean(compute="_compute_insurance_line_present")

    @api.depends("order_line.insurance_line")
    def _compute_insurance_line_present(self):
        for order in self:
            order.insurance_line_present = any(order.order_line.mapped("insurance_line"))

    @api.depends("company_id", "carrier_id")
    def _compute_insurance_policy_id(self):
        for order in self:
            policy = order.company_id.insurance_policy_id
            if policy and policy.carrier_ids and order.carrier_id not in policy.carrier_ids:
                policy = False
            order.insurance_policy_id = policy

    @api.depends("order_line.price_subtotal", "order_line.product_uom_qty",
                 "insurance_policy_id", "insure_shipment")
    def _compute_insurance_amounts(self):
        for order in self:
            policy = order.insurance_policy_id
            value = 0.0
            if policy:
                for line in order.order_line.filtered(
                        lambda l: not l.display_type and not l.is_delivery
                        and not l.insurance_line and l.product_id.type == "consu"):
                    if not policy._covers(line.product_id):
                        continue
                    if policy.value_basis == "cost":
                        value += order.company_id.currency_id._convert(
                            line.product_id.standard_price * line.product_qty, order.currency_id,
                            order.company_id, fields.Date.context_today(order))
                    else:
                        value += line.price_subtotal
                value = policy._insured_value(value, order.currency_id)
            order.insurance_value = value
            insured = order.insure_shipment or (policy and policy.auto_insure_over and order.currency_id.compare_amounts(
                value, policy.currency_id._convert(policy.auto_insure_over, order.currency_id,
                                                   order.company_id, fields.Date.context_today(order))) >= 0)
            order.insurance_premium = policy._premium(value, order.currency_id) if policy and insured else 0.0

    def action_add_insurance_line(self):
        for order in self:
            policy = order.insurance_policy_id
            if not policy or not policy.product_id:
                raise UserError(self.env._("Set an insurance policy with an insurance product first."))
            order.insure_shipment = True
            order.order_line.filtered("insurance_line").unlink()
            self.env["sale.order.line"].create({
                "order_id": order.id,
                "product_id": policy.product_id.id,
                "name": self.env._("Shipping insurance (%(policy)s), insured value %(value)s",
                                   policy=policy.name,
                                   value=order.currency_id.format(order.insurance_value)),
                "product_uom_qty": 1,
                "price_unit": order.insurance_premium,
                "insurance_line": True,
                "sequence": (order.order_line[-1:].sequence or 0) + 1,
            })
        return True

    def action_confirm(self):
        for order in self:
            policy = order.insurance_policy_id
            if (policy and policy.charge_customer and policy.product_id and order.insurance_premium
                    and not order.order_line.filtered("insurance_line")):
                order.action_add_insurance_line()
        return super().action_confirm()


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    insurance_line = fields.Boolean(copy=False)
