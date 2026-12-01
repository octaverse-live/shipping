from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    dim_show_columns = fields.Boolean(compute="_compute_dim_show_columns")

    @api.depends("order_line.product_id")
    def _compute_dim_show_columns(self):
        for order in self:
            order.dim_show_columns = any(
                line.product_id.dim_mode not in (False, "none") for line in order.order_line)


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    dim_mode = fields.Selection(related="product_id.dim_mode")
    dim_shape = fields.Selection(related="product_id.dim_shape")
    dim_secondary_uom_id = fields.Many2one(related="product_id.dim_secondary_uom_id", string="2nd Unit")
    dim_secondary_qty = fields.Float(
        string="2nd Qty", digits=(16, 3),
        compute="_compute_dim_secondary_qty", store=True, readonly=False, precompute=True)
    dim_secondary_price = fields.Float(
        string="2nd Unit Price", digits="Product Price",
        compute="_compute_dim_secondary_price", store=True, readonly=False, precompute=True)
    dim_cut_length = fields.Float(string="Cut L (mm)", digits=(16, 0))
    dim_cut_width = fields.Float(string="Cut W (mm)", digits=(16, 0))
    dim_cut_pieces = fields.Integer(string="Pieces")
    dim_fitting_lot_ids = fields.Many2many("stock.lot", compute="_compute_dim_fitting_lot_ids")
    dim_reserved_lot_id = fields.Many2one(
        "stock.lot", string="Cut From / Offcut",
        domain="[('id', 'in', dim_fitting_lot_ids)]",
        help="Reserve this piece or offcut for the line.")
    dim_secondary_delivered = fields.Float(
        string="2nd Qty Delivered", compute="_compute_dim_secondary_delivered", digits=(16, 4))

    @api.depends("product_uom_qty", "product_uom_id", "product_id")
    def _compute_dim_secondary_qty(self):
        for line in self:
            if line.product_id and line.dim_mode != "none":
                line.dim_secondary_qty = line.product_id._dim_to_secondary(
                    line.product_uom_qty, uom=line.product_uom_id, lot=line.dim_reserved_lot_id or None)
            else:
                line.dim_secondary_qty = 0.0

    @api.depends("price_unit", "product_id", "product_uom_id")
    def _compute_dim_secondary_price(self):
        for line in self:
            ratio = line._dim_unit_ratio()
            line.dim_secondary_price = line.price_unit / ratio if ratio else 0.0

    @api.depends("product_id", "dim_cut_length", "dim_cut_width")
    def _compute_dim_fitting_lot_ids(self):
        for line in self:
            if line.dim_mode == "dimensional" and line.dim_cut_length:
                line.dim_fitting_lot_ids = line.product_id.product_tmpl_id._dim_find_pieces(
                    line.dim_cut_length, line.dim_cut_width,
                    location=line.order_id.warehouse_id.lot_stock_id or None)
            elif line.dim_mode == "dimensional":
                line.dim_fitting_lot_ids = line.product_id.product_tmpl_id._dim_find_pieces(0.0, 0.0)
            else:
                line.dim_fitting_lot_ids = False

    def _dim_unit_ratio(self, lot=None):
        """Second units in one line unit."""
        self.ensure_one()
        if not self.product_id or self.dim_mode == "none":
            return 0.0
        return self.product_id._dim_to_secondary(1.0, uom=self.product_uom_id, lot=lot)

    # ------------------------------------------------------------------
    # Two-way editing
    # ------------------------------------------------------------------
    @api.onchange("dim_secondary_qty")
    def _onchange_dim_secondary_qty(self):
        for line in self:
            if line.dim_mode != "none" and line.product_id:
                line.product_uom_qty = line.product_id._dim_to_primary(
                    line.dim_secondary_qty, uom=line.product_uom_id, lot=line.dim_reserved_lot_id or None)

    @api.onchange("dim_secondary_price")
    def _onchange_dim_secondary_price(self):
        for line in self:
            ratio = line._dim_unit_ratio()
            if ratio and line.dim_secondary_price:
                line.price_unit = line.dim_secondary_price * ratio

    @api.onchange("dim_cut_length", "dim_cut_width", "dim_cut_pieces")
    def _onchange_dim_cut(self):
        for line in self:
            if line.dim_mode == "dimensional" and line.dim_cut_length and line.dim_cut_pieces:
                measures = line.product_id._dim_measures(line.dim_cut_length, line.dim_cut_width)
                secondary = line.product_id.product_tmpl_id._dim_secondary_from_measures(measures)
                line.dim_secondary_qty = secondary * line.dim_cut_pieces
                line._onchange_dim_secondary_qty()

    @api.model
    def _dim_sync_vals(self, vals):
        """Server-side twin of the onchanges, for imports and RPC."""
        product = self.env["product.product"].browse(vals.get("product_id")) if vals.get("product_id") else None
        if not product or product.dim_mode == "none":
            return vals
        uom = self.env["uom.uom"].browse(vals["product_uom_id"]) if vals.get("product_uom_id") else product.uom_id
        lot = self.env["stock.lot"].browse(vals["dim_reserved_lot_id"]) if vals.get("dim_reserved_lot_id") else None
        if product.dim_mode == "dimensional" and vals.get("dim_cut_length") and vals.get("dim_cut_pieces") \
                and "dim_secondary_qty" not in vals:
            measures = product._dim_measures(vals["dim_cut_length"], vals.get("dim_cut_width", 0.0))
            vals["dim_secondary_qty"] = product.product_tmpl_id._dim_secondary_from_measures(measures) \
                * vals["dim_cut_pieces"]
        if vals.get("dim_secondary_qty") and "product_uom_qty" not in vals:
            vals["product_uom_qty"] = product._dim_to_primary(vals["dim_secondary_qty"], uom=uom, lot=lot)
        if vals.get("dim_secondary_price") and "price_unit" not in vals:
            vals["price_unit"] = vals["dim_secondary_price"] * product._dim_to_secondary(1.0, uom=uom, lot=lot)
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._dim_sync_vals(dict(vals)) for vals in vals_list])

    # ------------------------------------------------------------------
    # Stock and invoicing
    # ------------------------------------------------------------------
    def _prepare_procurement_values(self):
        values = super()._prepare_procurement_values()
        if self.dim_reserved_lot_id:
            values["dim_reserved_lot_id"] = self.dim_reserved_lot_id
        return values

    @api.depends("move_ids.state", "move_ids.move_line_ids.dim_secondary_qty", "qty_delivered")
    def _compute_dim_secondary_delivered(self):
        for line in self:
            if line.dim_mode == "none":
                line.dim_secondary_delivered = 0.0
                continue
            outgoing, incoming = line._get_outgoing_incoming_moves()
            line.dim_secondary_delivered = (
                sum(outgoing.filtered(lambda m: m.state == "done").mapped("dim_secondary_qty"))
                - sum(incoming.filtered(lambda m: m.state == "done").mapped("dim_secondary_qty")))

    def _dim_actual_ratio(self):
        """Measured second units per line unit, from what was delivered."""
        self.ensure_one()
        if not self.qty_delivered or not self.dim_secondary_delivered:
            return 0.0
        return self.dim_secondary_delivered / self.qty_delivered

    def _prepare_invoice_line(self, **optional_values):
        res = super()._prepare_invoice_line(**optional_values)
        template = self.product_id.product_tmpl_id
        if (self.display_type or self.dim_mode not in ("catch_weight", "dimensional")
                or template.dim_invoice_basis != "actual" or template.dim_price_basis != "secondary"):
            return res
        ratio = self._dim_actual_ratio()
        if not ratio:
            return res
        res["price_unit"] = self.dim_secondary_price * ratio
        measured = res.get("quantity", 0.0) * ratio
        res["name"] = "%s\n%s" % (res.get("name") or "", self.env._(
            "Measured: %(qty)s %(unit)s at %(price)s per %(unit)s",
            qty=("%.3f" % measured).rstrip("0").rstrip("."),
            unit=self.dim_secondary_uom_id.name,
            price=self.order_id.currency_id.format(self.dim_secondary_price)))
        return res
