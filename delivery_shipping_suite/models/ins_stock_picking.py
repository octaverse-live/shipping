from odoo import api, fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    insurance_policy_id = fields.Many2one(
        "delivery.insurance.policy", string="Insurance Policy",
        compute="_compute_insurance_policy_id", store=True, readonly=False)
    insurance_currency_id = fields.Many2one(
        "res.currency", compute="_compute_insurance", string="Insurance Currency")
    is_insured = fields.Boolean(
        string="Insured", compute="_compute_is_insured", store=True, readonly=False)
    insured_value = fields.Monetary(compute="_compute_insurance", currency_field="insurance_currency_id")
    insurance_premium = fields.Monetary(compute="_compute_insurance", currency_field="insurance_currency_id")
    insurance_claim_ids = fields.One2many("delivery.insurance.claim", "picking_id", string="Claims")
    insurance_claim_count = fields.Integer(compute="_compute_insurance_claim_count")

    @api.depends("sale_id.insurance_policy_id", "company_id", "carrier_id")
    def _compute_insurance_policy_id(self):
        for picking in self:
            policy = picking.sale_id.insurance_policy_id or picking.company_id.insurance_policy_id
            if policy and policy.carrier_ids and picking.carrier_id and picking.carrier_id not in policy.carrier_ids:
                policy = False
            picking.insurance_policy_id = policy

    def _insurance_raw_value(self):
        self.ensure_one()
        policy = self.insurance_policy_id
        currency = self.sale_id.currency_id or self.company_id.currency_id
        value = 0.0
        for move in self.move_ids.filtered(lambda m: m.state != "cancel"):
            if not policy._covers(move.product_id):
                continue
            qty = move.quantity if move.picked or move.state == "done" else move.product_uom_qty
            qty = move.uom_id._compute_quantity(qty, move.product_id.uom_id)
            if policy.value_basis == "sale" and move.sale_line_id:
                line = move.sale_line_id
                unit = line.price_subtotal / (line.product_qty or 1.0)
                value += unit * qty
            else:
                value += self.company_id.currency_id._convert(
                    move.product_id.standard_price * qty, currency, self.company_id,
                    fields.Date.context_today(self))
        return value, currency

    @api.depends("insurance_policy_id", "sale_id.insure_shipment", "move_ids.product_uom_qty")
    def _compute_is_insured(self):
        for picking in self:
            policy = picking.insurance_policy_id
            if not policy:
                picking.is_insured = False
                continue
            if picking.sale_id.insure_shipment:
                picking.is_insured = True
                continue
            value, currency = picking._insurance_raw_value()
            threshold = policy.currency_id._convert(
                policy.auto_insure_over, currency, picking.company_id, fields.Date.context_today(picking))
            picking.is_insured = bool(policy.auto_insure_over) and currency.compare_amounts(value, threshold) >= 0

    @api.depends("insurance_policy_id", "is_insured", "move_ids.quantity", "move_ids.product_uom_qty")
    def _compute_insurance(self):
        for picking in self:
            policy = picking.insurance_policy_id
            if not policy:
                picking.insurance_currency_id = picking.company_id.currency_id
                picking.insured_value = picking.insurance_premium = 0.0
                continue
            value, currency = picking._insurance_raw_value()
            picking.insurance_currency_id = currency
            picking.insured_value = policy._insured_value(value, currency)
            picking.insurance_premium = policy._premium(value, currency) if picking.is_insured else 0.0

    def _compute_insurance_claim_count(self):
        for picking in self:
            picking.insurance_claim_count = len(picking.insurance_claim_ids)

    def _insurance_declared_value(self):
        """Value to declare to the carrier, or 0 when not insured that way."""
        self.ensure_one()
        if self.is_insured and self.insurance_policy_id.provider_type == "carrier":
            return self.insured_value
        return 0.0

    def send_to_shipper(self):
        self.ensure_one()
        declared = self._insurance_declared_value()
        res = super(StockPicking, self.with_context(
            rs_insurance_value=declared, rs_insurance_currency=self.insurance_currency_id.id,
        )).send_to_shipper()
        if self.is_insured:
            self.message_post(body=self.env._(
                "Insured with %(policy)s for %(value)s, premium %(premium)s.",
                policy=self.insurance_policy_id.name,
                value=self.insurance_currency_id.format(self.insured_value),
                premium=self.insurance_currency_id.format(self.insurance_premium)))
        return res

    def action_open_insurance_claims(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("delivery_shipping_suite.action_delivery_insurance_claim")
        action["domain"] = [("picking_id", "=", self.id)]
        action["context"] = {"default_picking_id": self.id,
                             "default_policy_id": self.insurance_policy_id.id,
                             "default_amount_claimed": self.insured_value}
        return action
