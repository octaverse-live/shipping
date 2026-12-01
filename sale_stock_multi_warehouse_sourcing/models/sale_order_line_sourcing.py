from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SaleOrderLineSourcing(models.Model):
    _name = "sale.order.line.sourcing"
    _description = "Sales Order Line Sourcing"
    _order = "order_id, order_line_id, sequence, id"

    sequence = fields.Integer(default=10)
    order_line_id = fields.Many2one(
        "sale.order.line", required=True, ondelete="cascade", index=True,
        string="Order Line",
    )
    order_id = fields.Many2one(
        related="order_line_id.order_id", store=True, index=True)
    company_id = fields.Many2one(related="order_line_id.company_id", store=True)
    date_order = fields.Datetime(related="order_id.date_order", store=True, string="Order Date")
    partner_id = fields.Many2one(related="order_id.partner_id", store=True, string="Customer")
    order_state = fields.Selection(related="order_id.state", store=True, string="Order Status")
    is_main_warehouse = fields.Boolean(
        compute="_compute_is_main_warehouse", store=True, string="Order's Own Warehouse")
    value = fields.Monetary(compute="_compute_value", store=True, currency_field="currency_id",
                            string="Value")
    currency_id = fields.Many2one(related="order_id.currency_id", store=True)
    product_id = fields.Many2one(related="order_line_id.product_id", store=True)
    product_uom_id = fields.Many2one(related="order_line_id.product_uom_id")
    warehouse_id = fields.Many2one(
        "stock.warehouse", required=True, string="Ship From",
        domain="[('company_id', '=', company_id)]",
    )
    product_uom_qty = fields.Float(
        "Quantity", digits="Product Unit", required=True, default=0.0)
    procured_qty = fields.Float(
        "Released", digits="Product Unit", readonly=True, copy=False,
        help="Quantity already sent to the warehouse as a transfer.",
    )
    free_qty = fields.Float(
        "Free Stock", digits="Product Unit", compute="_compute_free_qty",
        help="Stock in this warehouse that is not reserved yet.",
    )
    origin = fields.Selection(
        [("auto", "Automatic"), ("manual", "Manual")], default="manual",
        readonly=True,
    )

    @api.depends("warehouse_id", "order_id.warehouse_id")
    def _compute_is_main_warehouse(self):
        for rec in self:
            rec.is_main_warehouse = rec.warehouse_id == rec.order_id.warehouse_id

    @api.depends("product_uom_qty", "order_line_id.price_reduce_taxexcl")
    def _compute_value(self):
        for rec in self:
            rec.value = rec.product_uom_qty * rec.order_line_id.price_reduce_taxexcl

    @api.depends("warehouse_id", "product_id")
    def _compute_free_qty(self):
        for rec in self:
            if rec.product_id and rec.warehouse_id:
                qty = rec.product_id.with_context(warehouse_id=rec.warehouse_id.id).free_qty
                rec.free_qty = rec.product_id.uom_id._compute_quantity(
                    qty, rec.order_line_id.product_uom_id or rec.product_id.uom_id)
            else:
                rec.free_qty = 0.0

    @api.constrains("product_uom_qty", "procured_qty")
    def _check_quantities(self):
        for rec in self:
            if rec.product_uom_qty < 0:
                raise ValidationError(self.env._("A sourcing quantity cannot be negative."))

    @api.constrains("order_line_id", "product_uom_qty")
    def _check_line_total(self):
        for line in self.order_line_id:
            total = sum(line.mws_sourcing_ids.mapped("product_uom_qty"))
            if line.product_uom_id.compare(total, line.product_uom_qty) > 0:
                raise ValidationError(self.env._(
                    "Line \"%(line)s\": the warehouse split (%(split)s) is more "
                    "than the ordered quantity (%(qty)s).",
                    line=line.name.splitlines()[0] if line.name else line.product_id.display_name,
                    split=total, qty=line.product_uom_qty,
                ))
