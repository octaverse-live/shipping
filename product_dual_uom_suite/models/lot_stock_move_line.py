from odoo import api, fields, models


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    dim_mode = fields.Selection(related="product_id.dim_mode")
    dim_shape = fields.Selection(related="product_id.dim_shape")
    dim_secondary_uom_id = fields.Many2one(related="product_id.dim_secondary_uom_id", string="2nd Unit")
    dim_secondary_qty = fields.Float(
        string="2nd Qty", digits=(16, 3),
        compute="_compute_dim_secondary_qty", store=True, readonly=False,
        help="Measured quantity in the second unit, e.g. the real weight of a catch weight lot.")
    dim_length = fields.Float(string="Length (mm)", digits=(16, 0), compute="_compute_dim_size", store=True, readonly=False)
    dim_width = fields.Float(string="Width (mm)", digits=(16, 0), compute="_compute_dim_size", store=True, readonly=False)
    dim_thickness = fields.Float(
        string="Thickness (mm)", digits=(16, 2), compute="_compute_dim_size", store=True, readonly=False)

    @api.depends("lot_id")
    def _compute_dim_size(self):
        for line in self:
            if line.lot_id:
                line.dim_length = line.lot_id.dim_length
                line.dim_width = line.lot_id.dim_width
                line.dim_thickness = line.lot_id.dim_thickness

    @api.depends("quantity", "uom_id", "lot_id.dim_ratio", "dim_length", "dim_width", "dim_thickness")
    def _compute_dim_secondary_qty(self):
        for line in self:
            product = line.product_id
            if not product or product.dim_mode == "none":
                line.dim_secondary_qty = 0.0
                continue
            ratio = None
            if product.dim_mode == "dimensional" and line.dim_length:
                ratio = product._dim_ratio_from_dims(
                    line.dim_length, line.dim_width, line.dim_thickness or None)
            qty = line.uom_id._dim_convert(line.quantity, product.uom_id) if line.uom_id else line.quantity
            if ratio:
                line.dim_secondary_qty = qty * ratio
            else:
                line.dim_secondary_qty = product._dim_to_secondary(qty, lot=line.lot_id or None)

    def _dim_measured_ratio(self):
        self.ensure_one()
        qty = self.uom_id._dim_convert(self.quantity, self.product_id.uom_id) if self.uom_id else self.quantity
        return self.dim_secondary_qty / qty if qty else 0.0

    def _prepare_new_lot_vals(self):
        vals = super()._prepare_new_lot_vals()
        if self.product_id.dim_mode in ("dimensional", "catch_weight"):
            vals.update({
                "dim_length": self.dim_length,
                "dim_width": self.dim_width,
                "dim_thickness": self.dim_thickness,
            })
            if self.product_id.dim_mode == "catch_weight" and self.dim_secondary_qty:
                vals["dim_ratio"] = self._dim_measured_ratio()
        return vals
