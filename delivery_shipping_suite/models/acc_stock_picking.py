from odoo import api, fields, models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    ship_currency_id = fields.Many2one(related="company_id.currency_id", string="Cost Currency")
    ship_cost_actual = fields.Monetary(
        string="Carrier Cost", currency_field="ship_currency_id", copy=False, readonly=True,
        help="What the carrier charged for the label, before your margins (company currency).")
    ship_cost_billed = fields.Monetary(
        string="Carrier Billed", currency_field="ship_currency_id", copy=False, readonly=True,
        help="Amount found on the carrier's invoice.")
    ship_charged = fields.Monetary(
        string="Customer Charged", currency_field="ship_currency_id",
        compute="_compute_ship_charged", store=True,
        help="This transfer's share of the delivery lines on the sales order (company currency).")
    ship_margin = fields.Monetary(
        string="Freight Margin", currency_field="ship_currency_id",
        compute="_compute_ship_margin", store=True)
    ship_accrual_move_id = fields.Many2one("account.move", string="Freight Accrual", copy=False, readonly=True)
    ship_cost_state = fields.Selection([
        ("none", "No cost"), ("known", "Cost known"), ("accrued", "Accrued"), ("billed", "Billed"),
    ], string="Freight Cost Status", default="none", copy=False, readonly=True)

    @api.depends("sale_id.order_line.price_subtotal", "sale_id.order_line.is_delivery",
                 "sale_id.picking_ids.state", "sale_id.picking_ids.weight", "weight", "state",
                 "picking_type_code")
    def _compute_ship_charged(self):
        for picking in self:
            sale = picking.sale_id
            if not sale or picking.picking_type_code != "outgoing" or picking.state == "cancel":
                picking.ship_charged = 0.0
                continue
            total = sum(sale.order_line.filtered("is_delivery").mapped("price_subtotal"))
            total = sale.currency_id._convert(
                total, picking.company_id.currency_id, picking.company_id,
                sale.date_order or fields.Date.context_today(picking))
            siblings = sale.picking_ids.filtered(
                lambda p: p.picking_type_code == "outgoing" and p.state != "cancel"
                and not p.is_return_picking)
            weight = sum(siblings.mapped("weight"))
            if weight:
                share = picking.weight / weight
            else:
                share = 1.0 / len(siblings) if siblings else 1.0
            picking.ship_charged = picking.company_id.currency_id.round(total * share)

    @api.depends("ship_charged", "ship_cost_actual", "ship_cost_billed", "ship_cost_state")
    def _compute_ship_margin(self):
        for picking in self:
            cost = picking.ship_cost_billed if picking.ship_cost_state == "billed" else picking.ship_cost_actual
            picking.ship_margin = picking.ship_charged - cost if (cost or picking.ship_charged) else 0.0

    # ------------------------------------------------------------------
    def _ship_record_cost(self, amount):
        self.ensure_one()
        if hasattr(self, "_shipping_billed_elsewhere") and self._shipping_billed_elsewhere():
            amount = 0.0
        self.ship_cost_actual = amount or 0.0
        self.ship_cost_state = "known" if amount else "none"
        if amount and self.company_id.ship_accrual_enabled and not self.ship_accrual_move_id:
            self._ship_post_accrual()

    def _ship_accounts(self):
        company = self.company_id
        expense = company.ship_expense_account_id
        accrual = company.ship_accrual_account_id
        if not expense or not accrual:
            raise UserError(self.env._(
                "Set the freight expense and accrual accounts in Inventory settings "
                "(Shipping section) before accruing freight costs."))
        journal = company.ship_journal_id or self.env["account.journal"].search(
            [("type", "=", "general"), ("company_id", "=", company.id)], limit=1)
        if not journal:
            raise UserError(self.env._("No miscellaneous journal found for freight accruals."))
        return expense, accrual, journal

    def _ship_post_accrual(self):
        self.ensure_one()
        expense, accrual, journal = self._ship_accounts()
        label = self.env._("Freight %(picking)s (%(carrier)s)", picking=self.name,
                           carrier=self.carrier_id.name or "")
        move = self.env["account.move"].create({
            "move_type": "entry",
            "journal_id": journal.id,
            "date": fields.Date.context_today(self),
            "ref": label,
            "line_ids": [
                (0, 0, {"name": label, "account_id": expense.id, "debit": self.ship_cost_actual,
                        "partner_id": self.carrier_id.ship_vendor_id.id or False}),
                (0, 0, {"name": label, "account_id": accrual.id, "credit": self.ship_cost_actual,
                        "partner_id": self.carrier_id.ship_vendor_id.id or False}),
            ],
        })
        move.action_post()
        self.write({"ship_accrual_move_id": move.id, "ship_cost_state": "accrued"})
        return move

    def action_ship_open_accrual(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "res_model": "account.move",
                "res_id": self.ship_accrual_move_id.id, "view_mode": "form"}
