from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = "stock.move"

    dim_mode = fields.Selection(related="product_id.dim_mode")
    dim_secondary_uom_id = fields.Many2one(related="product_id.dim_secondary_uom_id", string="2nd Unit")
    dim_secondary_qty = fields.Float(
        string="2nd Qty", compute="_compute_dim_secondary_qty", digits=(16, 3),
        help="Measured second-unit quantity when lines exist, the nominal one otherwise.")
    dim_reserved_lot_id = fields.Many2one(
        "stock.lot", string="Reserved Piece", index="btree_not_null",
        help="Only this lot (e.g. a chosen offcut) is reserved for the move.")

    @api.depends("move_line_ids.dim_secondary_qty", "product_uom_qty", "uom_id")
    def _compute_dim_secondary_qty(self):
        for move in self:
            if move.product_id.dim_mode == "none":
                move.dim_secondary_qty = 0.0
            elif move.move_line_ids:
                move.dim_secondary_qty = sum(move.move_line_ids.mapped("dim_secondary_qty"))
            else:
                move.dim_secondary_qty = move.product_id._dim_to_secondary(
                    move.product_uom_qty, uom=move.uom_id)

    def _update_reserved_quantity(self, need, location_id, lot_id=None, package_id=None,
                                  owner_id=None, strict=True):
        if self.dim_reserved_lot_id and not lot_id:
            lot_id = self.dim_reserved_lot_id
        return super()._update_reserved_quantity(
            need, location_id, lot_id=lot_id, package_id=package_id, owner_id=owner_id, strict=strict)

    def _prepare_procurement_values(self):
        values = super()._prepare_procurement_values()
        if self.dim_reserved_lot_id:
            values["dim_reserved_lot_id"] = self.dim_reserved_lot_id
        return values
