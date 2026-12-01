from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    dim_show_columns = fields.Boolean(compute="_compute_dim_show_columns")

    @api.depends("order_line.product_id")
    def _compute_dim_show_columns(self):
        for order in self:
            order.dim_show_columns = any(
                line.product_id.dim_mode not in (False, "none") for line in order.order_line)


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    dim_mode = fields.Selection(related="product_id.dim_mode")
    dim_secondary_uom_id = fields.Many2one(related="product_id.dim_secondary_uom_id", string="2nd Unit")
    dim_secondary_qty = fields.Float(
        string="2nd Qty", digits=(16, 3),
        compute="_compute_dim_secondary_qty", store=True, readonly=False, precompute=True)
    dim_secondary_received = fields.Float(
        string="2nd Qty Received", compute="_compute_dim_secondary_received", digits=(16, 3))

    @api.depends("product_qty", "uom_id", "product_id")
    def _compute_dim_secondary_qty(self):
        for line in self:
            if line.product_id and line.dim_mode != "none":
                line.dim_secondary_qty = line.product_id._dim_to_secondary(
                    line.product_qty, uom=line.uom_id)
            else:
                line.dim_secondary_qty = 0.0

    @api.onchange("dim_secondary_qty")
    def _onchange_dim_secondary_qty(self):
        for line in self:
            if line.dim_mode != "none" and line.product_id and line.dim_secondary_qty:
                line.product_qty = line.product_id._dim_to_primary(
                    line.dim_secondary_qty, uom=line.uom_id)

    @api.depends("move_ids.state", "move_ids.move_line_ids.dim_secondary_qty")
    def _compute_dim_secondary_received(self):
        for line in self:
            moves = line.move_ids.filtered(lambda m: m.state == "done")
            incoming = moves.filtered(lambda m: m.location_dest_id.usage != "supplier")
            returned = moves - incoming
            line.dim_secondary_received = sum(incoming.mapped("dim_secondary_qty")) \
                - sum(returned.mapped("dim_secondary_qty"))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("dim_secondary_qty") and "product_qty" not in vals and vals.get("product_id"):
                product = self.env["product.product"].browse(vals["product_id"])
                if product.dim_mode != "none":
                    uom = self.env["uom.uom"].browse(vals["uom_id"]) if vals.get("uom_id") \
                        else product.uom_id
                    vals["product_qty"] = product._dim_to_primary(vals["dim_secondary_qty"], uom=uom)
        return super().create(vals_list)
