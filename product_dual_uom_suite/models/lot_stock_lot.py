from odoo import api, fields, models


class StockLot(models.Model):
    _inherit = "stock.lot"

    dim_mode = fields.Selection(related="product_id.dim_mode")
    dim_shape = fields.Selection(related="product_id.dim_shape")
    dim_secondary_uom_id = fields.Many2one(related="product_id.dim_secondary_uom_id")
    dim_length = fields.Float(string="Length (mm)", digits=(16, 0))
    dim_width = fields.Float(string="Width (mm)", digits=(16, 0))
    dim_thickness = fields.Float(string="Thickness (mm)", digits=(16, 2))
    dim_area = fields.Float(string="Area (m²)", compute="_compute_dim_area", store=True, digits=(16, 4))
    dim_ratio = fields.Float(
        string="2nd Units per Stock Unit", digits=(16, 6),
        compute="_compute_dim_ratio", store=True, readonly=False,
        help="Real ratio of this lot. Computed from the size for dimensional "
             "products, measured at receipt for catch weight products.")
    dim_secondary_qty = fields.Float(
        string="Quantity in 2nd Unit", compute="_compute_dim_secondary_qty", digits=(16, 3))
    is_remnant = fields.Boolean(string="Offcut", help="This piece is left over from a cut.")
    remnant_parent_id = fields.Many2one("stock.lot", string="Cut From", index=True)
    remnant_child_ids = fields.One2many("stock.lot", "remnant_parent_id", string="Pieces Cut")

    @api.depends("dim_length", "dim_width", "product_id.dim_shape")
    def _compute_dim_area(self):
        for lot in self:
            if lot.product_id.dim_shape == "bar":
                lot.dim_area = 0.0
            else:
                lot.dim_area = (lot.dim_length or 0.0) * (lot.dim_width or 0.0) / 1e6

    @api.depends("dim_length", "dim_width", "dim_thickness", "product_id.dim_mode")
    def _compute_dim_ratio(self):
        for lot in self:
            product = lot.product_id
            if product.dim_mode == "dimensional" and lot.dim_length:
                lot.dim_ratio = product._dim_ratio_from_dims(
                    lot.dim_length, lot.dim_width, lot.dim_thickness or None)
            elif not lot.dim_ratio:
                lot.dim_ratio = product.dim_factor if product.dim_mode != "none" else 0.0

    @api.depends("product_qty", "dim_ratio")
    def _compute_dim_secondary_qty(self):
        for lot in self:
            lot.dim_secondary_qty = lot.product_qty * lot.dim_ratio if lot.dim_mode != "none" else 0.0

    @api.depends("dim_length", "dim_width")
    def _compute_display_name(self):
        super()._compute_display_name()
        if not self.env.context.get("dim_show_size"):
            return
        for lot in self:
            if lot.dim_length:
                size = "%g" % lot.dim_length
                if lot.dim_width:
                    size += " x %g" % lot.dim_width
                lot.display_name = "%s (%s mm)" % (lot.display_name, size)

    def _dim_fits(self, length, width=0.0):
        """True when a piece of ``length`` x ``width`` can be cut from this lot."""
        self.ensure_one()
        if self.product_id.dim_shape == "bar" or not width:
            return self.dim_length >= length
        return ((self.dim_length >= length and self.dim_width >= width)
                or (self.dim_length >= width and self.dim_width >= length))
