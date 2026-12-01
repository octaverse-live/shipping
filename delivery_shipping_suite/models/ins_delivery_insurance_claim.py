from odoo import api, fields, models


class DeliveryInsuranceClaim(models.Model):
    _name = "delivery.insurance.claim"
    _description = "Shipping Insurance Claim"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "claim_date desc, id desc"

    name = fields.Char(required=True, copy=False, readonly=True, default="New")
    picking_id = fields.Many2one("stock.picking", required=True, ondelete="restrict", tracking=True)
    sale_id = fields.Many2one(related="picking_id.sale_id", store=True)
    partner_id = fields.Many2one(related="picking_id.partner_id", store=True)
    carrier_id = fields.Many2one(related="picking_id.carrier_id", store=True)
    tracking_ref = fields.Char(related="picking_id.carrier_tracking_ref")
    policy_id = fields.Many2one("delivery.insurance.policy", required=True)
    provider_id = fields.Many2one(related="policy_id.provider_id")
    company_id = fields.Many2one(related="picking_id.company_id", store=True)
    currency_id = fields.Many2one(related="policy_id.currency_id")
    claim_date = fields.Date(default=fields.Date.context_today, required=True)
    incident_type = fields.Selection([
        ("lost", "Lost"), ("damaged", "Damaged"), ("stolen", "Stolen"), ("other", "Other"),
    ], required=True, default="damaged")
    insured_value = fields.Monetary(related="picking_id.insured_value")
    amount_claimed = fields.Monetary(tracking=True)
    amount_paid = fields.Monetary(tracking=True)
    provider_reference = fields.Char(string="Insurer Reference", tracking=True)
    description = fields.Html()
    state = fields.Selection([
        ("draft", "Draft"), ("submitted", "Submitted"), ("approved", "Approved"),
        ("rejected", "Rejected"), ("paid", "Paid"),
    ], default="draft", required=True, tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("delivery.insurance.claim") or "New"
        return super().create(vals_list)

    def action_submit(self):
        self.write({"state": "submitted"})

    def action_approve(self):
        self.write({"state": "approved"})

    def action_reject(self):
        self.write({"state": "rejected"})

    def action_paid(self):
        for claim in self:
            claim.write({"state": "paid", "amount_paid": claim.amount_paid or claim.amount_claimed})

    def action_reset(self):
        self.write({"state": "draft"})
