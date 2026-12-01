from odoo import api, fields, models


class StockQuant(models.Model):
    _inherit = "stock.quant"

    dim_secondary_uom_id = fields.Many2one(related="product_id.dim_secondary_uom_id", string="2nd Unit")
    dim_secondary_qty = fields.Float(
        string="2nd Qty", compute="_compute_dim_secondary_qty", digits=(16, 3))

    @api.depends("quantity", "lot_id.dim_ratio")
    def _compute_dim_secondary_qty(self):
        for quant in self:
            product = quant.product_id
            quant.dim_secondary_qty = product._dim_to_secondary(
                quant.quantity, lot=quant.lot_id or None) if product.dim_mode != "none" else 0.0
