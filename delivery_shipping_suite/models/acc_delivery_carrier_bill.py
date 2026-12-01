from odoo import api, fields, models
from odoo.exceptions import UserError


class DeliveryCarrierBill(models.Model):
    _name = "delivery.carrier.bill"
    _description = "Carrier Invoice"
    _inherit = ["mail.thread"]
    _order = "date desc, id desc"

    name = fields.Char(string="Invoice Reference", required=True, tracking=True)
    carrier_id = fields.Many2one("delivery.carrier", string="Delivery Method")
    partner_id = fields.Many2one("res.partner", string="Carrier", required=True, tracking=True)
    date = fields.Date(default=fields.Date.context_today, required=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one(related="company_id.currency_id")
    line_ids = fields.One2many("delivery.carrier.bill.line", "bill_id", string="Lines", copy=True)
    state = fields.Selection([("draft", "To Match"), ("matched", "Matched"), ("billed", "Billed")],
                             default="draft", tracking=True)
    move_id = fields.Many2one("account.move", string="Vendor Bill", readonly=True, copy=False)
    amount_billed = fields.Monetary(compute="_compute_totals", string="Billed")
    amount_accrued = fields.Monetary(compute="_compute_totals", string="Accrued")
    amount_variance = fields.Monetary(compute="_compute_totals", string="Difference")
    matched_count = fields.Integer(compute="_compute_totals")
    unmatched_count = fields.Integer(compute="_compute_totals")

    @api.depends("line_ids.amount", "line_ids.amount_expected", "line_ids.picking_id")
    def _compute_totals(self):
        for bill in self:
            bill.amount_billed = sum(bill.line_ids.mapped("amount"))
            bill.amount_accrued = sum(bill.line_ids.mapped("amount_expected"))
            bill.amount_variance = bill.amount_billed - bill.amount_accrued
            bill.matched_count = len(bill.line_ids.filtered("picking_id"))
            bill.unmatched_count = len(bill.line_ids) - bill.matched_count

    @api.onchange("carrier_id")
    def _onchange_carrier_id(self):
        if self.carrier_id.ship_vendor_id:
            self.partner_id = self.carrier_id.ship_vendor_id

    def action_match(self):
        for bill in self:
            bill.line_ids._match()
            bill.state = "matched"
        return True

    def action_create_bill(self):
        AccountMove = self.env["account.move"]
        for bill in self:
            if bill.move_id:
                raise UserError(self.env._("%s already has a vendor bill.", bill.name))
            if bill.state == "draft":
                bill.action_match()
            company = bill.company_id
            expense = company.ship_expense_account_id
            accrual = company.ship_accrual_account_id
            if not expense:
                raise UserError(self.env._("Set the freight expense account in Inventory settings first."))
            lines = []
            for line in bill.line_ids:
                label = ("%s %s" % (line.tracking_ref or "", line.description or "")).strip()
                picking = line.picking_id
                if picking and picking.ship_accrual_move_id and accrual:
                    lines.append((0, 0, {"name": label + " " + self.env._("(accrued)"),
                                         "account_id": accrual.id, "quantity": 1,
                                         "price_unit": line.amount_expected, "tax_ids": [(6, 0, [])]}))
                    diff = line.amount - line.amount_expected
                    if not bill.currency_id.is_zero(diff):
                        lines.append((0, 0, {"name": label + " " + self.env._("(difference)"),
                                             "account_id": expense.id, "quantity": 1,
                                             "price_unit": diff, "tax_ids": [(6, 0, [])]}))
                else:
                    lines.append((0, 0, {"name": label, "account_id": expense.id, "quantity": 1,
                                         "price_unit": line.amount, "tax_ids": [(6, 0, [])]}))
            move = AccountMove.create({
                "move_type": "in_invoice",
                "partner_id": bill.partner_id.id,
                "invoice_date": bill.date,
                "ref": bill.name,
                "company_id": company.id,
                "invoice_line_ids": lines,
            })
            for line in bill.line_ids.filtered("picking_id"):
                picking = line.picking_id
                picking.write({"ship_cost_billed": picking.ship_cost_billed + line.amount,
                               "ship_cost_state": "billed"})
            bill.write({"move_id": move.id, "state": "billed"})
        return self.action_open_move()

    def action_open_move(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "res_model": "account.move",
                "res_id": self.move_id.id, "view_mode": "form"}


class DeliveryCarrierBillLine(models.Model):
    _name = "delivery.carrier.bill.line"
    _description = "Carrier Invoice Line"
    _order = "bill_id, id"

    bill_id = fields.Many2one("delivery.carrier.bill", required=True, ondelete="cascade")
    currency_id = fields.Many2one(related="bill_id.currency_id")
    tracking_ref = fields.Char(string="Tracking Number")
    description = fields.Char()
    ship_date = fields.Date()
    amount = fields.Monetary(required=True, string="Billed")
    picking_id = fields.Many2one("stock.picking", string="Transfer")
    amount_expected = fields.Monetary(string="Expected", compute="_compute_expected", store=True)
    variance = fields.Monetary(compute="_compute_expected", store=True, string="Difference")
    match_state = fields.Selection([("matched", "Matched"), ("unmatched", "Not found"),
                                    ("duplicate", "Already billed")], compute="_compute_expected", store=True)

    @api.depends("picking_id", "picking_id.ship_cost_actual", "picking_id.ship_cost_state", "amount")
    def _compute_expected(self):
        for line in self:
            picking = line.picking_id
            line.amount_expected = picking.ship_cost_actual if picking else 0.0
            line.variance = line.amount - line.amount_expected if picking else 0.0
            if not picking:
                line.match_state = "unmatched"
            elif picking.ship_cost_state == "billed" and line.bill_id.state != "billed":
                line.match_state = "duplicate"
            else:
                line.match_state = "matched"

    def _match(self):
        Picking = self.env["stock.picking"]
        for line in self.filtered(lambda l: not l.picking_id and l.tracking_ref):
            ref = line.tracking_ref.strip()
            candidates = Picking.search([("carrier_tracking_ref", "ilike", ref),
                                         ("company_id", "=", line.bill_id.company_id.id)])
            for picking in candidates:
                tokens = {t.strip() for t in (picking.carrier_tracking_ref or "").replace("+", ",").split(",")}
                if ref in tokens:
                    line.picking_id = picking
                    break
